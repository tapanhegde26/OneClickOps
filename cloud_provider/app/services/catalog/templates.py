"""
SSM Platform - Service Catalog
Phase 4: Platform Engineering

Environment templates and service catalog for self-service provisioning.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import json
import yaml

from app.core.logging import get_logger

logger = get_logger(__name__)


class TemplateCategory(str, Enum):
    """Template categories"""
    INFRASTRUCTURE = "infrastructure"
    APPLICATION = "application"
    DATABASE = "database"
    MONITORING = "monitoring"
    SECURITY = "security"


class TemplateStatus(str, Enum):
    """Template status"""
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    DRAFT = "draft"


@dataclass
class TemplateParameter:
    """Template parameter definition"""
    name: str
    title: str
    type: str  # string, integer, boolean, enum
    description: str = ""
    required: bool = True
    default: Any = None
    enum_values: List[str] = field(default_factory=list)
    pattern: Optional[str] = None
    minimum: Optional[int] = None
    maximum: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "name": self.name,
            "title": self.title,
            "type": self.type,
            "description": self.description,
            "required": self.required
        }
        if self.default is not None:
            result["default"] = self.default
        if self.enum_values:
            result["enum"] = self.enum_values
        if self.pattern:
            result["pattern"] = self.pattern
        if self.minimum is not None:
            result["minimum"] = self.minimum
        if self.maximum is not None:
            result["maximum"] = self.maximum
        return result


@dataclass
class EnvironmentTemplate:
    """Environment template definition"""
    id: str
    name: str
    title: str
    description: str
    category: TemplateCategory
    version: str = "1.0.0"
    status: TemplateStatus = TemplateStatus.ACTIVE
    owner: str = "platform-team"
    tags: List[str] = field(default_factory=list)
    parameters: List[TemplateParameter] = field(default_factory=list)
    
    # Defaults
    default_cloud_provider: str = "aws"
    default_region: str = "us-east-1"
    default_kubernetes_version: str = "1.29"
    
    # Constraints
    allowed_cloud_providers: List[str] = field(default_factory=lambda: ["aws", "azure", "gcp"])
    allowed_environment_types: List[str] = field(default_factory=lambda: ["dev", "qa", "stage", "uat"])
    max_nodes: int = 20
    max_ttl_hours: int = 720
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "version": self.version,
            "status": self.status.value,
            "owner": self.owner,
            "tags": self.tags,
            "parameters": [p.to_dict() for p in self.parameters],
            "defaults": {
                "cloud_provider": self.default_cloud_provider,
                "region": self.default_region,
                "kubernetes_version": self.default_kubernetes_version
            },
            "constraints": {
                "allowed_cloud_providers": self.allowed_cloud_providers,
                "allowed_environment_types": self.allowed_environment_types,
                "max_nodes": self.max_nodes,
                "max_ttl_hours": self.max_ttl_hours
            },
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
    
    def to_backstage_template(self) -> Dict[str, Any]:
        """Convert to Backstage scaffolder template format"""
        parameters_schema = []
        
        # Group parameters by section
        env_params = {
            "title": "Environment Configuration",
            "required": [],
            "properties": {}
        }
        
        sizing_params = {
            "title": "Sizing Configuration", 
            "required": [],
            "properties": {}
        }
        
        lifecycle_params = {
            "title": "Lifecycle Configuration",
            "properties": {}
        }
        
        for param in self.parameters:
            prop = {
                "title": param.title,
                "type": param.type,
                "description": param.description
            }
            if param.default is not None:
                prop["default"] = param.default
            if param.enum_values:
                prop["enum"] = param.enum_values
            if param.pattern:
                prop["pattern"] = param.pattern
            if param.minimum is not None:
                prop["minimum"] = param.minimum
            if param.maximum is not None:
                prop["maximum"] = param.maximum
            
            # Categorize parameters
            if param.name in ["customer_name", "environment_name", "environment_type", "cloud_provider", "region"]:
                env_params["properties"][param.name] = prop
                if param.required:
                    env_params["required"].append(param.name)
            elif param.name in ["environment_size", "platform_version", "node_count", "kubernetes_version"]:
                sizing_params["properties"][param.name] = prop
                if param.required:
                    sizing_params["required"].append(param.name)
            else:
                lifecycle_params["properties"][param.name] = prop
        
        if env_params["properties"]:
            parameters_schema.append(env_params)
        if sizing_params["properties"]:
            parameters_schema.append(sizing_params)
        if lifecycle_params["properties"]:
            parameters_schema.append(lifecycle_params)
        
        return {
            "apiVersion": "scaffolder.backstage.io/v1beta3",
            "kind": "Template",
            "metadata": {
                "name": self.id,
                "title": self.title,
                "description": self.description,
                "tags": self.tags
            },
            "spec": {
                "owner": self.owner,
                "type": self.category.value,
                "parameters": parameters_schema,
                "steps": [
                    {
                        "id": "create-infrastructure",
                        "name": "Create Infrastructure",
                        "action": "http:backstage:request",
                        "input": {
                            "method": "POST",
                            "path": "/api/v1/infrastructure",
                            "headers": {"Content-Type": "application/json"},
                            "body": {
                                "cloud_provider": "${{ parameters.cloud_provider }}",
                                "customer_name": "${{ parameters.customer_name }}",
                                "environment_name": "${{ parameters.environment_name }}",
                                "environment_type": "${{ parameters.environment_type }}",
                                "environment_size": "${{ parameters.environment_size }}"
                            }
                        }
                    }
                ],
                "output": {
                    "links": [
                        {
                            "title": "View Environment",
                            "url": "/catalog/default/component/${{ parameters.customer_name }}-${{ parameters.environment_name }}"
                        }
                    ]
                }
            }
        }


class ServiceCatalog:
    """Service catalog for environment templates"""
    
    def __init__(self):
        self._templates: Dict[str, EnvironmentTemplate] = {}
        self._load_default_templates()
    
    def _load_default_templates(self):
        """Load default environment templates"""
        
        # Standard Kubernetes Environment
        k8s_template = EnvironmentTemplate(
            id="k8s-standard",
            name="kubernetes-standard",
            title="Standard Kubernetes Environment",
            description="Production-ready Kubernetes cluster with managed database",
            category=TemplateCategory.INFRASTRUCTURE,
            tags=["kubernetes", "eks", "aks", "gke", "production"],
            parameters=[
                TemplateParameter(
                    name="customer_name",
                    title="Customer Name",
                    type="string",
                    description="Customer identifier (lowercase alphanumeric)",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="environment_name",
                    title="Environment Name",
                    type="string",
                    description="Environment identifier",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="environment_type",
                    title="Environment Type",
                    type="string",
                    enum_values=["dev", "qa", "stage", "uat", "prod"],
                    default="dev"
                ),
                TemplateParameter(
                    name="cloud_provider",
                    title="Cloud Provider",
                    type="string",
                    enum_values=["aws", "azure", "gcp"],
                    default="aws"
                ),
                TemplateParameter(
                    name="region",
                    title="Region",
                    type="string",
                    default="us-east-1"
                ),
                TemplateParameter(
                    name="environment_size",
                    title="Environment Size",
                    type="string",
                    description="small: 3 nodes, medium: 5 nodes, large: 8 nodes",
                    enum_values=["small", "medium", "large"],
                    default="small"
                ),
                TemplateParameter(
                    name="platform_version",
                    title="Platform Version",
                    type="string",
                    enum_values=["3x", "4x"],
                    default="4x"
                ),
                TemplateParameter(
                    name="kubernetes_version",
                    title="Kubernetes Version",
                    type="string",
                    enum_values=["1.28", "1.29", "1.30"],
                    default="1.29"
                ),
                TemplateParameter(
                    name="enable_database",
                    title="Enable Database",
                    type="boolean",
                    default=True,
                    required=False
                ),
                TemplateParameter(
                    name="ttl_hours",
                    title="Time-to-Live (hours)",
                    type="integer",
                    description="Auto-cleanup after hours (optional)",
                    required=False,
                    minimum=1,
                    maximum=720
                ),
                TemplateParameter(
                    name="owner_email",
                    title="Owner Email",
                    type="string",
                    required=False
                )
            ]
        )
        self._templates[k8s_template.id] = k8s_template
        
        # Development Environment (lightweight)
        dev_template = EnvironmentTemplate(
            id="k8s-dev",
            name="kubernetes-dev",
            title="Development Environment",
            description="Lightweight Kubernetes cluster for development",
            category=TemplateCategory.INFRASTRUCTURE,
            tags=["kubernetes", "development", "lightweight"],
            default_cloud_provider="aws",
            allowed_environment_types=["dev"],
            max_nodes=5,
            max_ttl_hours=168,  # 1 week
            parameters=[
                TemplateParameter(
                    name="customer_name",
                    title="Customer Name",
                    type="string",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="environment_name",
                    title="Environment Name",
                    type="string",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="cloud_provider",
                    title="Cloud Provider",
                    type="string",
                    enum_values=["aws", "azure", "gcp"],
                    default="aws"
                ),
                TemplateParameter(
                    name="ttl_hours",
                    title="Time-to-Live (hours)",
                    type="integer",
                    default=72,
                    minimum=1,
                    maximum=168
                )
            ]
        )
        dev_template.parameters.append(
            TemplateParameter(
                name="environment_type",
                title="Environment Type",
                type="string",
                default="dev",
                enum_values=["dev"]
            )
        )
        dev_template.parameters.append(
            TemplateParameter(
                name="environment_size",
                title="Environment Size",
                type="string",
                default="small",
                enum_values=["small"]
            )
        )
        self._templates[dev_template.id] = dev_template
        
        # Multi-site Environment
        multisite_template = EnvironmentTemplate(
            id="k8s-multisite",
            name="kubernetes-multisite",
            title="Multi-Site Environment",
            description="Kubernetes cluster with multi-site configuration",
            category=TemplateCategory.INFRASTRUCTURE,
            tags=["kubernetes", "multisite", "enterprise"],
            parameters=[
                TemplateParameter(
                    name="customer_name",
                    title="Customer Name",
                    type="string",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="environment_name",
                    title="Environment Name",
                    type="string",
                    pattern="^[a-z0-9][a-z0-9-]*[a-z0-9]$"
                ),
                TemplateParameter(
                    name="environment_type",
                    title="Environment Type",
                    type="string",
                    enum_values=["dev", "qa", "stage", "uat"],
                    default="dev"
                ),
                TemplateParameter(
                    name="cloud_provider",
                    title="Cloud Provider",
                    type="string",
                    enum_values=["aws", "azure", "gcp"],
                    default="aws"
                ),
                TemplateParameter(
                    name="environment_size",
                    title="Environment Size",
                    type="string",
                    enum_values=["medium", "large"],
                    default="medium"
                ),
                TemplateParameter(
                    name="number_of_sites",
                    title="Number of Sites",
                    type="integer",
                    minimum=2,
                    maximum=10,
                    default=2
                )
            ]
        )
        self._templates[multisite_template.id] = multisite_template
    
    def get_template(self, template_id: str) -> Optional[EnvironmentTemplate]:
        """Get template by ID"""
        return self._templates.get(template_id)
    
    def list_templates(
        self,
        category: Optional[TemplateCategory] = None,
        status: Optional[TemplateStatus] = None,
        tags: Optional[List[str]] = None
    ) -> List[EnvironmentTemplate]:
        """List templates with optional filtering"""
        templates = list(self._templates.values())
        
        if category:
            templates = [t for t in templates if t.category == category]
        if status:
            templates = [t for t in templates if t.status == status]
        if tags:
            templates = [t for t in templates if any(tag in t.tags for tag in tags)]
        
        return templates
    
    def register_template(self, template: EnvironmentTemplate) -> None:
        """Register a new template"""
        self._templates[template.id] = template
        logger.info(f"Registered template: {template.id}")
    
    def validate_parameters(
        self,
        template_id: str,
        parameters: Dict[str, Any]
    ) -> Dict[str, List[str]]:
        """Validate parameters against template"""
        template = self.get_template(template_id)
        if not template:
            return {"_template": [f"Template not found: {template_id}"]}
        
        errors = {}
        
        for param in template.parameters:
            value = parameters.get(param.name)
            
            # Check required
            if param.required and value is None:
                errors.setdefault(param.name, []).append("This field is required")
                continue
            
            if value is None:
                continue
            
            # Check type
            if param.type == "string" and not isinstance(value, str):
                errors.setdefault(param.name, []).append("Must be a string")
            elif param.type == "integer" and not isinstance(value, int):
                errors.setdefault(param.name, []).append("Must be an integer")
            elif param.type == "boolean" and not isinstance(value, bool):
                errors.setdefault(param.name, []).append("Must be a boolean")
            
            # Check enum
            if param.enum_values and value not in param.enum_values:
                errors.setdefault(param.name, []).append(
                    f"Must be one of: {', '.join(param.enum_values)}"
                )
            
            # Check pattern
            if param.pattern and isinstance(value, str):
                import re
                if not re.match(param.pattern, value):
                    errors.setdefault(param.name, []).append(
                        f"Must match pattern: {param.pattern}"
                    )
            
            # Check range
            if param.minimum is not None and isinstance(value, (int, float)):
                if value < param.minimum:
                    errors.setdefault(param.name, []).append(
                        f"Must be at least {param.minimum}"
                    )
            if param.maximum is not None and isinstance(value, (int, float)):
                if value > param.maximum:
                    errors.setdefault(param.name, []).append(
                        f"Must be at most {param.maximum}"
                    )
        
        return errors
    
    def export_backstage_templates(self) -> str:
        """Export all templates in Backstage format"""
        templates = []
        for template in self._templates.values():
            if template.status == TemplateStatus.ACTIVE:
                templates.append(template.to_backstage_template())
        
        return yaml.dump_all(templates, default_flow_style=False)


# Global catalog instance
_catalog: Optional[ServiceCatalog] = None


def get_service_catalog() -> ServiceCatalog:
    """Get the global service catalog instance"""
    global _catalog
    if _catalog is None:
        _catalog = ServiceCatalog()
    return _catalog
