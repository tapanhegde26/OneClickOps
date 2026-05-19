# SSM Platform CLI

Command-line interface for the SSM Platform self-service infrastructure management.

## Installation

```bash
# Install from source
pip install -e .

# Or install directly
pip install ssm-cli
```

## Configuration

Set environment variables or use command-line options:

```bash
export SSM_API_URL=http://localhost:8022
export SSM_TOKEN=your-jwt-token
```

Or login to get a token:

```bash
ssm login -u admin -p password
```

## Usage

### Authentication

```bash
# Login
ssm login -u admin -p password

# Token is saved to ~/.ssm/token
```

### Create Infrastructure

```bash
# Create a development environment
ssm create -c acme -e dev -p aws -s small

# Create with specific options
ssm create \
  --customer acme \
  --environment staging \
  --provider azure \
  --type stage \
  --size medium \
  --ttl 168 \
  --wait

# Create and wait for completion
ssm create -c acme -e test -w
```

### List Infrastructure

```bash
# List all
ssm list

# Filter by provider
ssm list -p aws

# Filter by customer
ssm list -c acme

# Output as JSON
ssm list --json
```

### Delete Infrastructure

```bash
# Delete with confirmation
ssm delete abc123

# Force delete without confirmation
ssm delete abc123 -f -y

# Delete and wait
ssm delete abc123 -w
```

### Task Status

```bash
# Check task status
ssm task task-id-123

# Wait for task completion
ssm task task-id-123 -w
```

### Cost Estimation

```bash
# Estimate cost for AWS small environment
ssm cost -p aws -s small

# Estimate with database
ssm cost -p azure -s medium --database --db-size medium

# Output as JSON
ssm cost -p gcp -s large --json
```

### List Providers

```bash
# Show available cloud providers
ssm providers

# Output as JSON
ssm providers --json
```

## Examples

### Quick Development Environment

```bash
# Create a dev environment with 72-hour TTL
ssm create -c myproject -e dev --ttl 72 -w
```

### Production-like Staging

```bash
# Create a staging environment on Azure
ssm create \
  -c enterprise \
  -e staging \
  -p azure \
  -t stage \
  -s large \
  --kubernetes-version 1.29 \
  -w
```

### Cost Comparison

```bash
# Compare costs across providers
for provider in aws azure gcp; do
  echo "=== $provider ==="
  ssm cost -p $provider -s medium
done
```

## Output Formats

All commands support `--json` flag for JSON output:

```bash
ssm list --json | jq '.items[].id'
ssm cost -p aws -s small --json | jq '.total'
```

## Exit Codes

- `0`: Success
- `1`: Error (API error, validation error, etc.)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SSM_API_URL` | SSM Platform API URL | `http://localhost:8022` |
| `SSM_TOKEN` | JWT authentication token | - |

## Files

- `~/.ssm/token`: Saved authentication token
- `~/.ssm/config`: Configuration file (future)
