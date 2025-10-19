"""
Sales Domain Data Pipeline
Handles ingestion, processing, and serving of sales data
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from azure.eventhub import EventHubProducerClient, EventData
from azure.storage.blob import BlobServiceClient
from azure.synapse.artifacts import ArtifactsClient
from azure.identity import DefaultAzureCredential
import pandas as pd
import pydantic
from jsonschema import validate, ValidationError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PipelineConfig:
    """Configuration for the sales data pipeline"""
    eventhub_connection_string: str
    storage_account_url: str
    synapse_workspace_url: str
    synapse_pool_name: str
    data_quality_threshold: float = 0.99
    batch_size: int = 1000
    max_retries: int = 3

class DataQualityValidator:
    """Validates data quality against defined schemas and business rules"""
    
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
            "meets_threshold": quality_score >= 0.99
        }

class SalesDataIngestion:
    """Handles real-time and batch data ingestion for sales domain"""
    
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
    
    def ingest_real_time_data(self, data: List[Dict[str, Any]], event_type: str) -> bool:
        """Ingest real-time data via Event Hubs"""
        try:
            with self.eventhub_client as producer:
                for record in data:
                    event_data = EventData(json.dumps(record))
                    event_data.properties = {"event_type": event_type, "domain": "sales"}
                    producer.send_batch([event_data])
            
            logger.info(f"Successfully ingested {len(data)} records via Event Hubs")
            return True
        except Exception as e:
            logger.error(f"Failed to ingest real-time data: {str(e)}")
            return False
    
    def ingest_batch_data(self, data: List[Dict[str, Any]], container: str, blob_name: str) -> bool:
        """Ingest batch data to Azure Storage"""
        try:
            # Convert to JSON and upload
            json_data = json.dumps(data, indent=2)
            blob_client = self.blob_client.get_blob_client(
                container=container,
                blob=blob_name
            )
            blob_client.upload_blob(json_data, overwrite=True)
            
            logger.info(f"Successfully uploaded batch data to {container}/{blob_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to ingest batch data: {str(e)}")
            return False

class SalesDataProcessor:
    """Processes and transforms sales data"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.credential = DefaultAzureCredential()
        self.synapse_client = ArtifactsClient(
            endpoint=config.synapse_workspace_url,
            credential=self.credential
        )
    
    def process_customer_data(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process and clean customer data"""
        processed_data = []
        
        for record in raw_data:
            # Data cleaning and transformation
            processed_record = {
                "customer_id": record.get("customer_id", "").upper(),
                "first_name": record.get("first_name", "").strip().title(),
                "last_name": record.get("last_name", "").strip().title(),
                "email": record.get("email", "").lower().strip(),
                "phone": self._normalize_phone(record.get("phone", "")),
                "company": record.get("company", "").strip(),
                "industry": record.get("industry", "Other"),
                "customer_segment": self._determine_segment(record),
                "lifetime_value": float(record.get("lifetime_value", 0)),
                "created_date": record.get("created_date", datetime.utcnow().isoformat()),
                "last_updated": datetime.utcnow().isoformat(),
                "status": record.get("status", "active")
            }
            
            # Add address if present
            if "address" in record:
                processed_record["address"] = self._process_address(record["address"])
            
            # Add preferences if present
            if "preferences" in record:
                processed_record["preferences"] = record["preferences"]
            
            processed_data.append(processed_record)
        
        return processed_data
    
    def process_transaction_data(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process and clean transaction data"""
        processed_data = []
        
        for record in raw_data:
            # Calculate derived fields
            unit_price = float(record.get("unit_price", 0))
            quantity = int(record.get("quantity", 0))
            discount = float(record.get("discount", 0))
            tax_rate = float(record.get("tax_rate", 0))
            
            subtotal = (unit_price * quantity) - discount
            tax_amount = subtotal * (tax_rate / 100)
            total_amount = subtotal + tax_amount
            
            processed_record = {
                "transaction_id": record.get("transaction_id", "").upper(),
                "customer_id": record.get("customer_id", "").upper(),
                "product_id": record.get("product_id", "").upper(),
                "quantity": quantity,
                "unit_price": unit_price,
                "total_amount": round(total_amount, 2),
                "discount": discount,
                "discount_percentage": round((discount / (unit_price * quantity)) * 100, 2) if unit_price * quantity > 0 else 0,
                "tax_amount": round(tax_amount, 2),
                "tax_rate": tax_rate,
                "transaction_date": record.get("transaction_date", datetime.utcnow().isoformat()),
                "sales_rep_id": record.get("sales_rep_id", "").upper(),
                "region": record.get("region", "North America"),
                "channel": record.get("channel", "Direct Sales"),
                "payment_method": record.get("payment_method", "Credit Card"),
                "currency": record.get("currency", "USD"),
                "order_status": record.get("order_status", "confirmed"),
                "created_date": datetime.utcnow().isoformat(),
                "last_updated": datetime.utcnow().isoformat()
            }
            
            # Add addresses if present
            if "shipping_address" in record:
                processed_record["shipping_address"] = self._process_address(record["shipping_address"])
            
            if "billing_address" in record:
                processed_record["billing_address"] = self._process_address(record["billing_address"])
            
            # Add notes if present
            if "notes" in record:
                processed_record["notes"] = record["notes"][:1000]  # Truncate to max length
            
            processed_data.append(processed_record)
        
        return processed_data
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number to E.164 format"""
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone))
        
        # Add country code if missing (assuming US)
        if len(digits) == 10:
            return f"+1{digits}"
        elif len(digits) == 11 and digits.startswith('1'):
            return f"+{digits}"
        else:
            return f"+{digits}"
    
    def _determine_segment(self, record: Dict[str, Any]) -> str:
        """Determine customer segment based on business rules"""
        lifetime_value = float(record.get("lifetime_value", 0))
        company_size = record.get("company_size", "unknown")
        
        if lifetime_value >= 100000 or company_size == "enterprise":
            return "Enterprise"
        elif lifetime_value >= 50000 or company_size == "mid-market":
            return "Mid-Market"
        elif lifetime_value >= 10000:
            return "SMB"
        elif lifetime_value >= 1000:
            return "Startup"
        else:
            return "Individual"
    
    def _process_address(self, address: Dict[str, Any]) -> Dict[str, Any]:
        """Process and clean address data"""
        return {
            "street": address.get("street", "").strip(),
            "city": address.get("city", "").strip().title(),
            "state": address.get("state", "").strip().upper(),
            "postal_code": address.get("postal_code", "").strip(),
            "country": address.get("country", "").strip().title()
        }

class SalesDataServing:
    """Serves processed sales data via APIs"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.credential = DefaultAzureCredential()
    
    def get_customer_360(self, customer_id: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive customer view"""
        # This would typically query the data warehouse
        # For now, return a mock response
        return {
            "customer_id": customer_id,
            "profile": {
                "name": "John Doe",
                "email": "john.doe@company.com",
                "company": "Acme Corp",
                "segment": "Enterprise"
            },
            "metrics": {
                "lifetime_value": 50000.00,
                "total_orders": 25,
                "last_order_date": "2024-01-15"
            },
            "status": "active"
        }
    
    def get_sales_analytics(self, start_date: str, end_date: str, 
                          region: Optional[str] = None, 
                          product: Optional[str] = None) -> Dict[str, Any]:
        """Get sales analytics for a given period"""
        # This would typically query the data warehouse
        # For now, return a mock response
        return {
            "period": f"{start_date} to {end_date}",
            "total_revenue": 1500000.00,
            "growth_rate": 12.5,
            "top_products": [
                {
                    "product_id": "PROD-001",
                    "revenue": 500000.00,
                    "growth": 15.2
                }
            ],
            "regional_breakdown": {
                "north": 600000.00,
                "south": 400000.00,
                "east": 300000.00,
                "west": 200000.00
            }
        }

class SalesDataPipeline:
    """Main pipeline orchestrator for sales domain"""
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.ingestion = SalesDataIngestion(config)
        self.processor = SalesDataProcessor(config)
        self.serving = SalesDataServing(config)
        self.validator = DataQualityValidator("contracts/customer_schema.json")
    
    def run_customer_pipeline(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run the complete customer data pipeline"""
        logger.info("Starting customer data pipeline")
        
        # Process data
        processed_data = self.processor.process_customer_data(raw_data)
        
        # Validate data quality
        quality_result = self.validator.validate_batch(processed_data)
        
        if not quality_result["meets_threshold"]:
            logger.error(f"Data quality below threshold: {quality_result['quality_score']}")
            return {"success": False, "quality_score": quality_result["quality_score"]}
        
        # Ingest processed data
        success = self.ingestion.ingest_real_time_data(processed_data, "customer_update")
        
        if success:
            logger.info("Customer pipeline completed successfully")
            return {
                "success": True,
                "records_processed": len(processed_data),
                "quality_score": quality_result["quality_score"]
            }
        else:
            logger.error("Customer pipeline failed during ingestion")
            return {"success": False, "error": "Ingestion failed"}
    
    def run_transaction_pipeline(self, raw_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run the complete transaction data pipeline"""
        logger.info("Starting transaction data pipeline")
        
        # Process data
        processed_data = self.processor.process_transaction_data(raw_data)
        
        # Validate data quality
        quality_result = self.validator.validate_batch(processed_data)
        
        if not quality_result["meets_threshold"]:
            logger.error(f"Data quality below threshold: {quality_result['quality_score']}")
            return {"success": False, "quality_score": quality_result["quality_score"]}
        
        # Ingest processed data
        success = self.ingestion.ingest_real_time_data(processed_data, "transaction_update")
        
        if success:
            logger.info("Transaction pipeline completed successfully")
            return {
                "success": True,
                "records_processed": len(processed_data),
                "quality_score": quality_result["quality_score"]
            }
        else:
            logger.error("Transaction pipeline failed during ingestion")
            return {"success": False, "error": "Ingestion failed"}

# Example usage
if __name__ == "__main__":
    config = PipelineConfig(
        eventhub_connection_string="your_eventhub_connection_string",
        storage_account_url="https://yourstorageaccount.blob.core.windows.net",
        synapse_workspace_url="https://yourworkspace.dev.azuresynapse.net",
        synapse_pool_name="sales-pool"
    )
    
    pipeline = SalesDataPipeline(config)
    
    # Example customer data
    customer_data = [
        {
            "customer_id": "CUST-001",
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@company.com",
            "phone": "+1-555-123-4567",
            "company": "Acme Corp",
            "industry": "Technology",
            "lifetime_value": 50000.00,
            "created_date": "2024-01-01T00:00:00Z",
            "status": "active"
        }
    ]
    
    # Run pipeline
    result = pipeline.run_customer_pipeline(customer_data)
    print(f"Pipeline result: {result}")
