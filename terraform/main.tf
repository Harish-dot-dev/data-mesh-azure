# Data Mesh Azure Infrastructure
# Main Terraform configuration for Data Mesh architecture

terraform {
  required_version = ">= 1.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

# Configure the Microsoft Azure Provider
provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
    key_vault {
      purge_soft_delete_on_destroy    = true
      recover_soft_deleted_key_vaults = true
    }
  }
}

# Data sources
data "azurerm_client_config" "current" {}

# Local variables
locals {
  common_tags = {
    Environment   = var.environment
    Project       = "DataMesh"
    ManagedBy     = "Terraform"
    CostCenter    = var.cost_center
    Owner         = var.owner
  }
  
  naming_prefix = "${var.project_name}-${var.environment}"
  
  # Domain-specific naming
  domains = ["sales", "marketing", "operations"]
}

# Resource Group
resource "azurerm_resource_group" "main" {
  name     = "${local.naming_prefix}-rg"
  location = var.location
  
  tags = local.common_tags
}

# Key Vault for secrets management
resource "azurerm_key_vault" "main" {
  name                = "${local.naming_prefix}-kv"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"
  
  purge_protection_enabled = var.environment == "prod" ? true : false
  
  access_policy {
    tenant_id = data.azurerm_client_config.current.tenant_id
    object_id = data.azurerm_client_config.current.object_id
    
    key_permissions = [
      "Get", "List", "Create", "Delete", "Update", "Import", "Backup", "Restore", "Recover"
    ]
    
    secret_permissions = [
      "Get", "List", "Set", "Delete", "Backup", "Restore", "Recover"
    ]
    
    certificate_permissions = [
      "Get", "List", "Create", "Delete", "Update", "Import", "Backup", "Restore", "Recover"
    ]
  }
  
  tags = local.common_tags
}

# Storage Account for Data Lake
resource "azurerm_storage_account" "datalake" {
  name                     = "${local.naming_prefix}datalake"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Standard"
  account_replication_type = var.environment == "prod" ? "GRS" : "LRS"
  account_kind             = "StorageV2"
  
  is_hns_enabled = true
  
  blob_properties {
    versioning_enabled = true
    change_feed_enabled = true
    change_feed_retention_in_days = 30
  }
  
  tags = local.common_tags
}

# Data Lake containers for each domain
resource "azurerm_storage_container" "domains" {
  for_each = toset(local.domains)
  
  name                  = each.value
  storage_account_name  = azurerm_storage_account.datalake.name
  container_access_type = "private"
}

# Additional containers for shared data
resource "azurerm_storage_container" "shared" {
  for_each = toset(["raw", "processed", "curated", "reference", "master"])
  
  name                  = each.value
  storage_account_name  = azurerm_storage_account.datalake.name
  container_access_type = "private"
}

# Azure Synapse Workspace
resource "azurerm_synapse_workspace" "main" {
  name                                 = "${local.naming_prefix}-synapse"
  resource_group_name                  = azurerm_resource_group.main.name
  location                             = azurerm_resource_group.main.location
  storage_data_lake_gen2_filesystem_id = azurerm_storage_data_lake_gen2_filesystem.datalake.id
  sql_administrator_login              = var.synapse_admin_username
  sql_administrator_login_password     = var.synapse_admin_password
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = local.common_tags
}

# Data Lake Gen2 filesystem
resource "azurerm_storage_data_lake_gen2_filesystem" "datalake" {
  name               = "datalake"
  storage_account_id = azurerm_storage_account.datalake.id
}

# Synapse SQL Pool (Dedicated)
resource "azurerm_synapse_sql_pool" "main" {
  for_each = toset(local.domains)
  
  name                 = "${each.value}-pool"
  synapse_workspace_id = azurerm_synapse_workspace.main.id
  sku_name             = var.synapse_sku_name
  create_mode          = "Default"
  
  depends_on = [azurerm_synapse_workspace.main]
}

# Synapse Spark Pool
resource "azurerm_synapse_spark_pool" "main" {
  name                 = "${local.naming_prefix}-spark"
  synapse_workspace_id = azurerm_synapse_workspace.main.id
  node_size_family     = "MemoryOptimized"
  node_size            = "Small"
  node_count           = var.spark_node_count
  
  auto_scale {
    max_node_count = 10
    min_node_count = 3
  }
  
  auto_pause {
    delay_in_minutes = 15
  }
  
  depends_on = [azurerm_synapse_workspace.main]
}

# Event Hubs Namespace
resource "azurerm_eventhub_namespace" "main" {
  name                = "${local.naming_prefix}-eh"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Standard"
  capacity            = var.eventhub_capacity
  
  tags = local.common_tags
}

# Event Hubs for each domain
resource "azurerm_eventhub" "domains" {
  for_each = toset(local.domains)
  
  name                = each.value
  namespace_name      = azurerm_eventhub_namespace.main.name
  resource_group_name = azurerm_resource_group.main.name
  partition_count     = 4
  message_retention   = 7
}

# Data Factory
resource "azurerm_data_factory" "main" {
  name                = "${local.naming_prefix}-adf"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = local.common_tags
}

# Azure Purview Account
resource "azurerm_purview_account" "main" {
  name                = "${local.naming_prefix}-purview"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = local.common_tags
}

# Application Insights
resource "azurerm_application_insights" "main" {
  name                = "${local.naming_prefix}-ai"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  application_type    = "web"
  
  tags = local.common_tags
}

# Log Analytics Workspace
resource "azurerm_log_analytics_workspace" "main" {
  name                = "${local.naming_prefix}-logs"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  
  tags = local.common_tags
}

# API Management
resource "azurerm_api_management" "main" {
  name                = "${local.naming_prefix}-apim"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  publisher_name      = var.publisher_name
  publisher_email     = var.publisher_email
  sku_name            = var.apim_sku
  
  tags = local.common_tags
}

# Azure Monitor Action Group
resource "azurerm_monitor_action_group" "main" {
  name                = "${local.naming_prefix}-alerts"
  resource_group_name = azurerm_resource_group.main.name
  short_name          = "datamesh"
  
  email_receiver {
    name          = "admin"
    email_address = var.alert_email
  }
  
  tags = local.common_tags
}

# Service Principal for Data Factory
resource "azuread_application" "datafactory" {
  display_name = "${local.naming_prefix}-adf-sp"
}

resource "azuread_service_principal" "datafactory" {
  application_id = azuread_application.datafactory.application_id
}

resource "azuread_service_principal_password" "datafactory" {
  service_principal_id = azuread_service_principal.datafactory.object_id
}

# Store secrets in Key Vault
resource "azurerm_key_vault_secret" "datafactory_client_id" {
  name         = "datafactory-client-id"
  value        = azuread_service_principal.datafactory.application_id
  key_vault_id = azurerm_key_vault.main.id
}

resource "azurerm_key_vault_secret" "datafactory_client_secret" {
  name         = "datafactory-client-secret"
  value        = azuread_service_principal_password.datafactory.value
  key_vault_id = azurerm_key_vault.main.id
}

# Storage Account Access for Data Factory
resource "azurerm_role_assignment" "datafactory_storage" {
  scope                = azurerm_storage_account.datalake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azuread_service_principal.datafactory.object_id
}

# Synapse Access for Data Factory
resource "azurerm_role_assignment" "datafactory_synapse" {
  scope                = azurerm_synapse_workspace.main.id
  role_definition_name = "Synapse Contributor"
  principal_id         = azuread_service_principal.datafactory.object_id
}

# Outputs
output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "storage_account_name" {
  value = azurerm_storage_account.datalake.name
}

output "synapse_workspace_name" {
  value = azurerm_synapse_workspace.main.name
}

output "eventhub_namespace_name" {
  value = azurerm_eventhub_namespace.main.name
}

output "data_factory_name" {
  value = azurerm_data_factory.main.name
}

output "purview_account_name" {
  value = azurerm_purview_account.main.name
}

output "key_vault_name" {
  value = azurerm_key_vault.main.name
}

output "application_insights_id" {
  value = azurerm_application_insights.main.id
}
