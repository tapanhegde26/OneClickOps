"""
SSM Platform - Cloud Providers Module
Phase 3: Multi-Cloud Support

Author: Platform Engineering Team
Date: 2024
"""

from app.providers.base import (
    CloudProvider,
    CloudProviderInterface,
    ClusterConfig,
    ClusterOutput,
    ClusterStatus,
    DatabaseConfig,
    DatabaseOutput,
    DatabaseEngine,
    NetworkConfig,
    NodePoolConfig,
    SubnetInfo,
    HealthCheckResult,
    CloudProviderError,
    AuthenticationError,
    ClusterCreationError,
    ClusterDeletionError,
    DatabaseCreationError,
    ResourceNotFoundError,
    QuotaExceededError,
    NetworkError
)
from app.providers.aws_provider import AWSProvider
from app.providers.azure_provider import AzureProvider
from app.providers.gcp_provider import GCPProvider
from app.providers.factory import (
    ProviderFactory,
    ProviderRegistry,
    MultiCloudManager,
    get_provider,
    get_provider_from_config
)

__all__ = [
    # Enums
    "CloudProvider",
    "ClusterStatus",
    "DatabaseEngine",
    
    # Interfaces
    "CloudProviderInterface",
    
    # Config classes
    "ClusterConfig",
    "DatabaseConfig",
    "NetworkConfig",
    "NodePoolConfig",
    
    # Output classes
    "ClusterOutput",
    "DatabaseOutput",
    "SubnetInfo",
    "HealthCheckResult",
    
    # Providers
    "AWSProvider",
    "AzureProvider",
    "GCPProvider",
    
    # Factory
    "ProviderFactory",
    "ProviderRegistry",
    "MultiCloudManager",
    "get_provider",
    "get_provider_from_config",
    
    # Exceptions
    "CloudProviderError",
    "AuthenticationError",
    "ClusterCreationError",
    "ClusterDeletionError",
    "DatabaseCreationError",
    "ResourceNotFoundError",
    "QuotaExceededError",
    "NetworkError"
]
