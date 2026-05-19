#!/bin/bash
# Vault initialization script for SSM Platform
# This script runs once to set up secrets in development

set -e

echo "Waiting for Vault to be ready..."
until vault status > /dev/null 2>&1; do
    sleep 1
done

echo "Vault is ready. Initializing secrets..."

# Enable KV secrets engine
vault secrets enable -path=ssm kv-v2 2>/dev/null || echo "KV engine already enabled"

# Store AWS credentials (placeholder values for development)
vault kv put ssm/aws \
    access_key_id="AKIAIOSFODNN7EXAMPLE" \
    secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY" \
    region="us-east-1"

# Store database credentials
vault kv put ssm/database \
    admin_username="dbadmin" \
    admin_password="SecureDbPassword123!"

# Store Jenkins credentials
vault kv put ssm/jenkins \
    username="jenkins-admin" \
    api_token="jenkins-api-token-placeholder"

# Store JWT secret
vault kv put ssm/jwt \
    secret="super-secret-jwt-key-change-in-production-$(openssl rand -hex 16)"

# Store Git credentials
vault kv put ssm/git \
    ssh_key="placeholder-ssh-key" \
    token="placeholder-git-token"

echo "Vault secrets initialized successfully!"

# List secrets to verify
echo "Verifying secrets..."
vault kv list ssm/
