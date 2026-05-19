"""
SSM Platform - Pydantic Request Models
Phase 2: Async & Scalability

Author: Platform Engineering Team
Date: 2024
"""

from typing import List, Optional
from enum import Enum
from pydantic import BaseModel, Field, field_validator, model_validator
import re


class CloudProvider(str, Enum):
    """Supported cloud providers"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"


class PlatformVersion(str, Enum):
    """Platform versions"""
    V3X = "3x"
    V4X = "4x"


class EnvironmentSize(str, Enum):
    """Environment sizes"""
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class EnvironmentType(str, Enum):
    """Environment types"""
    DEV = "dev"
    QA = "qa"
    STAGE = "stage"
    UAT = "uat"
    VPT = "vpt"


class SiteDetail(BaseModel):
    """Site configuration for multi-site deployments"""
    site_id: str = Field(..., min_length=1, max_length=50, description="Site identifier")
    scc_label: str = Field(..., min_length=1, max_length=100, description="SCC label")
    
    @field_validator("site_id")
    @classmethod
    def validate_site_id(cls, v: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_-]+$", v):
            raise ValueError("Site ID must be alphanumeric with underscores/hyphens")
        return v.lower()


class CreateInfrastructureRequest(BaseModel):
    """Request model for infrastructure creation"""
    
    cloud_provider: CloudProvider = Field(
        default=CloudProvider.AWS,
        description="Target cloud provider"
    )
    platform_version: PlatformVersion = Field(
        default=PlatformVersion.V4X,
        description="Platform version (3x or 4x)"
    )
    customer_name: str = Field(
        ...,
        min_length=2,
        max_length=32,
        description="Customer identifier"
    )
    environment_name: str = Field(
        ...,
        min_length=2,
        max_length=32,
        description="Environment name"
    )
    environment_type: EnvironmentType = Field(
        default=EnvironmentType.DEV,
        description="Environment type for RBAC"
    )
    environment_size: EnvironmentSize = Field(
        default=EnvironmentSize.SMALL,
        description="Environment size"
    )
    multisite_enabled: bool = Field(
        default=False,
        description="Enable multi-site deployment"
    )
    number_of_sites: int = Field(
        default=1,
        ge=1,
        le=10,
        description="Number of sites"
    )
    manifest_branch: str = Field(
        default="main",
        min_length=1,
        max_length=100,
        description="Git branch for manifests"
    )
    config_repo: str = Field(
        default="https://github.com/org/config.git",
        description="Configuration repository URL"
    )
    config_branch: str = Field(
        default="main",
        min_length=1,
        max_length=100,
        description="Configuration branch"
    )
    sites_details: Optional[List[SiteDetail]] = Field(
        default=None,
        description="Site details for multi-site"
    )
    dns_enabled: bool = Field(
        default=False,
        description="Enable DNS configuration"
    )
    ttl_hours: Optional[int] = Field(
        default=None,
        ge=1,
        le=720,
        description="Auto-cleanup after hours"
    )
    
    @field_validator("customer_name", "environment_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.lower().strip()
        if not re.match(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]{1,2}$", v):
            raise ValueError("Must be lowercase alphanumeric with optional hyphens")
        return v
    
    @model_validator(mode="after")
    def validate_multisite(self):
        if self.multisite_enabled:
            if self.sites_details and len(self.sites_details) != self.number_of_sites:
                raise ValueError(f"sites_details must have {self.number_of_sites} entries")
        return self
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "cloud_provider": "aws",
                "platform_version": "4x",
                "customer_name": "acme",
                "environment_name": "dev-01",
                "environment_type": "dev",
                "environment_size": "small",
                "multisite_enabled": False
            }
        }
    }


class DeleteInfrastructureRequest(BaseModel):
    """Request model for infrastructure deletion"""
    
    platform_version: PlatformVersion = Field(
        default=PlatformVersion.V4X,
        description="Platform version"
    )
    force: bool = Field(
        default=False,
        description="Force deletion"
    )


class LoginRequest(BaseModel):
    """Login request"""
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class RefreshTokenRequest(BaseModel):
    """Token refresh request"""
    refresh_token: str = Field(..., min_length=1)
