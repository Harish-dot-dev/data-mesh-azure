# Azure Data Mesh Architecture

Data Mesh implementation on Azure with federated governance, domain-driven architecture, and infrastructure-as-code.

##  Architecture Overview

This Data Mesh implementation follows the four core principles:
- **Domain Ownership**: Each domain (Sales, Marketing, Operations) owns its data products
- **Data as a Product**: Each domain exposes datasets as well-defined products with contracts
- **Self-Serve Platform**: Centralized platform for data discovery, access, and governance
- **Federated Governance**: Decentralized governance with centralized standards

##  Key Features

- **Multi-Domain Architecture**: Sales, Marketing, and Operations domains
- **Azure-Native Services**: ADLS Gen2, Synapse, Event Hubs, Purview, DataHub
- **Infrastructure-as-Code**: Terraform for complete Azure resource provisioning
- **Federated Governance**: DataHub + Azure Purview integration
- **SLO Monitoring**: Freshness, Quality, and Latency tracking
- **CI/CD Pipelines**: GitHub Actions for automated deployment
- **Comprehensive Testing**: Unit tests and validation scripts

##  Project Structure

```
data-mesh-azure/
├── docs/                          # Architecture and governance documentation
│   ├── architecture.md            # Detailed architecture design
│   ├── governance.md              # Federated governance model
│   ├── deployment.md              # Deployment instructions
│   └── monitoring.md              # SLO and monitoring setup
├── terraform/                     # Infrastructure-as-Code
│   ├── environments/              # Environment-specific configurations
│   │   ├── dev/
│   │   ├── test/
│   │   └── prod/
│   ├── modules/                   # Reusable Terraform modules
│   └── main.tf                    # Main Terraform configuration
├── domains/                       # Domain-specific implementations
│   ├── sales/                     # Sales domain
│   │   ├── pipelines/             # Data pipelines
│   │   ├── contracts/             # Data contracts and schemas
│   │   ├── tests/                 # Domain-specific tests
│   │   └── README.md
│   ├── marketing/                 # Marketing domain
│   │   ├── pipelines/
│   │   ├── contracts/
│   │   ├── tests/
│   │   └── README.md
│   └── operations/                # Operations domain
│       ├── pipelines/
│       ├── contracts/
│       ├── tests/
│       └── README.md
├── catalog/                       # Central data catalog setup
│   ├── datahub/                   # DataHub configuration
│   ├── purview/                   # Azure Purview integration
│   └── schemas/                   # Global schema definitions
├── monitoring/                    # Monitoring and SLO configuration
│   ├── dashboards/                # Azure Monitor dashboards
│   ├── alerts/                    # Alert rules
│   └── scripts/                   # Monitoring scripts
├── cicd/                          # CI/CD pipeline configurations
│   ├── .github/                   # GitHub Actions workflows
│   └── azure-devops/              # Azure DevOps pipelines
├── tests/                         # End-to-end tests
├── examples/                      # Example datasets and scripts
└── scripts/                       # Utility scripts
```

##  Quick Start

### Prerequisites

- Azure CLI 2.0+
- Terraform 1.0+
- Python 3.8+
- Docker (for DataHub)
- Node.js 16+ (for frontend components)

### 1. Environment Setup

```bash
# Clone the repository
git clone <repository-url>
cd data-mesh-azure

# Install dependencies
pip install -r requirements.txt
npm install

# Login to Azure
az login
az account set --subscription <subscription-id>
```

### 2. Deploy Infrastructure

```bash
# Deploy to development environment
cd terraform/environments/dev
terraform init
terraform plan
terraform apply
```

### 3. Deploy Data Catalog

```bash
# Deploy DataHub
cd catalog/datahub
docker-compose up -d

# Configure Azure Purview
cd catalog/purview
./setup-purview.sh
```

### 4. Deploy Domain Pipelines

```bash
# Deploy all domains
./scripts/deploy-domains.sh

# Or deploy individually
cd domains/sales
./deploy.sh
```

## 📊 Monitoring and SLOs

### Service Level Objectives

- **Freshness**: Data refreshed within 4 hours of source update
- **Quality**: <1% null ratio, <0.1% duplicate ratio
- **Latency**: <30 minutes from ingestion to availability
- **Availability**: 99.9% uptime for data products

### Monitoring Dashboards

Access monitoring dashboards at:
- Azure Monitor: [Portal Link]
- DataHub: http://localhost:9002
- Custom Grafana: [Dashboard Link]

##  Governance

### Data Ownership

- **Sales Domain**: Sales team owns customer, order, and revenue data
- **Marketing Domain**: Marketing team owns campaign, lead, and engagement data
- **Operations Domain**: Operations team owns inventory, logistics, and performance data

### Access Control

- Role-based access control (RBAC) via Azure AD
- Domain-level data product access controls
- Automated access provisioning and deprovisioning

##  Documentation

- [Architecture Design](docs/architecture.md)
- [Governance Model](docs/governance.md)
- [Deployment Guide](docs/deployment.md)
- [Monitoring Setup](docs/monitoring.md)
- [Domain Documentation](domains/*/README.md)

##  Testing

```bash
# Run all tests
./scripts/run-tests.sh

# Run domain-specific tests
cd domains/sales
python -m pytest tests/
```

##  Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

##  License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

##  Support

For support and questions:
- Create an issue in the repository
- Contact the data platform team
- Check the troubleshooting guide in [docs/troubleshooting.md](docs/troubleshooting.md)
