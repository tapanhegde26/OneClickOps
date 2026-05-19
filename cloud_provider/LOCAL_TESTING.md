# SSM Platform - Local Testing Guide

This guide will help you run and test the SSM Platform locally.

## Prerequisites

- Docker & Docker Compose (v2.0+)
- Python 3.11+
- Git

## Quick Start

### 1. Clone and Navigate

```bash
cd /Users/thegde/learning/self-service-model/hwigsssm-main/cloud_provider
```

### 2. Start All Services

```bash
# Start the entire stack
docker-compose up -d

# Check all services are running
docker-compose ps
```

This starts:
- **SSM API** (FastAPI) - http://localhost:8022
- **Celery Worker** - Background task processing
- **Celery Beat** - Scheduled tasks
- **Flower** - http://localhost:5555 (Celery monitoring)
- **Redis** - Message broker & cache
- **Vault** - http://localhost:8200 (Secret management)
- **PostgreSQL** - Database
- **Prometheus** - http://localhost:9090 (Metrics)
- **Grafana** - http://localhost:3001 (Dashboards)
- **Jaeger** - http://localhost:16686 (Tracing)
- **Loki** - Log aggregation

### 3. Verify Services

```bash
# Check API health
curl http://localhost:8022/health

# Check API docs
open http://localhost:8022/api/docs
```

## Testing the API

### Authentication

```bash
# Login (default dev credentials)
curl -X POST http://localhost:8022/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Save the token
export TOKEN="<token-from-response>"
```

### Create Infrastructure

```bash
# Create a development environment
curl -X POST http://localhost:8022/api/v1/infrastructure \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "cloud_provider": "aws",
    "customer_name": "acme",
    "environment_name": "dev",
    "environment_type": "dev",
    "environment_size": "small"
  }'
```

### List Infrastructure

```bash
curl http://localhost:8022/api/v1/infrastructure \
  -H "Authorization: Bearer $TOKEN"
```

### Check Task Status

```bash
curl http://localhost:8022/api/v1/tasks/<task-id> \
  -H "Authorization: Bearer $TOKEN"
```

### Cost Estimation

```bash
# Estimate costs
curl -X POST http://localhost:8022/api/v1/catalog/cost-estimate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "cloud_provider": "aws",
    "environment_size": "medium",
    "enable_database": true
  }'

# Compare across providers
curl "http://localhost:8022/api/v1/catalog/cost-compare?environment_size=medium" \
  -H "Authorization: Bearer $TOKEN"
```

### Service Catalog

```bash
# List templates
curl http://localhost:8022/api/v1/catalog/templates \
  -H "Authorization: Bearer $TOKEN"

# Get specific template
curl http://localhost:8022/api/v1/catalog/templates/k8s-standard \
  -H "Authorization: Bearer $TOKEN"
```

## Using the CLI

### Install CLI

```bash
cd cli
pip install -e .
```

### CLI Commands

```bash
# Login
ssm login -u admin -p admin123

# Create infrastructure
ssm create -c acme -e dev -p aws -s small

# List infrastructure
ssm list

# Check task status
ssm task <task-id>

# Estimate costs
ssm cost -p aws -s medium

# Compare providers
ssm cost -p azure -s medium
ssm cost -p gcp -s medium
```

## Monitoring & Observability

### Grafana Dashboards

1. Open http://localhost:3001
2. Login: admin / admin
3. Navigate to "SSM Platform" folder
4. View the "SSM Platform Overview" dashboard

### Prometheus Metrics

1. Open http://localhost:9090
2. Try queries:
   - `http_requests_total`
   - `celery_tasks_total`
   - `infrastructure_events_total`

### Jaeger Tracing

1. Open http://localhost:16686
2. Select "ssm-api" service
3. View distributed traces

### Flower (Celery)

1. Open http://localhost:5555
2. Monitor task queues and workers

## WebSocket Real-time Updates

```javascript
// Connect to WebSocket for real-time task updates
const ws = new WebSocket('ws://localhost:8022/api/v1/ws/<task-id>');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Progress:', data.progress, '%');
  console.log('Step:', data.current_step);
};
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_infrastructure.py -v
```

## Development Mode

### Run API without Docker

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start Redis (required)
docker run -d -p 6379:6379 redis:7-alpine

# Start Vault (required)
docker run -d -p 8200:8200 \
  -e VAULT_DEV_ROOT_TOKEN_ID=dev-root-token \
  hashicorp/vault:1.15 server -dev

# Run API
uvicorn app.main:app --reload --port 8022

# Run Celery worker (separate terminal)
celery -A app.tasks.celery_app worker --loglevel=info
```

## Troubleshooting

### Services not starting

```bash
# Check logs
docker-compose logs ssm-api
docker-compose logs celery-worker

# Restart specific service
docker-compose restart ssm-api
```

### Database issues

```bash
# Reset database
docker-compose down -v
docker-compose up -d
```

### Port conflicts

```bash
# Check what's using a port
lsof -i :8022

# Use different ports
SSM_PORT=8023 docker-compose up -d
```

## Demo Scenarios

### Scenario 1: Quick Dev Environment

```bash
# Create dev environment with 72-hour TTL
ssm create -c demo -e dev --ttl 72 -w
```

### Scenario 2: Multi-Cloud Comparison

```bash
# Compare costs across all providers
for provider in aws azure gcp; do
  echo "=== $provider ==="
  ssm cost -p $provider -s medium --json | jq '.total'
done
```

### Scenario 3: Production-like Setup

```bash
# Create staging environment
ssm create \
  -c enterprise \
  -e staging \
  -p azure \
  -t stage \
  -s large \
  --kubernetes-version 1.29 \
  -w
```

## Cleanup

```bash
# Stop all services
docker-compose down

# Remove volumes (full cleanup)
docker-compose down -v

# Remove images
docker-compose down --rmi all
```
