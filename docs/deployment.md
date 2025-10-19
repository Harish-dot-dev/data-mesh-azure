# Deployment Guide

This guide provides step-by-step instructions for deploying the Data Mesh architecture on Azure.

## Prerequisites

### Required Tools
- Azure CLI 2.0+
- Terraform 1.0+
- Python 3.8+
- Docker (for DataHub)
- Node.js 16+ (for frontend components)

### Azure Requirements
- Active Azure subscription
- Owner or Contributor access to the subscription
- Azure AD tenant with appropriate permissions

## Environment Setup

### 1. Clone Repository
```bash
git clone <repository-url>
cd data-mesh-azure
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
npm install
```

### 3. Azure Authentication
```bash
# Login to Azure
az login

# Set subscription
az account set --subscription <subscription-id>

# Verify access
az account show
```

## Infrastructure Deployment

### 1. Deploy Development Environment
```bash
cd terraform/environments/dev
terraform init
terraform plan -var-file="terraform.tfvars"
terraform apply -var-file="terraform.tfvars"
```

### 2. Deploy Production Environment
```bash
cd terraform/environments/prod
terraform init
terraform plan -var-file="terraform.tfvars"
terraform apply -var-file="terraform.tfvars"
```

### 3. Verify Infrastructure
```bash
# Check resource group
az group show --name datamesh-dev-rg

# Check storage account
az storage account show --name datameshdevdatalake --resource-group datamesh-dev-rg

# Check Synapse workspace
az synapse workspace show --name datamesh-dev-synapse --resource-group datamesh-dev-rg
```

## Domain Pipeline Deployment

### 1. Deploy All Domains
```bash
./scripts/deploy-domains.sh dev
```

### 2. Deploy Individual Domains
```bash
# Sales domain
cd domains/sales
./deploy.sh dev

# Marketing domain
cd domains/marketing
./deploy.sh dev

# Operations domain
cd domains/operations
./deploy.sh dev
```

## Data Catalog Setup

### 1. Deploy DataHub
```bash
cd catalog/datahub
docker-compose up -d
```

### 2. Configure Azure Purview
```bash
cd catalog/purview
./setup-purview.sh
```

### 3. Verify Data Catalog
- Access DataHub: http://localhost:9002
- Access Purview: Azure Portal > Purview accounts

## Monitoring Setup

### 1. Configure Application Insights
```bash
# Get instrumentation key
az monitor app-insights component show \
  --app datamesh-dev-ai \
  --resource-group datamesh-dev-rg \
  --query instrumentationKey
```

### 2. Deploy Monitoring Dashboards
```bash
cd monitoring/dashboards
# Import dashboard JSON files to Grafana or Azure Monitor
```

### 3. Configure Alerts
```bash
cd monitoring/alerts
# Deploy alert rules using Azure CLI or ARM templates
```

## Testing and Validation

### 1. Run Unit Tests
```bash
# Test all domains
./scripts/run-tests.sh

# Test individual domain
cd domains/sales
python -m pytest tests/ -v
```

### 2. Validate Data Quality
```bash
# Run data validation scripts
cd scripts
python validate-data-quality.py
```

### 3. Test APIs
```bash
# Test Sales API
curl -X GET "https://datamesh-dev-apim.azure-api.net/sales/api/v1/customers/CUST-001"

# Test Marketing API
curl -X GET "https://datamesh-dev-apim.azure-api.net/marketing/api/v1/campaigns/CAMP-001"

# Test Operations API
curl -X GET "https://datamesh-dev-apim.azure-api.net/operations/api/v1/inventory/PROD-001"
```

## Troubleshooting

### Common Issues

1. **Terraform State Lock**
   ```bash
   terraform force-unlock <lock-id>
   ```

2. **Azure Authentication Issues**
   ```bash
   az logout
   az login
   ```

3. **Resource Naming Conflicts**
   - Check for existing resources with same names
   - Update naming convention in variables.tf

4. **Permission Issues**
   - Verify Azure AD permissions
   - Check resource group access

### Logs and Debugging

1. **Terraform Logs**
   ```bash
   export TF_LOG=DEBUG
   terraform apply
   ```

2. **Azure CLI Logs**
   ```bash
   az account show --debug
   ```

3. **Application Logs**
   - Check Application Insights in Azure Portal
   - Review Log Analytics workspace

## Security Considerations

### 1. Secrets Management
- Store sensitive values in Azure Key Vault
- Use managed identities where possible
- Rotate secrets regularly

### 2. Network Security
- Enable private endpoints for production
- Configure network security groups
- Use Azure Firewall for outbound traffic

### 3. Access Control
- Implement least privilege access
- Use Azure AD RBAC
- Enable MFA for all users

## Scaling and Optimization

### 1. Performance Tuning
- Monitor Synapse pool utilization
- Optimize data partitioning
- Tune query performance

### 2. Cost Optimization
- Use auto-pause for Synapse pools
- Implement data lifecycle policies
- Monitor and optimize storage costs

### 3. High Availability
- Enable geo-replication for critical data
- Implement disaster recovery procedures
- Configure backup and restore processes

## Maintenance

### 1. Regular Updates
- Update Terraform providers
- Apply security patches
- Update Python dependencies

### 2. Monitoring
- Review SLO compliance
- Monitor cost trends
- Check data quality metrics

### 3. Backup
- Backup Terraform state
- Export data catalog metadata
- Document configuration changes
