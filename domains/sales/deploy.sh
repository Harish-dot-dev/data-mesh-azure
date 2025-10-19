#!/bin/bash

# Deploy Sales domain pipeline
# Usage: ./deploy.sh [environment]

set -e

ENVIRONMENT=${1:-dev}

echo "Deploying Sales domain to $ENVIRONMENT environment..."

# Install dependencies
pip install -r requirements.txt

# Run tests
python -m pytest tests/ -v

# Deploy to Azure
az login --service-principal \
  --username $AZURE_CLIENT_ID \
  --password $AZURE_CLIENT_SECRET \
  --tenant $AZURE_TENANT_ID

az account set --subscription $AZURE_SUBSCRIPTION_ID

# Deploy data factory pipelines
az datafactory pipeline create \
  --resource-group "datamesh-$ENVIRONMENT-rg" \
  --factory-name "datamesh-$ENVIRONMENT-adf" \
  --name "sales-customer-pipeline" \
  --pipeline-file "pipelines/sales-customer-pipeline.json"

az datafactory pipeline create \
  --resource-group "datamesh-$ENVIRONMENT-rg" \
  --factory-name "datamesh-$ENVIRONMENT-adf" \
  --name "sales-transaction-pipeline" \
  --pipeline-file "pipelines/sales-transaction-pipeline.json"

echo "Sales domain deployed successfully!"
