"""
SSM Platform - GitOps Integration
Phase 4: Platform Engineering

ArgoCD integration for GitOps-based deployments.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import yaml
import json

from app.core.logging import get_logger

logger = get_logger(__name__)


class SyncStatus(str, Enum):
    """ArgoCD sync status"""
    SYNCED = "Synced"
    OUT_OF_SYNC = "OutOfSync"
    UNKNOWN = "Unknown"


class HealthStatus(str, Enum):
    """ArgoCD health status"""
    HEALTHY = "Healthy"
    PROGRESSING = "Progressing"
    DEGRADED = "Degraded"
    SUSPENDED = "Suspended"
    MISSING = "Missing"
    UNKNOWN = "Unknown"


@dataclass
class ApplicationSpec:
    """ArgoCD Application specification"""
    name: str
    namespace: str = "argocd"
    project: str = "default"
    
    # Source
    repo_url: str = ""
    target_revision: str = "HEAD"
    path: str = ""
    
    # Destination
    destination_server: str = "https://kubernetes.default.svc"
    destination_namespace: str = "default"
    
    # Sync policy
    auto_sync: bool = True
    self_heal: bool = True
    prune: bool = True
    
    # Labels
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_manifest(self) -> Dict[str, Any]:
        """Generate ArgoCD Application manifest"""
        manifest = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {
                "name": self.name,
                "namespace": self.namespace,
                "labels": self.labels,
                "finalizers": ["resources-finalizer.argocd.argoproj.io"]
            },
            "spec": {
                "project": self.project,
                "source": {
                    "repoURL": self.repo_url,
                    "targetRevision": self.target_revision,
                    "path": self.path
                },
                "destination": {
                    "server": self.destination_server,
                    "namespace": self.destination_namespace
                }
            }
        }
        
        if self.auto_sync:
            manifest["spec"]["syncPolicy"] = {
                "automated": {
                    "selfHeal": self.self_heal,
                    "prune": self.prune
                },
                "syncOptions": [
                    "CreateNamespace=true",
                    "PruneLast=true"
                ]
            }
        
        return manifest
    
    def to_yaml(self) -> str:
        """Generate YAML manifest"""
        return yaml.dump(self.to_manifest(), default_flow_style=False)


@dataclass
class ApplicationSetSpec:
    """ArgoCD ApplicationSet specification for multi-environment"""
    name: str
    namespace: str = "argocd"
    
    # Git generator
    repo_url: str = ""
    revision: str = "HEAD"
    directories: List[str] = field(default_factory=list)
    
    # Template
    project: str = "default"
    destination_server: str = "https://kubernetes.default.svc"
    
    def to_manifest(self) -> Dict[str, Any]:
        """Generate ArgoCD ApplicationSet manifest"""
        return {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "ApplicationSet",
            "metadata": {
                "name": self.name,
                "namespace": self.namespace
            },
            "spec": {
                "generators": [
                    {
                        "git": {
                            "repoURL": self.repo_url,
                            "revision": self.revision,
                            "directories": [{"path": d} for d in self.directories]
                        }
                    }
                ],
                "template": {
                    "metadata": {
                        "name": "{{path.basename}}"
                    },
                    "spec": {
                        "project": self.project,
                        "source": {
                            "repoURL": self.repo_url,
                            "targetRevision": self.revision,
                            "path": "{{path}}"
                        },
                        "destination": {
                            "server": self.destination_server,
                            "namespace": "{{path.basename}}"
                        },
                        "syncPolicy": {
                            "automated": {
                                "selfHeal": True,
                                "prune": True
                            }
                        }
                    }
                }
            }
        }


@dataclass
class GitOpsEnvironment:
    """GitOps environment configuration"""
    infrastructure_id: str
    customer_name: str
    environment_name: str
    cloud_provider: str
    
    # Git repository
    config_repo: str
    config_branch: str = "main"
    manifest_path: str = ""
    
    # ArgoCD
    argocd_server: str = ""
    argocd_project: str = "default"
    
    # Status
    sync_status: SyncStatus = SyncStatus.UNKNOWN
    health_status: HealthStatus = HealthStatus.UNKNOWN
    last_synced_at: Optional[datetime] = None
    
    def __post_init__(self):
        if not self.manifest_path:
            self.manifest_path = f"environments/{self.customer_name}/{self.environment_name}"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "infrastructure_id": self.infrastructure_id,
            "customer_name": self.customer_name,
            "environment_name": self.environment_name,
            "cloud_provider": self.cloud_provider,
            "config_repo": self.config_repo,
            "config_branch": self.config_branch,
            "manifest_path": self.manifest_path,
            "argocd_server": self.argocd_server,
            "argocd_project": self.argocd_project,
            "sync_status": self.sync_status.value,
            "health_status": self.health_status.value,
            "last_synced_at": self.last_synced_at.isoformat() if self.last_synced_at else None
        }


class GitOpsManager:
    """Manages GitOps configurations and ArgoCD integration"""
    
    def __init__(self, argocd_server: str = "", argocd_token: str = ""):
        self.argocd_server = argocd_server
        self.argocd_token = argocd_token
        self._environments: Dict[str, GitOpsEnvironment] = {}
    
    def create_environment(
        self,
        infrastructure_id: str,
        customer_name: str,
        environment_name: str,
        cloud_provider: str,
        config_repo: str,
        config_branch: str = "main"
    ) -> GitOpsEnvironment:
        """Create GitOps environment configuration"""
        env = GitOpsEnvironment(
            infrastructure_id=infrastructure_id,
            customer_name=customer_name,
            environment_name=environment_name,
            cloud_provider=cloud_provider,
            config_repo=config_repo,
            config_branch=config_branch,
            argocd_server=self.argocd_server
        )
        
        self._environments[infrastructure_id] = env
        logger.info(f"Created GitOps environment: {infrastructure_id}")
        
        return env
    
    def get_environment(self, infrastructure_id: str) -> Optional[GitOpsEnvironment]:
        """Get GitOps environment"""
        return self._environments.get(infrastructure_id)
    
    def generate_application(
        self,
        infrastructure_id: str,
        app_name: str,
        app_path: str,
        target_namespace: str = "default"
    ) -> ApplicationSpec:
        """Generate ArgoCD Application for an environment"""
        env = self._environments.get(infrastructure_id)
        if not env:
            raise ValueError(f"Environment not found: {infrastructure_id}")
        
        return ApplicationSpec(
            name=f"{env.customer_name}-{env.environment_name}-{app_name}",
            repo_url=env.config_repo,
            target_revision=env.config_branch,
            path=f"{env.manifest_path}/{app_path}",
            destination_namespace=target_namespace,
            project=env.argocd_project,
            labels={
                "customer": env.customer_name,
                "environment": env.environment_name,
                "infrastructure-id": infrastructure_id,
                "managed-by": "ssm-platform"
            }
        )
    
    def generate_environment_manifests(
        self,
        infrastructure_id: str,
        cluster_endpoint: str,
        cluster_ca: str
    ) -> Dict[str, str]:
        """Generate all manifests for an environment"""
        env = self._environments.get(infrastructure_id)
        if not env:
            raise ValueError(f"Environment not found: {infrastructure_id}")
        
        manifests = {}
        
        # Namespace manifest
        manifests["namespace.yaml"] = yaml.dump({
            "apiVersion": "v1",
            "kind": "Namespace",
            "metadata": {
                "name": f"{env.customer_name}-{env.environment_name}",
                "labels": {
                    "customer": env.customer_name,
                    "environment": env.environment_name,
                    "managed-by": "ssm-platform"
                }
            }
        })
        
        # ArgoCD Application for base infrastructure
        base_app = ApplicationSpec(
            name=f"{env.customer_name}-{env.environment_name}-base",
            repo_url=env.config_repo,
            target_revision=env.config_branch,
            path=f"{env.manifest_path}/base",
            destination_namespace=f"{env.customer_name}-{env.environment_name}",
            labels={
                "customer": env.customer_name,
                "environment": env.environment_name,
                "component": "base"
            }
        )
        manifests["argocd-app-base.yaml"] = base_app.to_yaml()
        
        # ArgoCD Application for monitoring
        monitoring_app = ApplicationSpec(
            name=f"{env.customer_name}-{env.environment_name}-monitoring",
            repo_url=env.config_repo,
            target_revision=env.config_branch,
            path=f"{env.manifest_path}/monitoring",
            destination_namespace="monitoring",
            labels={
                "customer": env.customer_name,
                "environment": env.environment_name,
                "component": "monitoring"
            }
        )
        manifests["argocd-app-monitoring.yaml"] = monitoring_app.to_yaml()
        
        # Kustomization file
        manifests["kustomization.yaml"] = yaml.dump({
            "apiVersion": "kustomize.config.k8s.io/v1beta1",
            "kind": "Kustomization",
            "namespace": f"{env.customer_name}-{env.environment_name}",
            "resources": [
                "namespace.yaml",
                "argocd-app-base.yaml",
                "argocd-app-monitoring.yaml"
            ],
            "commonLabels": {
                "customer": env.customer_name,
                "environment": env.environment_name,
                "cloud-provider": env.cloud_provider
            }
        })
        
        # Environment values
        manifests["values.yaml"] = yaml.dump({
            "global": {
                "customer": env.customer_name,
                "environment": env.environment_name,
                "cloudProvider": env.cloud_provider,
                "cluster": {
                    "endpoint": cluster_endpoint
                }
            },
            "ingress": {
                "enabled": True,
                "className": "nginx"
            },
            "monitoring": {
                "enabled": True,
                "prometheus": {"enabled": True},
                "grafana": {"enabled": True}
            }
        })
        
        return manifests
    
    def generate_catalog_info(
        self,
        infrastructure_id: str
    ) -> str:
        """Generate Backstage catalog-info.yaml"""
        env = self._environments.get(infrastructure_id)
        if not env:
            raise ValueError(f"Environment not found: {infrastructure_id}")
        
        catalog_info = {
            "apiVersion": "backstage.io/v1alpha1",
            "kind": "Component",
            "metadata": {
                "name": f"{env.customer_name}-{env.environment_name}",
                "description": f"Kubernetes environment for {env.customer_name}",
                "annotations": {
                    "backstage.io/techdocs-ref": "dir:.",
                    "argocd/app-name": f"{env.customer_name}-{env.environment_name}-base",
                    "github.com/project-slug": env.config_repo.replace("git@github.com:", "").replace(".git", "")
                },
                "tags": ["kubernetes", env.cloud_provider, env.environment_name],
                "links": [
                    {
                        "url": f"{self.argocd_server}/applications/{env.customer_name}-{env.environment_name}-base",
                        "title": "ArgoCD",
                        "icon": "dashboard"
                    }
                ]
            },
            "spec": {
                "type": "infrastructure",
                "lifecycle": "production" if env.environment_name in ["prod", "production"] else "development",
                "owner": "platform-team",
                "system": f"{env.customer_name}-platform"
            }
        }
        
        return yaml.dump(catalog_info, default_flow_style=False)
    
    async def sync_application(self, app_name: str) -> Dict[str, Any]:
        """Trigger ArgoCD sync (placeholder for actual API call)"""
        logger.info(f"Triggering sync for application: {app_name}")
        
        # In production, this would call ArgoCD API
        # POST /api/v1/applications/{name}/sync
        
        return {
            "success": True,
            "application": app_name,
            "message": "Sync triggered"
        }
    
    async def get_application_status(self, app_name: str) -> Dict[str, Any]:
        """Get ArgoCD application status (placeholder)"""
        # In production, this would call ArgoCD API
        # GET /api/v1/applications/{name}
        
        return {
            "name": app_name,
            "sync_status": SyncStatus.SYNCED.value,
            "health_status": HealthStatus.HEALTHY.value,
            "resources": []
        }


# Global instance
_gitops_manager: Optional[GitOpsManager] = None


def get_gitops_manager() -> GitOpsManager:
    """Get the global GitOps manager instance"""
    global _gitops_manager
    if _gitops_manager is None:
        _gitops_manager = GitOpsManager()
    return _gitops_manager
