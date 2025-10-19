#!/bin/bash

# Deploy all domain pipelines
# Usage: ./deploy-domains.sh [environment]

set -e

ENVIRONMENT=${1:-dev}

echo "Deploying Data Mesh domains to $ENVIRONMENT environment..."

# Deploy Sales domain
echo "Deploying Sales domain..."
cd domains/sales
./deploy.sh $ENVIRONMENT
cd ../..

# Deploy Marketing domain
echo "Deploying Marketing domain..."
cd domains/marketing
./deploy.sh $ENVIRONMENT
cd ../..

# Deploy Operations domain
echo "Deploying Operations domain..."
cd domains/operations
./deploy.sh $ENVIRONMENT
cd ../..

echo "All domains deployed successfully!"
