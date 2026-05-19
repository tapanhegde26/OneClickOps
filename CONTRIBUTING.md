# Contributing to OneClickOps

First off, thank you for considering contributing to OneClickOps! It's people like you that make OneClickOps such a great tool.

## Code of Conduct

This project and everyone participating in it is governed by our Code of Conduct. By participating, you are expected to uphold this code.

## How Can I Contribute?

### Reporting Bugs

Before creating bug reports, please check the existing issues as you might find out that you don't need to create one. When you are creating a bug report, please include as many details as possible:

**Bug Report Template:**

```markdown
**Describe the bug**
A clear and concise description of what the bug is.

**To Reproduce**
Steps to reproduce the behavior:
1. Go to '...'
2. Click on '....'
3. See error

**Expected behavior**
A clear and concise description of what you expected to happen.

**Screenshots**
If applicable, add screenshots to help explain your problem.

**Environment:**
 - OS: [e.g., macOS, Ubuntu]
 - Docker version: [e.g., 24.0.0]
 - Browser: [e.g., Chrome, Safari]

**Additional context**
Add any other context about the problem here.
```

### Suggesting Enhancements

Enhancement suggestions are tracked as GitHub issues. When creating an enhancement suggestion, please include:

- **Use a clear and descriptive title**
- **Provide a detailed description** of the suggested enhancement
- **Explain why this enhancement would be useful**
- **List any alternatives you've considered**

### Pull Requests

1. **Fork the repo** and create your branch from `main`
2. **Install dependencies**: `pip install -r requirements.txt`
3. **Make your changes** and add tests if applicable
4. **Run tests**: `pytest`
5. **Format code**: `black app/ && isort app/`
6. **Commit your changes** using a descriptive commit message
7. **Push to your fork** and submit a pull request

## Development Setup

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- Node.js 18+ (for frontend)

### Local Development

```bash
# Clone your fork
git clone https://github.com/your-username/oneclickops.git
cd oneclickops/cloud_provider

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start dependencies
docker run -d -p 6379:6379 redis:7-alpine

# Run the API
uvicorn app.main:app --reload --port 8022

# Run tests
pytest
```

### Frontend Development

```bash
cd frontend
npm install
npm start
```

## Style Guides

### Python Style Guide

- Follow [PEP 8](https://pep8.org/)
- Use [Black](https://black.readthedocs.io/) for formatting
- Use [isort](https://pycqa.github.io/isort/) for import sorting
- Use type hints where possible
- Write docstrings for public functions

```python
def create_infrastructure(
    config: InfrastructureConfig,
    user_id: str
) -> InfrastructureResponse:
    """
    Create new infrastructure.
    
    Args:
        config: Infrastructure configuration
        user_id: ID of the requesting user
        
    Returns:
        InfrastructureResponse with task ID
        
    Raises:
        ValidationError: If config is invalid
    """
    pass
```

### Git Commit Messages

- Use the present tense ("Add feature" not "Added feature")
- Use the imperative mood ("Move cursor to..." not "Moves cursor to...")
- Limit the first line to 72 characters or less
- Reference issues and pull requests liberally after the first line

**Examples:**
```
Add AWS EKS support for multi-region deployments

- Implement region selection in provider
- Add Terraform module for multi-region
- Update API to accept region parameter

Fixes #123
```

### Documentation Style

- Use Markdown for documentation
- Include code examples where helpful
- Keep language clear and concise
- Update README.md if adding new features

## Project Structure

```
cloud_provider/
├── app/                    # Main application
│   ├── api/               # API endpoints
│   ├── core/              # Core utilities
│   ├── models/            # Data models
│   ├── providers/         # Cloud providers
│   ├── services/          # Business logic
│   └── tasks/             # Celery tasks
├── frontend/              # React UI
├── terraform/             # IaC modules
├── tests/                 # Test files
└── docs/                  # Documentation
```

## Testing

### Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=app --cov-report=html

# Specific file
pytest tests/test_infrastructure.py -v

# Specific test
pytest tests/test_infrastructure.py::test_create_infrastructure -v
```

### Writing Tests

```python
import pytest
from app.services.auth import authenticate_user

def test_authenticate_user_success():
    """Test successful authentication."""
    user = authenticate_user("admin", "admin123")
    assert user is not None
    assert user["email"] == "admin@example.com"

def test_authenticate_user_invalid_password():
    """Test authentication with wrong password."""
    user = authenticate_user("admin", "wrongpassword")
    assert user is None
```

## Adding a New Cloud Provider

1. **Create the provider class:**

```python
# app/providers/newcloud_provider.py
from app.providers.base import CloudProviderInterface, ClusterConfig, ClusterOutput

class NewCloudProvider(CloudProviderInterface):
    """NewCloud provider implementation."""
    
    def __init__(self):
        self.client = None
    
    def authenticate(self, credentials: dict) -> bool:
        # Implement authentication
        pass
    
    def create_cluster(self, config: ClusterConfig) -> ClusterOutput:
        # Implement cluster creation
        pass
    
    # Implement other required methods...
```

2. **Register the provider:**

```python
# app/providers/factory.py
from app.providers.newcloud_provider import NewCloudProvider

class ProviderRegistry:
    _providers = {
        # ... existing providers
        CloudProvider.NEWCLOUD: NewCloudProvider,
    }
```

3. **Add Terraform module:**

```
terraform/modules/newcloud/
├── main.tf
├── variables.tf
└── outputs.tf
```

4. **Add tests:**

```python
# tests/test_newcloud_provider.py
def test_newcloud_create_cluster():
    # Test implementation
    pass
```

5. **Update documentation**

## Questions?

Feel free to open an issue with your question or reach out to the maintainers.

Thank you for contributing! 🎉
