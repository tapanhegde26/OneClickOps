"""
SSM Platform - Cloud Provider Factory
Phase 3: Multi-Cloud Support

Factory pattern for creating cloud provider instances.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, Optional, Type
from functools import lru_cache

from app.providers.base import (
    CloudProvider,
    CloudProviderInterface,
    AuthenticationError
)
from app.providers.aws_provider import AWSProvider
from app.providers.azure_provider import AzureProvider
from app.providers.gcp_provider import GCPProvider
from app.core.logging import get_logger

logger = get_logger(__name__)


class ProviderRegistry:
    """Registry of available cloud providers"""
    
    _providers: Dict[CloudProvider, Type[CloudProviderInterface]] = {
        CloudProvider.AWS: AWSProvider,
        CloudProvider.AZURE: AzureProvider,
        CloudProvider.GCP: GCPProvider
    }
    
    @classmethod
    def register(cls, provider: CloudProvider, provider_class: Type[CloudProviderInterface]):
        """Register a new provider"""
        cls._providers[provider] = provider_class
        logger.info(f"Registered provider: {provider.value}")
    
    @classmethod
    def get_provider_class(cls, provider: CloudProvider) -> Type[CloudProviderInterface]:
        """Get provider class by enum"""
        if provider not in cls._providers:
            raise ValueError(f"Unknown provider: {provider}")
        return cls._providers[provider]
    
    @classmethod
    def list_providers(cls) -> list:
        """List all registered providers"""
        return list(cls._providers.keys())
    
    @classmethod
    def is_registered(cls, provider: CloudProvider) -> bool:
        """Check if provider is registered"""
        return provider in cls._providers


class ProviderFactory:
    """Factory for creating cloud provider instances"""
    
    _instances: Dict[str, CloudProviderInterface] = {}
    
    @classmethod
    def create(
        cls,
        provider: CloudProvider,
        credentials: Dict[str, str],
        cache_key: Optional[str] = None
    ) -> CloudProviderInterface:
        """
        Create a cloud provider instance.
        
        Args:
            provider: Cloud provider enum
            credentials: Provider-specific credentials
            cache_key: Optional key for caching instance
            
        Returns:
            CloudProviderInterface instance
        """
        if cache_key and cache_key in cls._instances:
            logger.debug(f"Returning cached provider: {cache_key}")
            return cls._instances[cache_key]
        
        provider_class = ProviderRegistry.get_provider_class(provider)
        instance = provider_class(credentials)
        
        if cache_key:
            cls._instances[cache_key] = instance
            logger.debug(f"Cached provider: {cache_key}")
        
        return instance
    
    @classmethod
    def create_and_authenticate(
        cls,
        provider: CloudProvider,
        credentials: Dict[str, str],
        cache_key: Optional[str] = None
    ) -> CloudProviderInterface:
        """
        Create and authenticate a cloud provider instance.
        
        Args:
            provider: Cloud provider enum
            credentials: Provider-specific credentials
            cache_key: Optional key for caching instance
            
        Returns:
            Authenticated CloudProviderInterface instance
            
        Raises:
            AuthenticationError: If authentication fails
        """
        instance = cls.create(provider, credentials, cache_key)
        
        if not instance.authenticate():
            raise AuthenticationError(f"Failed to authenticate with {provider.value}")
        
        return instance
    
    @classmethod
    def clear_cache(cls, cache_key: Optional[str] = None):
        """Clear cached provider instances"""
        if cache_key:
            cls._instances.pop(cache_key, None)
        else:
            cls._instances.clear()
    
    @classmethod
    def get_cached(cls, cache_key: str) -> Optional[CloudProviderInterface]:
        """Get cached provider instance"""
        return cls._instances.get(cache_key)


def get_provider(
    provider_name: str,
    credentials: Dict[str, str]
) -> CloudProviderInterface:
    """
    Convenience function to get a provider instance.
    
    Args:
        provider_name: Provider name (aws, azure, gcp)
        credentials: Provider credentials
        
    Returns:
        CloudProviderInterface instance
    """
    provider = CloudProvider(provider_name.lower())
    return ProviderFactory.create_and_authenticate(provider, credentials)


def get_provider_from_config(config: Dict[str, Any]) -> CloudProviderInterface:
    """
    Get provider from configuration dict.
    
    Args:
        config: Configuration with 'cloud_provider' and credentials
        
    Returns:
        CloudProviderInterface instance
    """
    provider_name = config.get("cloud_provider", "aws")
    
    credentials = {}
    
    if provider_name == "aws":
        credentials = {
            "access_key_id": config.get("aws_access_key_id"),
            "secret_access_key": config.get("aws_secret_access_key"),
            "region": config.get("aws_region", "us-east-1")
        }
    elif provider_name == "azure":
        credentials = {
            "subscription_id": config.get("azure_subscription_id"),
            "tenant_id": config.get("azure_tenant_id"),
            "client_id": config.get("azure_client_id"),
            "client_secret": config.get("azure_client_secret"),
            "region": config.get("azure_region", "eastus")
        }
    elif provider_name == "gcp":
        credentials = {
            "project_id": config.get("gcp_project_id"),
            "service_account_key": config.get("gcp_service_account_key"),
            "region": config.get("gcp_region", "us-central1")
        }
    
    return get_provider(provider_name, credentials)


class MultiCloudManager:
    """Manager for multi-cloud operations"""
    
    def __init__(self):
        self._providers: Dict[CloudProvider, CloudProviderInterface] = {}
    
    def add_provider(
        self,
        provider: CloudProvider,
        credentials: Dict[str, str]
    ) -> CloudProviderInterface:
        """Add and authenticate a provider"""
        instance = ProviderFactory.create_and_authenticate(provider, credentials)
        self._providers[provider] = instance
        return instance
    
    def get_provider(self, provider: CloudProvider) -> Optional[CloudProviderInterface]:
        """Get a configured provider"""
        return self._providers.get(provider)
    
    def list_configured_providers(self) -> list:
        """List configured providers"""
        return list(self._providers.keys())
    
    def validate_all(self) -> Dict[CloudProvider, Dict[str, Any]]:
        """Validate all configured providers"""
        results = {}
        for provider, instance in self._providers.items():
            try:
                results[provider] = {
                    "valid": True,
                    "info": instance.validate_credentials()
                }
            except Exception as e:
                results[provider] = {
                    "valid": False,
                    "error": str(e)
                }
        return results
    
    def estimate_costs(
        self,
        cluster_config: "ClusterConfig",
        database_config: Optional["DatabaseConfig"] = None
    ) -> Dict[CloudProvider, Dict[str, Any]]:
        """Estimate costs across all providers"""
        estimates = {}
        for provider, instance in self._providers.items():
            try:
                estimates[provider] = instance.estimate_cost(cluster_config, database_config)
            except Exception as e:
                estimates[provider] = {"error": str(e)}
        return estimates
