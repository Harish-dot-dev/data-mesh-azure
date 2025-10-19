# Variables for Data Mesh Azure Infrastructure

variable "environment" {
  description = "Environment name (dev, test, prod)"
  type        = string
  default     = "dev"
  
  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "Environment must be one of: dev, test, prod."
  }
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "East US"
}

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "datamesh"
}

variable "cost_center" {
  description = "Cost center for billing"
  type        = string
  default     = "IT"
}

variable "owner" {
  description = "Owner of the resources"
  type        = string
  default     = "data-platform-team"
}

variable "synapse_admin_username" {
  description = "Administrator username for Synapse"
  type        = string
  default     = "synapseadmin"
}

variable "synapse_admin_password" {
  description = "Administrator password for Synapse"
  type        = string
  sensitive   = true
}

variable "synapse_sku_name" {
  description = "SKU name for Synapse SQL Pool"
  type        = string
  default     = "DW100c"
}

variable "spark_node_count" {
  description = "Number of nodes in Spark pool"
  type        = number
  default     = 3
}

variable "eventhub_capacity" {
  description = "Capacity for Event Hubs namespace"
  type        = number
  default     = 1
}

variable "log_retention_days" {
  description = "Log retention in days"
  type        = number
  default     = 30
}

variable "publisher_name" {
  description = "Publisher name for API Management"
  type        = string
  default     = "Data Platform Team"
}

variable "publisher_email" {
  description = "Publisher email for API Management"
  type        = string
  default     = "admin@company.com"
}

variable "apim_sku" {
  description = "SKU for API Management"
  type        = string
  default     = "Developer_1"
}

variable "alert_email" {
  description = "Email for alerts"
  type        = string
  default     = "alerts@company.com"
}

# Environment-specific variables
variable "enable_private_endpoints" {
  description = "Enable private endpoints for resources"
  type        = bool
  default     = false
}

variable "enable_diagnostic_settings" {
  description = "Enable diagnostic settings for monitoring"
  type        = bool
  default     = true
}

variable "backup_retention_days" {
  description = "Backup retention in days"
  type        = number
  default     = 30
}

variable "enable_soft_delete" {
  description = "Enable soft delete for Key Vault"
  type        = bool
  default     = true
}

variable "purge_protection_enabled" {
  description = "Enable purge protection for Key Vault"
  type        = bool
  default     = false
}

# Network variables
variable "vnet_address_space" {
  description = "Address space for VNet"
  type        = list(string)
  default     = ["10.0.0.0/16"]
}

variable "subnet_address_prefixes" {
  description = "Address prefixes for subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
}

# Security variables
variable "allowed_ip_ranges" {
  description = "Allowed IP ranges for access"
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "enable_network_security_group" {
  description = "Enable Network Security Group"
  type        = bool
  default     = true
}

# Monitoring variables
variable "enable_application_insights" {
  description = "Enable Application Insights"
  type        = bool
  default     = true
}

variable "enable_log_analytics" {
  description = "Enable Log Analytics"
  type        = bool
  default     = true
}

variable "enable_azure_monitor" {
  description = "Enable Azure Monitor"
  type        = bool
  default     = true
}

# Data Factory variables
variable "data_factory_public_network_enabled" {
  description = "Enable public network access for Data Factory"
  type        = bool
  default     = true
}

variable "data_factory_managed_virtual_network_enabled" {
  description = "Enable managed virtual network for Data Factory"
  type        = bool
  default     = false
}

# Synapse variables
variable "synapse_public_network_access_enabled" {
  description = "Enable public network access for Synapse"
  type        = bool
  default     = true
}

variable "synapse_sql_administrator_login" {
  description = "SQL administrator login for Synapse"
  type        = string
  default     = "sqladminuser"
}

variable "synapse_sql_administrator_password" {
  description = "SQL administrator password for Synapse"
  type        = string
  sensitive   = true
}

# Storage variables
variable "storage_account_tier" {
  description = "Storage account tier"
  type        = string
  default     = "Standard"
}

variable "storage_account_replication_type" {
  description = "Storage account replication type"
  type        = string
  default     = "LRS"
}

variable "enable_storage_versioning" {
  description = "Enable storage versioning"
  type        = bool
  default     = true
}

variable "enable_storage_change_feed" {
  description = "Enable storage change feed"
  type        = bool
  default     = true
}

# Event Hubs variables
variable "eventhub_sku" {
  description = "SKU for Event Hubs"
  type        = string
  default     = "Standard"
}

variable "eventhub_partition_count" {
  description = "Partition count for Event Hubs"
  type        = number
  default     = 4
}

variable "eventhub_message_retention" {
  description = "Message retention for Event Hubs"
  type        = number
  default     = 7
}

# Purview variables
variable "purview_sku_name" {
  description = "SKU name for Purview"
  type        = string
  default     = "Standard"
}

variable "purview_managed_resource_group_name" {
  description = "Managed resource group name for Purview"
  type        = string
  default     = ""
}

# API Management variables
variable "apim_publisher_name" {
  description = "Publisher name for API Management"
  type        = string
  default     = "Data Platform Team"
}

variable "apim_publisher_email" {
  description = "Publisher email for API Management"
  type        = string
  default     = "admin@company.com"
}

variable "apim_notification_sender_email" {
  description = "Notification sender email for API Management"
  type        = string
  default     = "notifications@company.com"
}

# Tags
variable "additional_tags" {
  description = "Additional tags to apply to resources"
  type        = map(string)
  default     = {}
}
