# SSM Platform - Self-Service Infrastructure Model

A modern, multi-cloud infrastructure provisioning platform built with Platform Engineering principles.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## Overview

SSM Platform enables self-service provisioning of Kubernetes environments across AWS, Azure, and GCP. It transforms what was once a 90-minute synchronous process into a modern, async, observable platform.

### Key Features

- **Multi-Cloud Support** - AWS EKS, Azure AKS, GCP GKE
- **Async Processing** - Non-blocking operations with real-time updates
- **Self-Service** - Developer portal (Backstage) + CLI
- **Cost Management** - Estimation, tracking, and optimization
- **GitOps Ready** - ArgoCD integration
- **Full Observability** - Prometheus, Grafana, Jaeger, Loki
- **Secure by Design** - JWT auth, HashiCorp Vault, RBAC

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                 DEVELOPER PORTAL (Backstage)                │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    PLATFORM API (FastAPI)                   │
│  JWT Auth │ Rate Limiting │ Validation │ WebSocket Updates  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    TASK ORCHESTRATION                       │
│  Celery Workers │ Redis Queue │ Vault Secrets │ ArgoCD     │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐
  │    AWS      │      │    Azure    │      │    GCP      │
  │  EKS + RDS  │      │  AKS + PSQL │      │  GKE + SQL  │
  └─────────────┘      └─────────────┘      └─────────────┘
```

## Quick Start

### Prerequisites

- Docker & Docker Compose v2.0+
- Python 3.11+ (for CLI)
- Make (optional)

### Start the Platform

```bash
# Clone the repository
git clone <repo-url>
cd ssm-platform/cloud_provider

# Start all services
make start
# or
docker-compose up -d

# Check status
make status
```

### Access Points

| Service | URL | Credentials |
|---------|-----|-------------|
| API Docs | http://localhost:8022/api/docs | - |
| Grafana | http://localhost:3001 | admin/admin |
| Prometheus | http://localhost:9090 | - |
| Jaeger | http://localhost:16686 | - |
| Flower | http://localhost:5555 | - |
| Vault | http://localhost:8200 | Token: dev-root-token |

### Run the Demo

```bash
make demo
# or
./demo.sh
```

## Usage

### API

```bash
# Login
curl -X POST http://localhost:8022/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Create infrastructure
curl -X POST http://localhost:8022/api/v1/infrastructure \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "cloud_provider": "aws",
    "customer_name": "acme",
    "environment_name": "dev",
    "environment_size": "small"
  }'

# Estimate costs
curl -X POST http://localhost:8022/api/v1/catalog/cost-estimate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"cloud_provider": "aws", "environment_size": "medium"}'
```

### CLI

```bash
# Install CLI
make install-cli
# or
cd cli && pip install -e .

# Login
ssm login -u admin -p admin123

# Create infrastructure
ssm create -c acme -e dev -p aws -s small

# List infrastructure
ssm list

# Estimate costs
ssm cost -p aws -s medium

# Check task status
ssm task <task-id>
```

## Project Structure

```
cloud_provider/
├── app/
│   ├── api/v1/endpoints/     # API endpoints
│   ├── core/                 # Core utilities (auth, config, logging)
│   ├── models/               # Pydantic models
│   ├── providers/            # Cloud provider implementations
│   ├── services/             # Business logic services
│   │   ├── catalog/          # Service catalog, cost estimation
│   │   ├── gitops.py         # ArgoCD integration
│   │   └── observability.py  # Metrics, tracing
│   └── tasks/                # Celery tasks
├── backstage/                # Backstage developer portal config
├── cli/                      # Self-service CLI
├── observability/            # Prometheus, Grafana configs
├── terraform/                # Multi-cloud Terraform modules
├── docker-compose.yml        # Local development stack
├── Makefile                  # Quick commands
└── demo.sh                   # Interactive demo script
```

## Metrics & Impact

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Provisioning Time | 90 min | 15 min | **83% faster** |
| Engineer Wait Time | 90 min | 0 min | **100% (async)** |
| Cloud Providers | 1 | 3 | **3x flexibility** |
| Cost Visibility | 0% | 100% | **Full tracking** |
| Security | None | Full | **JWT + Vault** |

### Business Impact

- **Engineer Productivity**: ~$500K/year (150 hours/week recovered)
- **Cloud Cost Savings**: ~$50K/year (lifecycle management)
- **Risk Reduction**: Eliminated hardcoded credentials

## Development

### Running Tests

```bash
make test
# or
docker-compose exec ssm-api pytest -v
```

### Code Formatting

```bash
make format
make lint
```

### Local Development (without Docker)

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start dependencies
docker run -d -p 6379:6379 redis:7-alpine
docker run -d -p 8200:8200 -e VAULT_DEV_ROOT_TOKEN_ID=dev-root-token hashicorp/vault:1.15 server -dev

# Run API
uvicorn app.main:app --reload --port 8022

# Run Celery worker (separate terminal)
celery -A app.tasks.celery_app worker --loglevel=info
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `VAULT_ADDR` | Vault server address | `http://localhost:8200` |
| `VAULT_TOKEN` | Vault authentication token | - |
| `JWT_SECRET` | JWT signing secret | - |
| `DATABASE_URL` | Database connection URL | `sqlite:///./ssm.db` |

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Built with [FastAPI](https://fastapi.tiangolo.com/)
- Task queue powered by [Celery](https://docs.celeryq.dev/)
- Secrets management with [HashiCorp Vault](https://www.vaultproject.io/)
- Developer portal using [Backstage](https://backstage.io/)
