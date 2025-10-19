"""
Unit tests for Sales Domain Data Pipeline
"""

import pytest
import json
from datetime import datetime
from unittest.mock import Mock, patch
from sales_data_pipeline import (
    SalesDataPipeline, 
    SalesDataProcessor, 
    DataQualityValidator,
    PipelineConfig
)

class TestDataQualityValidator:
    """Test data quality validation"""
    
    def setup_method(self):
        """Set up test fixtures"""
        self.schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "pattern": "^CUST-[0-9]{6}$"
                },
                "email": {
                    "type": "string",
                    "format": "email"
                },
                "lifetime_value": {
                    "type": "number",
                    "minimum": 0
                }
            },
            "required": ["customer_id", "email"]
        }
        
        # Create a temporary schema file
        with open("test_schema.json", "w") as f:
            json.dump(self.schema, f)
        
        self.validator = DataQualityValidator("test_schema.json")
    
    def teardown_method(self):
        """Clean up test fixtures"""
        import os
        if os.path.exists("test_schema.json"):
            os.remove("test_schema.json")
    
    def test_valid_record(self):
        """Test validation of a valid record"""
        valid_record = {
            "customer_id": "CUST-123456",
            "email": "test@example.com",
            "lifetime_value": 1000.00
        }
        
        result = self.validator.validate_record(valid_record)
        assert result["valid"] == True
        assert len(result["errors"]) == 0
    
    def test_invalid_customer_id(self):
        """Test validation with invalid customer ID"""
        invalid_record = {
            "customer_id": "INVALID-ID",
            "email": "test@example.com",
            "lifetime_value": 1000.00
        }
        
        result = self.validator.validate_record(invalid_record)
        assert result["valid"] == False
        assert len(result["errors"]) > 0
    
    def test_invalid_email(self):
        """Test validation with invalid email"""
        invalid_record = {
            "customer_id": "CUST-123456",
            "email": "invalid-email",
            "lifetime_value": 1000.00
        }
        
        result = self.validator.validate_record(invalid_record)
        assert result["valid"] == False
        assert len(result["errors"]) > 0
    
    def test_missing_required_field(self):
        """Test validation with missing required field"""
        invalid_record = {
            "customer_id": "CUST-123456",
            "lifetime_value": 1000.00
        }
        
        result = self.validator.validate_record(invalid_record)
        assert result["valid"] == False
        assert len(result["errors"]) > 0
    
    def test_batch_validation(self):
        """Test batch validation"""
        records = [
            {
                "customer_id": "CUST-123456",
                "email": "test1@example.com",
                "lifetime_value": 1000.00
            },
            {
                "customer_id": "INVALID-ID",
                "email": "test2@example.com",
                "lifetime_value": 2000.00
            },
            {
                "customer_id": "CUST-789012",
                "email": "test3@example.com",
                "lifetime_value": 3000.00
            }
        ]
        
        result = self.validator.validate_batch(records)
        assert result["valid_count"] == 2
        assert result["total_count"] == 3
        assert result["quality_score"] == 2/3
        assert len(result["errors"]) == 1

class TestSalesDataProcessor:
    """Test sales data processing"""
    
    def setup_method(self):
        """Set up test fixtures"""
        self.config = PipelineConfig(
            eventhub_connection_string="test_connection",
            storage_account_url="https://test.blob.core.windows.net",
            synapse_workspace_url="https://test.dev.azuresynapse.net",
            synapse_pool_name="test-pool"
        )
        self.processor = SalesDataProcessor(self.config)
    
    def test_process_customer_data(self):
        """Test customer data processing"""
        raw_data = [
            {
                "customer_id": "cust-001",
                "first_name": "john",
                "last_name": "doe",
                "email": "JOHN.DOE@COMPANY.COM",
                "phone": "555-123-4567",
                "company": "acme corp",
                "industry": "Technology",
                "lifetime_value": "50000.00",
                "created_date": "2024-01-01T00:00:00Z",
                "status": "active"
            }
        ]
        
        processed_data = self.processor.process_customer_data(raw_data)
        
        assert len(processed_data) == 1
        record = processed_data[0]
        assert record["customer_id"] == "CUST-001"
        assert record["first_name"] == "John"
        assert record["last_name"] == "Doe"
        assert record["email"] == "john.doe@company.com"
        assert record["phone"] == "+15551234567"
        assert record["company"] == "Acme Corp"
        assert record["lifetime_value"] == 50000.00
        assert record["customer_segment"] == "Enterprise"
    
    def test_process_transaction_data(self):
        """Test transaction data processing"""
        raw_data = [
            {
                "transaction_id": "txn-001",
                "customer_id": "cust-001",
                "product_id": "prod-001",
                "quantity": "2",
                "unit_price": "100.00",
                "discount": "10.00",
                "tax_rate": "8.5",
                "transaction_date": "2024-01-15T10:30:00Z",
                "sales_rep_id": "rep-001",
                "region": "North America",
                "channel": "Direct Sales",
                "currency": "USD",
                "order_status": "confirmed"
            }
        ]
        
        processed_data = self.processor.process_transaction_data(raw_data)
        
        assert len(processed_data) == 1
        record = processed_data[0]
        assert record["transaction_id"] == "TXN-001"
        assert record["customer_id"] == "CUST-001"
        assert record["product_id"] == "PROD-001"
        assert record["quantity"] == 2
        assert record["unit_price"] == 100.00
        assert record["total_amount"] == 201.70  # (2*100 - 10) * 1.085
        assert record["discount"] == 10.00
        assert record["tax_amount"] == 16.15
        assert record["discount_percentage"] == 5.0
    
    def test_normalize_phone(self):
        """Test phone number normalization"""
        assert self.processor._normalize_phone("555-123-4567") == "+15551234567"
        assert self.processor._normalize_phone("(555) 123-4567") == "+15551234567"
        assert self.processor._normalize_phone("15551234567") == "+15551234567"
        assert self.processor._normalize_phone("+15551234567") == "+15551234567"
    
    def test_determine_segment(self):
        """Test customer segment determination"""
        # Enterprise
        record = {"lifetime_value": 150000, "company_size": "enterprise"}
        assert self.processor._determine_segment(record) == "Enterprise"
        
        # Mid-Market
        record = {"lifetime_value": 75000, "company_size": "mid-market"}
        assert self.processor._determine_segment(record) == "Mid-Market"
        
        # SMB
        record = {"lifetime_value": 25000}
        assert self.processor._determine_segment(record) == "SMB"
        
        # Startup
        record = {"lifetime_value": 5000}
        assert self.processor._determine_segment(record) == "Startup"
        
        # Individual
        record = {"lifetime_value": 500}
        assert self.processor._determine_segment(record) == "Individual"
    
    def test_process_address(self):
        """Test address processing"""
        raw_address = {
            "street": "123 main st",
            "city": "new york",
            "state": "ny",
            "postal_code": "10001",
            "country": "usa"
        }
        
        processed_address = self.processor._process_address(raw_address)
        
        assert processed_address["street"] == "123 main st"
        assert processed_address["city"] == "New York"
        assert processed_address["state"] == "NY"
        assert processed_address["postal_code"] == "10001"
        assert processed_address["country"] == "Usa"

class TestSalesDataPipeline:
    """Test main pipeline orchestrator"""
    
    def setup_method(self):
        """Set up test fixtures"""
        self.config = PipelineConfig(
            eventhub_connection_string="test_connection",
            storage_account_url="https://test.blob.core.windows.net",
            synapse_workspace_url="https://test.dev.azuresynapse.net",
            synapse_pool_name="test-pool"
        )
        
        # Create a temporary schema file
        schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "email": {"type": "string", "format": "email"},
                "lifetime_value": {"type": "number", "minimum": 0}
            },
            "required": ["customer_id", "email"]
        }
        
        with open("test_schema.json", "w") as f:
            json.dump(schema, f)
        
        self.pipeline = SalesDataPipeline(self.config)
    
    def teardown_method(self):
        """Clean up test fixtures"""
        import os
        if os.path.exists("test_schema.json"):
            os.remove("test_schema.json")
    
    @patch('sales_data_pipeline.SalesDataIngestion.ingest_real_time_data')
    def test_run_customer_pipeline_success(self, mock_ingest):
        """Test successful customer pipeline execution"""
        mock_ingest.return_value = True
        
        raw_data = [
            {
                "customer_id": "CUST-001",
                "first_name": "John",
                "last_name": "Doe",
                "email": "john.doe@company.com",
                "company": "Acme Corp",
                "lifetime_value": 50000.00,
                "created_date": "2024-01-01T00:00:00Z",
                "status": "active"
            }
        ]
        
        result = self.pipeline.run_customer_pipeline(raw_data)
        
        assert result["success"] == True
        assert result["records_processed"] == 1
        assert result["quality_score"] == 1.0
        mock_ingest.assert_called_once()
    
    @patch('sales_data_pipeline.SalesDataIngestion.ingest_real_time_data')
    def test_run_customer_pipeline_ingestion_failure(self, mock_ingest):
        """Test customer pipeline with ingestion failure"""
        mock_ingest.return_value = False
        
        raw_data = [
            {
                "customer_id": "CUST-001",
                "first_name": "John",
                "last_name": "Doe",
                "email": "john.doe@company.com",
                "company": "Acme Corp",
                "lifetime_value": 50000.00,
                "created_date": "2024-01-01T00:00:00Z",
                "status": "active"
            }
        ]
        
        result = self.pipeline.run_customer_pipeline(raw_data)
        
        assert result["success"] == False
        assert "error" in result
        assert result["error"] == "Ingestion failed"
    
    def test_run_customer_pipeline_quality_failure(self):
        """Test customer pipeline with data quality failure"""
        raw_data = [
            {
                "customer_id": "INVALID-ID",  # Invalid format
                "first_name": "John",
                "last_name": "Doe",
                "email": "invalid-email",  # Invalid email
                "company": "Acme Corp",
                "lifetime_value": 50000.00,
                "created_date": "2024-01-01T00:00:00Z",
                "status": "active"
            }
        ]
        
        result = self.pipeline.run_customer_pipeline(raw_data)
        
        assert result["success"] == False
        assert result["quality_score"] < 0.99

class TestPipelineConfig:
    """Test pipeline configuration"""
    
    def test_config_creation(self):
        """Test configuration object creation"""
        config = PipelineConfig(
            eventhub_connection_string="test_connection",
            storage_account_url="https://test.blob.core.windows.net",
            synapse_workspace_url="https://test.dev.azuresynapse.net",
            synapse_pool_name="test-pool"
        )
        
        assert config.eventhub_connection_string == "test_connection"
        assert config.storage_account_url == "https://test.blob.core.windows.net"
        assert config.synapse_workspace_url == "https://test.dev.azuresynapse.net"
        assert config.synapse_pool_name == "test-pool"
        assert config.data_quality_threshold == 0.99
        assert config.batch_size == 1000
        assert config.max_retries == 3

# Integration tests
class TestSalesDataIntegration:
    """Integration tests for sales data pipeline"""
    
    @pytest.fixture
    def sample_customer_data(self):
        """Sample customer data for testing"""
        return [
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
                "status": "active",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "state": "NY",
                    "postal_code": "10001",
                    "country": "USA"
                }
            },
            {
                "customer_id": "CUST-002",
                "first_name": "Jane",
                "last_name": "Smith",
                "email": "jane.smith@company.com",
                "phone": "+1-555-987-6543",
                "company": "Tech Corp",
                "industry": "Healthcare",
                "lifetime_value": 75000.00,
                "created_date": "2024-01-02T00:00:00Z",
                "status": "active"
            }
        ]
    
    @pytest.fixture
    def sample_transaction_data(self):
        """Sample transaction data for testing"""
        return [
            {
                "transaction_id": "TXN-001",
                "customer_id": "CUST-001",
                "product_id": "PROD-001",
                "quantity": 2,
                "unit_price": 100.00,
                "discount": 10.00,
                "tax_rate": 8.5,
                "transaction_date": "2024-01-15T10:30:00Z",
                "sales_rep_id": "REP-001",
                "region": "North America",
                "channel": "Direct Sales",
                "currency": "USD",
                "order_status": "confirmed"
            }
        ]
    
    def test_end_to_end_customer_pipeline(self, sample_customer_data):
        """Test end-to-end customer pipeline"""
        config = PipelineConfig(
            eventhub_connection_string="test_connection",
            storage_account_url="https://test.blob.core.windows.net",
            synapse_workspace_url="https://test.dev.azuresynapse.net",
            synapse_pool_name="test-pool"
        )
        
        # Create a temporary schema file
        schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "first_name": {"type": "string"},
                "last_name": {"type": "string"},
                "email": {"type": "string", "format": "email"},
                "company": {"type": "string"},
                "customer_segment": {"type": "string"},
                "lifetime_value": {"type": "number", "minimum": 0},
                "created_date": {"type": "string"},
                "last_updated": {"type": "string"},
                "status": {"type": "string"}
            },
            "required": ["customer_id", "first_name", "last_name", "email", "company", "customer_segment", "created_date", "last_updated", "status"]
        }
        
        with open("test_schema.json", "w") as f:
            json.dump(schema, f)
        
        try:
            pipeline = SalesDataPipeline(config)
            
            with patch('sales_data_pipeline.SalesDataIngestion.ingest_real_time_data') as mock_ingest:
                mock_ingest.return_value = True
                
                result = pipeline.run_customer_pipeline(sample_customer_data)
                
                assert result["success"] == True
                assert result["records_processed"] == 2
                assert result["quality_score"] == 1.0
                mock_ingest.assert_called_once()
        finally:
            import os
            if os.path.exists("test_schema.json"):
                os.remove("test_schema.json")

if __name__ == "__main__":
    pytest.main([__file__])
