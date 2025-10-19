# Development Environment Configuration

environment = "dev"
location = "East US"
project_name = "datamesh"

# Cost and ownership
cost_center = "IT-Development"
owner = "data-platform-team"

# Synapse configuration
synapse_admin_username = "synapseadmin"
synapse_admin_password = "DevPassword123!"
synapse_sku_name = "DW100c"

# Spark configuration
spark_node_count = 2

# Event Hubs configuration
eventhub_capacity = 1

# Logging configuration
log_retention_days = 7

# API Management configuration
publisher_name = "Data Platform Team"
publisher_email = "admin@company.com"
apim_sku = "Developer_1"

# Alerting
alert_email = "dev-alerts@company.com"

# Security settings
enable_private_endpoints = false
enable_diagnostic_settings = true
backup_retention_days = 7
enable_soft_delete = true
purge_protection_enabled = false

# Network configuration
vnet_address_space = ["10.0.0.0/16"]
subnet_address_prefixes = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
allowed_ip_ranges = ["0.0.0.0/0"]
enable_network_security_group = true

# Monitoring
enable_application_insights = true
enable_log_analytics = true
enable_azure_monitor = true

# Data Factory
data_factory_public_network_enabled = true
data_factory_managed_virtual_network_enabled = false

# Synapse
synapse_public_network_access_enabled = true
synapse_sql_administrator_login = "sqladminuser"
synapse_sql_administrator_password = "DevSqlPassword123!"

# Storage
storage_account_tier = "Standard"
storage_account_replication_type = "LRS"
enable_storage_versioning = true
enable_storage_change_feed = true

# Event Hubs
eventhub_sku = "Standard"
eventhub_partition_count = 2
eventhub_message_retention = 3

# Purview
purview_sku_name = "Standard"

# API Management
apim_publisher_name = "Data Platform Team"
apim_publisher_email = "admin@company.com"
apim_notification_sender_email = "notifications@company.com"

# Additional tags
additional_tags = {
  Environment = "Development"
  Project     = "DataMesh"
  Team        = "Data Platform"
  CostCenter  = "IT-Development"
}
