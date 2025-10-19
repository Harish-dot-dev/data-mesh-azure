"""
Marketing Domain Data Pipeline
Handles ingestion, processing, and serving of marketing data including campaigns, leads, and attribution
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from azure.eventhub import EventHubProducerClient, EventData
from azure.storage.blob import BlobServiceClient
from azure.synapse.artifacts import ArtifactsClient
from azure.identity import DefaultAzureCredential
import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib
from jsonschema import validate, ValidationError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PipelineConfig:
    """Configuration for the marketing data pipeline"""
    eventhub_connection_string: str
    storage_account_url: str
    synapse_workspace_url: str
    synapse_pool_name: str
    ml_model_path: str
    data_quality_threshold: float = 0.98
    batch_size: int = 1000
    max_retries: int = 3

class MarketingDataValidator:
    """Validates marketing data quality against defined schemas and business rules"""
    
    def __init__(self, schema_path: str):
        with open(schema_path, 'r') as f:
            self.schema = json.load(f)
    
    def validate_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a single record against the schema"""
        try:
            validate(instance=record, schema=self.schema)
            return {"valid": True, "errors": []}
        except ValidationError as e:
            return {"valid": False, "errors": [str(e)]}
    
    def validate_batch(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate a batch of records"""
        valid_count = 0
        total_count = len(records)
        errors = []
        
        for i, record in enumerate(records):
            result = self.validate_record(record)
            if not result["valid"]:
                errors.append(f"Record {i}: {result['errors']}")
            else:
                valid_count += 1
        
        quality_score = valid_count / total_count if total_count > 0 else 0
        
        return {
            "quality_score": quality_score,
            "valid_count": valid_count,
            "total_count": total_count,
            "errors": errors,
            "meets_threshold": quality_score >= 0.98
        }

class LeadScoringModel:
    """Machine learning model for lead scoring"""
    
    def __init__(self, model_path: str = None):
        self.model = None
        self.feature_columns = [
            'company_size_numeric', 'industry_encoded', 'email_opens', 
            'email_clicks', 'website_visits', 'page_views', 'form_submissions',
            'content_downloads', 'webinar_attendance', 'days_since_created'
        ]
        self.model_path = model_path
        if model_path and os.path.exists(model_path):
            self.load_model()
    
    def prepare_features(self, lead_data: Dict[str, Any]) -> np.ndarray:
        """Prepare features for the lead scoring model"""
        features = []
        
        # Company size encoding
        company_size_map = {'startup': 1, 'small': 2, 'medium': 3, 'large': 4, 'enterprise': 5}
        features.append(company_size_map.get(lead_data.get('company_size', 'small'), 2))
        
        # Industry encoding (simplified)
        industry_map = {
            'Technology': 1, 'Healthcare': 2, 'Finance': 3, 'Manufacturing': 4,
            'Retail': 5, 'Education': 6, 'Government': 7, 'Non-Profit': 8
        }
        features.append(industry_map.get(lead_data.get('industry', 'Other'), 9))
        
        # Engagement features
        engagement = lead_data.get('engagement_data', {})
        features.append(engagement.get('email_opens', 0))
        features.append(engagement.get('email_clicks', 0))
        features.append(engagement.get('website_visits', 0))
        features.append(engagement.get('page_views', 0))
        features.append(engagement.get('form_submissions', 0))
        features.append(engagement.get('content_downloads', 0))
        features.append(engagement.get('webinar_attendance', 0))
        
        # Time-based feature
        created_date = datetime.fromisoformat(lead_data.get('created_date', datetime.utcnow().isoformat()))
        days_since_created = (datetime.utcnow() - created_date).days
        features.append(days_since_created)
        
        return np.array(features).reshape(1, -1)
    
    def train_model(self, training_data: List[Dict[str, Any]]):
        """Train the lead scoring model"""
        X = []
        y = []
        
        for lead in training_data:
            features = self.prepare_features(lead)
            X.append(features[0])
            
            # Convert conversion status to binary
            converted = lead.get('conversion_data', {}).get('converted', False)
            y.append(1 if converted else 0)
        
        X = np.array(X)
        y = np.array(y)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Train model
        self.model = GradientBoostingClassifier(n_estimators=100, random_state=42)
        self.model.fit(X_train, y_train)
        
        # Evaluate model
        y_pred = self.model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        
        logger.info(f"Lead scoring model trained with accuracy: {accuracy:.3f}")
        
        # Save model
        if self.model_path:
            joblib.dump(self.model, self.model_path)
        
        return accuracy
    
    def predict_score(self, lead_data: Dict[str, Any]) -> float:
        """Predict lead score"""
        if self.model is None:
            # Return default score if model not trained
            return 50.0
        
        features = self.prepare_features(lead_data)
        probability = self.model.predict_proba(features)[0][1]  # Probability of conversion
        score = probability * 100  # Convert to 0-100 scale
        return round(score, 1)
    
    def load_model(self):
        """Load trained model from file"""
        try:
            self.model = joblib.load(self.model_path)
            logger.info("Lead scoring model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            self.model = None

class AttributionEngine:
    """Handles marketing attribution calculations"""
    
    def __init__(self):
        self.attribution_models = {
            'first_touch': self._first_touch_attribution,
            'last_touch': self._last_touch_attribution,
            'linear': self._linear_attribution,
            'time_decay': self._time_decay_attribution
        }
    
    def calculate_attribution(self, touchpoints: List[Dict[str, Any]], 
                            conversion_value: float, 
                            model: str = 'linear') -> Dict[str, Any]:
        """Calculate attribution for a conversion"""
        if model not in self.attribution_models:
            raise ValueError(f"Unknown attribution model: {model}")
        
        attribution_func = self.attribution_models[model]
        return attribution_func(touchpoints, conversion_value)
    
    def _first_touch_attribution(self, touchpoints: List[Dict[str, Any]], 
                                conversion_value: float) -> Dict[str, Any]:
        """First touch attribution - all credit to first touchpoint"""
        if not touchpoints:
            return {"channels": [], "total_touchpoints": 0}
        
        first_touch = touchpoints[0]
        return {
            "channels": [{
                "channel": first_touch.get('channel', 'Unknown'),
                "touchpoints": 1,
                "attributed_value": conversion_value,
                "percentage": 100.0
            }],
            "total_touchpoints": 1
        }
    
    def _last_touch_attribution(self, touchpoints: List[Dict[str, Any]], 
                               conversion_value: float) -> Dict[str, Any]:
        """Last touch attribution - all credit to last touchpoint"""
        if not touchpoints:
            return {"channels": [], "total_touchpoints": 0}
        
        last_touch = touchpoints[-1]
        return {
            "channels": [{
                "channel": last_touch.get('channel', 'Unknown'),
                "touchpoints": 1,
                "attributed_value": conversion_value,
                "percentage": 100.0
            }],
            "total_touchpoints": 1
        }
    
    def _linear_attribution(self, touchpoints: List[Dict[str, Any]], 
                           conversion_value: float) -> Dict[str, Any]:
        """Linear attribution - equal credit to all touchpoints"""
        if not touchpoints:
            return {"channels": [], "total_touchpoints": 0}
        
        channel_attribution = {}
        for touchpoint in touchpoints:
            channel = touchpoint.get('channel', 'Unknown')
            if channel not in channel_attribution:
                channel_attribution[channel] = {
                    "touchpoints": 0,
                    "attributed_value": 0.0
                }
            channel_attribution[channel]["touchpoints"] += 1
        
        # Distribute value equally
        value_per_touchpoint = conversion_value / len(touchpoints)
        for channel_data in channel_attribution.values():
            channel_data["attributed_value"] = channel_data["touchpoints"] * value_per_touchpoint
        
        # Convert to list format
        channels = []
        for channel, data in channel_attribution.items():
            percentage = (data["attributed_value"] / conversion_value) * 100
            channels.append({
                "channel": channel,
                "touchpoints": data["touchpoints"],
                "attributed_value": round(data["attributed_value"], 2),
                "percentage": round(percentage, 1)
            })
        
        return {
            "channels": channels,
            "total_touchpoints": len(touchpoints)
        }
    
    def _time_decay_attribution(self, touchpoints: List[Dict[str, Any]], 
                               conversion_value: float) -> Dict[str, Any]:
        """Time decay attribution - more credit to recent touchpoints"""
        if not touchpoints:
            return {"channels": [], "total_touchpoints": 0}
        
        # Calculate time decay weights
        conversion_time = datetime.utcnow()
        weights = []
        
        for touchpoint in touchpoints:
            touchpoint_time = datetime.fromisoformat(touchpoint.get('timestamp', conversion_time.isoformat()))
            days_diff = (conversion_time - touchpoint_time).days
            weight = 1.0 / (1.0 + days_diff)  # Exponential decay
            weights.append(weight)
        
        total_weight = sum(weights)
        
        # Distribute value based on weights
        channel_attribution = {}
        for i, touchpoint in enumerate(touchpoints):
            channel = touchpoint.get('channel', 'Unknown')
            if channel not in channel_attribution:
                channel_attribution[channel] = {
                    "touchpoints": 0,
                    "attributed_value": 0.0
                }
            channel_attribution[channel]["touchpoints"] += 1
            channel_attribution[channel]["attributed_value"] += (weights[i] / total_weight) * conversion_value
        
        # Convert to list format
        channels = []
        for channel, data in channel_attribution.items():
            percentage = (data["attributed_value"] / conversion_value) * 100
            channels.append({
                "channel": channel,
                "touchpoints": data["touchpoints"],
                "attributed_value": round(data["attributed_value"], 2),
                "percentage": round(percentage, 1)
            })
        
        return {
            "channels": channels,
            "total_touchpoints": len(touchpoints)
        }

class MarketingDataIngestion:
    """Handles real-time and batch data ingestion for marketing domain"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.credential = DefaultAzureCredential()
        self.eventhub_client = EventHubProducerClient.from_connection_string(
            config.eventhub_connection_string
        )
        self.blob_client = BlobServiceClient(
            account_url=config.storage_account_url,
            credential=self.credential
        )
    
    def ingest_campaign_data(self, data: List[Dict[str, Any]]) -> bool:
        """Ingest campaign data via Event Hubs"""
        try:
            with self.eventhub_client as producer:
                for record in data:
                    event_data = EventData(json.dumps(record))
                    event_data.properties = {"event_type": "campaign_update", "domain": "marketing"}
                    producer.send_batch([event_data])
            
            logger.info(f"Successfully ingested {len(data)} campaign records")
            return True
        except Exception as e:
            logger.error(f"Failed to ingest campaign data: {str(e)}")
            return False
    
    def ingest_lead_data(self, data: List[Dict[str, Any]]) -> bool:
        """Ingest lead data via Event Hubs"""
        try:
            with self.eventhub_client as producer:
                for record in data:
                    event_data = EventData(json.dumps(record))
                    event_data.properties = {"event_type": "lead_update", "domain": "marketing"}
                    producer.send_batch([event_data])
            
            logger.info(f"Successfully ingested {len(data)} lead records")
            return True
        except Exception as e:
            logger.error(f"Failed to ingest lead data: {str(e)}")
            return False
    
    def ingest_engagement_data(self, data: List[Dict[str, Any]]) -> bool:
        """Ingest engagement data via Event Hubs"""
        try:
            with self.eventhub_client as producer:
                for record in data:
                    event_data = EventData(json.dumps(record))
                    event_data.properties = {"event_type": "engagement_update", "domain": "marketing"}
                    producer.send_batch([event_data])
            
            logger.info(f"Successfully ingested {len(data)} engagement records")
            return True
        except Exception as e:
            logger.error(f"Failed to ingest engagement data: {str(e)}")
            return False

class MarketingDataProcessor:
    """Processes and transforms marketing data"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.credential = DefaultAzureCredential()
        self.synapse_client = ArtifactsClient(
            endpoint=config.synapse_workspace_url,
            credential=self.credential
        )
        self.lead_scoring_model = LeadScoringModel(config.ml_model_path)
        self.attribution_engine = AttributionEngine()
    
    def process_campaign_data(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process and clean campaign data"""
        processed_data = []
        
        for record in raw_data:
            # Calculate derived metrics
            spent_amount = float(record.get("spent_amount", 0))
            budget = float(record.get("budget", 0))
            impressions = int(record.get("actual_metrics", {}).get("impressions", 0))
            clicks = int(record.get("actual_metrics", {}).get("clicks", 0))
            conversions = int(record.get("actual_metrics", {}).get("conversions", 0))
            revenue = float(record.get("actual_metrics", {}).get("revenue", 0))
            
            # Calculate metrics
            ctr = (clicks / impressions * 100) if impressions > 0 else 0
            conversion_rate = (conversions / clicks * 100) if clicks > 0 else 0
            cpa = (spent_amount / conversions) if conversions > 0 else 0
            roi = ((revenue - spent_amount) / spent_amount) if spent_amount > 0 else 0
            
            processed_record = {
                "campaign_id": record.get("campaign_id", "").upper(),
                "campaign_name": record.get("campaign_name", "").strip(),
                "campaign_type": record.get("campaign_type", "Brand Awareness"),
                "channel": record.get("channel", "Email Marketing"),
                "start_date": record.get("start_date", datetime.utcnow().isoformat()),
                "end_date": record.get("end_date", datetime.utcnow().isoformat()),
                "budget": budget,
                "spent_amount": spent_amount,
                "status": record.get("status", "draft"),
                "target_audience": record.get("target_audience", ""),
                "campaign_objective": record.get("campaign_objective", "Brand Awareness"),
                "actual_metrics": {
                    "impressions": impressions,
                    "clicks": clicks,
                    "conversions": conversions,
                    "ctr": round(ctr, 2),
                    "conversion_rate": round(conversion_rate, 2),
                    "cpa": round(cpa, 2),
                    "roi": round(roi, 2),
                    "revenue": revenue
                },
                "created_date": record.get("created_date", datetime.utcnow().isoformat()),
                "last_updated": datetime.utcnow().isoformat()
            }
            
            # Add optional fields if present
            if "target_metrics" in record:
                processed_record["target_metrics"] = record["target_metrics"]
            
            if "creative_elements" in record:
                processed_record["creative_elements"] = record["creative_elements"]
            
            if "geographic_targeting" in record:
                processed_record["geographic_targeting"] = record["geographic_targeting"]
            
            processed_data.append(processed_record)
        
        return processed_data
    
    def process_lead_data(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process and clean lead data with scoring"""
        processed_data = []
        
        for record in raw_data:
            # Calculate lead score using ML model
            lead_score = self.lead_scoring_model.predict_score(record)
            
            # Determine lead stage based on score and engagement
            engagement_data = record.get("engagement_data", {})
            total_engagement = sum([
                engagement_data.get("email_opens", 0),
                engagement_data.get("email_clicks", 0),
                engagement_data.get("website_visits", 0),
                engagement_data.get("form_submissions", 0)
            ])
            
            if lead_score >= 80 and total_engagement >= 10:
                lead_stage = "intent"
            elif lead_score >= 60 and total_engagement >= 5:
                lead_stage = "consideration"
            elif lead_score >= 40:
                lead_stage = "interest"
            else:
                lead_stage = "awareness"
            
            processed_record = {
                "lead_id": record.get("lead_id", "").upper(),
                "email": record.get("email", "").lower().strip(),
                "first_name": record.get("first_name", "").strip().title(),
                "last_name": record.get("last_name", "").strip().title(),
                "company": record.get("company", "").strip(),
                "job_title": record.get("job_title", "").strip(),
                "industry": record.get("industry", "Other"),
                "company_size": record.get("company_size", "small"),
                "lead_source": record.get("lead_source", "Website"),
                "lead_score": lead_score,
                "lead_status": record.get("lead_status", "new"),
                "lead_stage": lead_stage,
                "phone": self._normalize_phone(record.get("phone", "")),
                "created_date": record.get("created_date", datetime.utcnow().isoformat()),
                "last_updated": datetime.utcnow().isoformat()
            }
            
            # Add address if present
            if "address" in record:
                processed_record["address"] = self._process_address(record["address"])
            
            # Add engagement data
            if "engagement_data" in record:
                processed_record["engagement_data"] = record["engagement_data"]
            
            # Add campaign attribution
            if "campaign_attribution" in record:
                processed_record["campaign_attribution"] = record["campaign_attribution"]
            
            # Add conversion data
            if "conversion_data" in record:
                processed_record["conversion_data"] = record["conversion_data"]
            
            processed_data.append(processed_record)
        
        return processed_data
    
    def process_attribution_data(self, touchpoints: List[Dict[str, Any]], 
                                conversion_value: float, 
                                model: str = "linear") -> Dict[str, Any]:
        """Process attribution data using specified model"""
        return self.attribution_engine.calculate_attribution(
            touchpoints, conversion_value, model
        )
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number to E.164 format"""
        if not phone:
            return ""
        
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone))
        
        # Add country code if missing (assuming US)
        if len(digits) == 10:
            return f"+1{digits}"
        elif len(digits) == 11 and digits.startswith('1'):
            return f"+{digits}"
        else:
            return f"+{digits}"
    
    def _process_address(self, address: Dict[str, Any]) -> Dict[str, Any]:
        """Process and clean address data"""
        return {
            "street": address.get("street", "").strip(),
            "city": address.get("city", "").strip().title(),
            "state": address.get("state", "").strip().upper(),
            "postal_code": address.get("postal_code", "").strip(),
            "country": address.get("country", "").strip().title()
        }

class MarketingDataServing:
    """Serves processed marketing data via APIs"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.credential = DefaultAzureCredential()
    
    def get_campaign_analytics(self, campaign_id: str) -> Optional[Dict[str, Any]]:
        """Get campaign analytics"""
        # This would typically query the data warehouse
        # For now, return a mock response
        return {
            "campaign_id": campaign_id,
            "campaign_name": "Q1 Product Launch",
            "metrics": {
                "impressions": 1000000,
                "clicks": 50000,
                "conversions": 2500,
                "ctr": 5.0,
                "conversion_rate": 5.0,
                "roi": 3.2
            },
            "spend": {
                "budget": 100000.00,
                "spent": 95000.00,
                "remaining": 5000.00
            },
            "performance": {
                "status": "active",
                "start_date": "2024-01-01",
                "end_date": "2024-03-31"
            }
        }
    
    def get_lead_analytics(self, start_date: str, end_date: str, 
                          source: Optional[str] = None, 
                          status: Optional[str] = None) -> Dict[str, Any]:
        """Get lead analytics for a given period"""
        # This would typically query the data warehouse
        # For now, return a mock response
        return {
            "period": f"{start_date} to {end_date}",
            "total_leads": 5000,
            "qualified_leads": 2500,
            "conversion_rate": 50.0,
            "top_sources": [
                {
                    "source": "Google Ads",
                    "leads": 2000,
                    "conversion_rate": 60.0
                }
            ],
            "lead_scores": {
                "average": 75.5,
                "distribution": {
                    "hot": 500,
                    "warm": 1500,
                    "cold": 3000
                }
            }
        }
    
    def get_attribution_analysis(self, customer_id: str, conversion_id: str, 
                                model: str = "linear") -> Dict[str, Any]:
        """Get attribution analysis for a conversion"""
        # This would typically query the data warehouse
        # For now, return a mock response
        return {
            "conversion_id": conversion_id,
            "customer_id": customer_id,
            "total_value": 10000.00,
            "attribution": {
                "channels": [
                    {
                        "channel": "Google Ads",
                        "touchpoints": 3,
                        "attributed_value": 4000.00,
                        "percentage": 40.0
                    },
                    {
                        "channel": "Email",
                        "touchpoints": 2,
                        "attributed_value": 3000.00,
                        "percentage": 30.0
                    },
                    {
                        "channel": "Social Media",
                        "touchpoints": 1,
                        "attributed_value": 3000.00,
                        "percentage": 30.0
                    }
                ],
                "model": model,
                "total_touchpoints": 6
            }
        }

class MarketingDataPipeline:
    """Main pipeline orchestrator for marketing domain"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.ingestion = MarketingDataIngestion(config)
        self.processor = MarketingDataProcessor(config)
        self.serving = MarketingDataServing(config)
        self.validator = MarketingDataValidator("contracts/campaign_schema.json")
    
    def run_campaign_pipeline(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run the complete campaign data pipeline"""
        logger.info("Starting campaign data pipeline")
        
        # Process data
        processed_data = self.processor.process_campaign_data(raw_data)
        
        # Validate data quality
        quality_result = self.validator.validate_batch(processed_data)
        
        if not quality_result["meets_threshold"]:
            logger.error(f"Data quality below threshold: {quality_result['quality_score']}")
            return {"success": False, "quality_score": quality_result["quality_score"]}
        
        # Ingest processed data
        success = self.ingestion.ingest_campaign_data(processed_data)
        
        if success:
            logger.info("Campaign pipeline completed successfully")
            return {
                "success": True,
                "records_processed": len(processed_data),
                "quality_score": quality_result["quality_score"]
            }
        else:
            logger.error("Campaign pipeline failed during ingestion")
            return {"success": False, "error": "Ingestion failed"}
    
    def run_lead_pipeline(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run the complete lead data pipeline"""
        logger.info("Starting lead data pipeline")
        
        # Process data
        processed_data = self.processor.process_lead_data(raw_data)
        
        # Validate data quality
        quality_result = self.validator.validate_batch(processed_data)
        
        if not quality_result["meets_threshold"]:
            logger.error(f"Data quality below threshold: {quality_result['quality_score']}")
            return {"success": False, "quality_score": quality_result["quality_score"]}
        
        # Ingest processed data
        success = self.ingestion.ingest_lead_data(processed_data)
        
        if success:
            logger.info("Lead pipeline completed successfully")
            return {
                "success": True,
                "records_processed": len(processed_data),
                "quality_score": quality_result["quality_score"]
            }
        else:
            logger.error("Lead pipeline failed during ingestion")
            return {"success": False, "error": "Ingestion failed"}
    
    def run_attribution_pipeline(self, touchpoints: List[Dict[str, Any]], 
                                conversion_value: float, 
                                model: str = "linear") -> Dict[str, Any]:
        """Run attribution analysis pipeline"""
        logger.info("Starting attribution analysis pipeline")
        
        try:
            attribution_result = self.processor.process_attribution_data(
                touchpoints, conversion_value, model
            )
            
            logger.info("Attribution analysis completed successfully")
            return {
                "success": True,
                "attribution": attribution_result
            }
        except Exception as e:
            logger.error(f"Attribution pipeline failed: {str(e)}")
            return {"success": False, "error": str(e)}

# Example usage
if __name__ == "__main__":
    import os
    
    config = PipelineConfig(
        eventhub_connection_string="your_eventhub_connection_string",
        storage_account_url="https://yourstorageaccount.blob.core.windows.net",
        synapse_workspace_url="https://yourworkspace.dev.azuresynapse.net",
        synapse_pool_name="marketing-pool",
        ml_model_path="models/lead_scoring_model.pkl"
    )
    
    pipeline = MarketingDataPipeline(config)
    
    # Example campaign data
    campaign_data = [
        {
            "campaign_id": "CAMP-001",
            "campaign_name": "Q1 Product Launch",
            "campaign_type": "Brand Awareness",
            "channel": "Google Ads",
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-03-31T23:59:59Z",
            "budget": 100000.00,
            "spent_amount": 95000.00,
            "status": "active",
            "target_audience": "B2B Technology Decision Makers",
            "actual_metrics": {
                "impressions": 1000000,
                "clicks": 50000,
                "conversions": 2500,
                "revenue": 300000.00
            }
        }
    ]
    
    # Run pipeline
    result = pipeline.run_campaign_pipeline(campaign_data)
    print(f"Pipeline result: {result}")

