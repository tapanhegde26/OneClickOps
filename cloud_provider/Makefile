# SSM Platform - Makefile
# Quick commands for development and testing

.PHONY: help start stop restart logs test demo clean

# Default target
help:
	@echo "SSM Platform - Available Commands"
	@echo "=================================="
	@echo ""
	@echo "  make start      - Start all services"
	@echo "  make stop       - Stop all services"
	@echo "  make restart    - Restart all services"
	@echo "  make logs       - View logs (all services)"
	@echo "  make logs-api   - View API logs"
	@echo "  make logs-worker- View Celery worker logs"
	@echo "  make test       - Run tests"
	@echo "  make demo       - Run interactive demo"
	@echo "  make clean      - Stop and remove all data"
	@echo "  make status     - Check service status"
	@echo "  make shell      - Open shell in API container"
	@echo ""
	@echo "URLs:"
	@echo "  API Docs:    http://localhost:8022/api/docs"
	@echo "  Grafana:     http://localhost:3001 (admin/admin)"
	@echo "  Prometheus:  http://localhost:9090"
	@echo "  Jaeger:      http://localhost:16686"
	@echo "  Flower:      http://localhost:5555"
	@echo "  Vault:       http://localhost:8200"

# Start all services
start:
	@echo "Starting SSM Platform..."
	docker-compose up -d
	@echo ""
	@echo "Waiting for services to be ready..."
	@sleep 5
	@echo ""
	@make status

# Stop all services
stop:
	@echo "Stopping SSM Platform..."
	docker-compose down

# Restart all services
restart: stop start

# View all logs
logs:
	docker-compose logs -f

# View API logs
logs-api:
	docker-compose logs -f ssm-api

# View Celery worker logs
logs-worker:
	docker-compose logs -f celery-worker

# Run tests
test:
	docker-compose exec ssm-api pytest -v

# Run interactive demo
demo:
	@chmod +x demo.sh
	@./demo.sh

# Clean up everything
clean:
	@echo "Stopping and removing all data..."
	docker-compose down -v --rmi local
	@echo "Cleanup complete!"

# Check service status
status:
	@echo "Service Status:"
	@echo "==============="
	@docker-compose ps
	@echo ""
	@echo "Health Checks:"
	@echo "--------------"
	@curl -s http://localhost:8022/health 2>/dev/null && echo " ✓ API is healthy" || echo " ✗ API is not responding"
	@curl -s http://localhost:9090/-/healthy 2>/dev/null && echo " ✓ Prometheus is healthy" || echo " ⚠ Prometheus not running"
	@curl -s http://localhost:3001/api/health 2>/dev/null && echo " ✓ Grafana is healthy" || echo " ⚠ Grafana not running"

# Open shell in API container
shell:
	docker-compose exec ssm-api /bin/bash

# Build images
build:
	docker-compose build

# Pull latest images
pull:
	docker-compose pull

# View resource usage
stats:
	docker stats --no-stream $(shell docker-compose ps -q)

# Quick API test
api-test:
	@echo "Testing API endpoints..."
	@echo ""
	@echo "Health check:"
	@curl -s http://localhost:8022/health | python3 -m json.tool
	@echo ""
	@echo "API docs available at: http://localhost:8022/api/docs"

# Install CLI
install-cli:
	@echo "Installing SSM CLI..."
	cd cli && pip install -e .
	@echo ""
	@echo "CLI installed! Run 'ssm --help' to get started."

# Format code
format:
	docker-compose exec ssm-api black app/
	docker-compose exec ssm-api isort app/

# Lint code
lint:
	docker-compose exec ssm-api mypy app/
