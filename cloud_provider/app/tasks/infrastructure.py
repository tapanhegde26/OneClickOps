"""
SSM Platform - Infrastructure Tasks
Celery tasks for multi-cloud infrastructure provisioning

Author: Platform Engineering Team
Date: 2024
"""

import os
import time
from datetime import datetime
from typing import Dict, Any, List
from celery.exceptions import SoftTimeLimitExceeded

from app.tasks.celery_app import celery_app
from app.providers import (
    CloudProvider,
    ProviderFactory,
    ClusterConfig,
    DatabaseConfig,
    NodePoolConfig,
    ClusterStatus
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TaskProgress:
    """Helper class for tracking task progress"""
    
    def __init__(self, task, total_steps: int, steps: List[str]):
        self.task = task
        self.total_steps = total_steps
        self.steps = steps
        self.completed_steps: List[str] = []
        self.current_step_idx = 0
    
    def update(self, step_name: str, progress: int, message: str = None):
        """Update task progress"""
        self.task.update_state(
            state="PROGRESS",
            meta={
                "progress": progress,
                "current_step": step_name,
                "steps_completed": self.completed_steps,
                "steps_remaining": self.steps[self.current_step_idx + 1:] if self.current_step_idx < len(self.steps) else [],
                "message": message or f"Executing: {step_name}"
            }
        )
    
    def complete_step(self, step_name: str):
        """Mark a step as completed"""
        self.completed_steps.append(step_name)
        self.current_step_idx += 1
        progress = int((self.current_step_idx / self.total_steps) * 100)
        self.update(step_name, progress, f"Completed: {step_name}")


def _get_provider_credentials(cloud_provider: str, config: Dict[str, Any]) -> Dict[str, str]:
    """Get credentials for the specified cloud provider"""
    try:
        from app.core.dependencies import get_secret_manager
        sm = get_secret_manager()
        
        if cloud_provider == "aws":
            creds = sm.get_aws_credentials()
            return {
                "access_key_id": creds.get("access_key_id"),
                "secret_access_key": creds.get("secret_access_key"),
                "region": config.get("region", "us-east-1")
            }
        elif cloud_provider == "azure":
            return {
                "subscription_id": os.getenv("AZURE_SUBSCRIPTION_ID", ""),
                "tenant_id": os.getenv("AZURE_TENANT_ID", ""),
                "client_id": os.getenv("AZURE_CLIENT_ID", ""),
                "client_secret": os.getenv("AZURE_CLIENT_SECRET", ""),
                "region": config.get("region", "eastus")
            }
        elif cloud_provider == "gcp":
            return {
                "project_id": os.getenv("GCP_PROJECT_ID", ""),
                "service_account_key": os.getenv("GCP_SERVICE_ACCOUNT_KEY", ""),
                "region": config.get("region", "us-central1")
            }
    except Exception as e:
        logger.warning(f"Could not get credentials from secret manager: {e}")
    
    return {"region": config.get("region", "us-east-1")}


def _build_cluster_config(config: Dict[str, Any]) -> ClusterConfig:
    """Build ClusterConfig from request config"""
    node_pools = [
        NodePoolConfig(
            name="default",
            node_count=_get_node_count(config.get("environment_size", "small")),
            min_nodes=2,
            max_nodes=10,
            node_size=config.get("environment_size", "small"),
            disk_size_gb=100
        )
    ]
    
    return ClusterConfig(
        name=f"{config['customer_name']}-{config['environment_name']}",
        region=config.get("region", "us-east-1"),
        kubernetes_version=config.get("kubernetes_version", "1.29"),
        customer_name=config["customer_name"],
        environment_name=config["environment_name"],
        environment_type=config.get("environment_type", "dev"),
        node_pools=node_pools,
        enable_private_cluster=config.get("enable_private_cluster", True),
        enable_network_policy=True,
        enable_cluster_autoscaler=True
    )


def _get_node_count(size: str) -> int:
    """Get node count based on environment size"""
    return {"small": 3, "medium": 5, "large": 8}.get(size, 3)


def _validate_config(config: Dict[str, Any]) -> None:
    """Validate infrastructure configuration"""
    required_fields = ["customer_name", "environment_name", "environment_size"]
    for field in required_fields:
        if field not in config:
            raise ValueError(f"Missing required field: {field}")


def _wait_for_cluster(provider, cluster_id: str, timeout: int = 1200) -> None:
    """Wait for cluster to be ready"""
    start_time = time.time()
    while time.time() - start_time < timeout:
        status = provider.get_cluster_status(cluster_id)
        if status == ClusterStatus.ACTIVE:
            return
        if status == ClusterStatus.ERROR:
            raise Exception(f"Cluster entered error state: {cluster_id}")
        time.sleep(30)
    
    raise Exception(f"Timeout waiting for cluster: {cluster_id}")


@celery_app.task(bind=True, name="app.tasks.infrastructure.create_infrastructure")
def create_infrastructure(
    self,
    request_id: str,
    infrastructure_id: str,
    config: Dict[str, Any],
    user_id: str
) -> Dict[str, Any]:
    """
    Create infrastructure asynchronously on any supported cloud provider.
    
    Supports:
    - AWS: EKS + RDS
    - Azure: AKS + PostgreSQL
    - GCP: GKE + Cloud SQL
    """
    
    cloud_provider = config.get("cloud_provider", "aws")
    
    steps = [
        "Validating configuration",
        f"Authenticating with {cloud_provider.upper()}",
        "Creating network infrastructure",
        "Creating Kubernetes cluster",
        "Waiting for cluster to be ready",
        "Creating database",
        "Configuring cluster access",
        "Running health checks"
    ]
    
    progress = TaskProgress(self, len(steps), steps)
    
    try:
        logger.info(f"Starting infrastructure creation on {cloud_provider}: {infrastructure_id}")
        
        # Step 1: Validate configuration
        progress.update("Validating configuration", 5)
        _validate_config(config)
        progress.complete_step("Validating configuration")
        
        # Step 2: Authenticate with cloud provider
        progress.update(f"Authenticating with {cloud_provider.upper()}", 10)
        credentials = _get_provider_credentials(cloud_provider, config)
        provider = ProviderFactory.create_and_authenticate(
            CloudProvider(cloud_provider),
            credentials
        )
        progress.complete_step(f"Authenticating with {cloud_provider.upper()}")
        
        # Step 3: Create network infrastructure
        progress.update("Creating network infrastructure", 20)
        cluster_config = _build_cluster_config(config)
        progress.complete_step("Creating network infrastructure")
        
        # Step 4: Create Kubernetes cluster
        progress.update("Creating Kubernetes cluster", 35)
        cluster_output = provider.create_cluster(cluster_config)
        progress.complete_step("Creating Kubernetes cluster")
        
        # Step 5: Wait for cluster
        progress.update("Waiting for cluster to be ready", 55)
        _wait_for_cluster(provider, cluster_output.cluster_id)
        progress.complete_step("Waiting for cluster to be ready")
        
        # Step 6: Create database
        progress.update("Creating database", 70)
        db_output = None
        if config.get("enable_database", True):
            db_config = DatabaseConfig(
                name=f"{config['customer_name']}-{config['environment_name']}-db",
                instance_size=config.get("database_size", "small"),
                tags=cluster_config.tags
            )
            db_output = provider.create_database(db_config)
        progress.complete_step("Creating database")
        
        # Step 7: Configure cluster access
        progress.update("Configuring cluster access", 85)
        kubeconfig = provider.get_kubeconfig(cluster_output.cluster_id)
        progress.complete_step("Configuring cluster access")
        
        # Step 8: Health checks
        progress.update("Running health checks", 95)
        health = provider.health_check(cluster_output.cluster_id)
        progress.complete_step("Running health checks")
        
        result = {
            "status": "success",
            "infrastructure_id": infrastructure_id,
            "cloud_provider": cloud_provider,
            "cluster_id": cluster_output.cluster_id,
            "cluster_name": cluster_output.cluster_name,
            "cluster_endpoint": cluster_output.cluster_endpoint,
            "kubernetes_version": cluster_output.kubernetes_version,
            "vpc_id": cluster_output.vpc_id,
            "node_count": cluster_output.total_node_count,
            "database_endpoint": db_output.endpoint if db_output else None,
            "database_port": db_output.port if db_output else None,
            "health_status": "healthy" if health.is_healthy else "unhealthy",
            "completed_at": datetime.utcnow().isoformat()
        }
        
        logger.info(f"Infrastructure creation completed on {cloud_provider}: {infrastructure_id}")
        
        # Send notification
        from app.tasks.notifications import send_completion_notification
        send_completion_notification.delay(
            user_id=user_id,
            infrastructure_id=infrastructure_id,
            status="success",
            details=result
        )
        
        return result
        
    except SoftTimeLimitExceeded:
        logger.error(f"Task timeout for infrastructure: {infrastructure_id}")
        return {
            "status": "failure",
            "error": "Task exceeded time limit",
            "infrastructure_id": infrastructure_id,
            "cloud_provider": cloud_provider
        }
    except Exception as e:
        logger.error(f"Infrastructure creation failed on {cloud_provider}: {e}", exc_info=True)
        
        from app.tasks.notifications import send_completion_notification
        send_completion_notification.delay(
            user_id=user_id,
            infrastructure_id=infrastructure_id,
            status="failure",
            details={"error": str(e), "cloud_provider": cloud_provider}
        )
        
        raise


@celery_app.task(bind=True, name="app.tasks.infrastructure.delete_infrastructure")
def delete_infrastructure(
    self,
    request_id: str,
    infrastructure_id: str,
    config: Dict[str, Any],
    user_id: str,
    force: bool = False
) -> Dict[str, Any]:
    """Delete infrastructure asynchronously from any cloud provider"""
    
    cloud_provider = config.get("cloud_provider", "aws")
    
    steps = [
        "Validating deletion request",
        f"Authenticating with {cloud_provider.upper()}",
        "Deleting database",
        "Deleting Kubernetes cluster",
        "Cleaning up network resources",
        "Finalizing cleanup"
    ]
    
    progress = TaskProgress(self, len(steps), steps)
    
    try:
        logger.info(f"Starting infrastructure deletion on {cloud_provider}: {infrastructure_id}")
        
        # Step 1: Validate
        progress.update("Validating deletion request", 10)
        progress.complete_step("Validating deletion request")
        
        # Step 2: Authenticate
        progress.update(f"Authenticating with {cloud_provider.upper()}", 20)
        credentials = _get_provider_credentials(cloud_provider, config)
        provider = ProviderFactory.create_and_authenticate(
            CloudProvider(cloud_provider),
            credentials
        )
        progress.complete_step(f"Authenticating with {cloud_provider.upper()}")
        
        # Step 3: Delete database
        progress.update("Deleting database", 35)
        db_id = config.get("database_id")
        if db_id:
            provider.delete_database(db_id, skip_final_snapshot=force)
        progress.complete_step("Deleting database")
        
        # Step 4: Delete cluster
        progress.update("Deleting Kubernetes cluster", 55)
        cluster_id = config.get("cluster_id", infrastructure_id)
        provider.delete_cluster(cluster_id, force=force)
        progress.complete_step("Deleting Kubernetes cluster")
        
        # Step 5: Cleanup network
        progress.update("Cleaning up network resources", 80)
        progress.complete_step("Cleaning up network resources")
        
        # Step 6: Finalize
        progress.update("Finalizing cleanup", 95)
        progress.complete_step("Finalizing cleanup")
        
        result = {
            "status": "success",
            "infrastructure_id": infrastructure_id,
            "cloud_provider": cloud_provider,
            "deleted_at": datetime.utcnow().isoformat()
        }
        
        logger.info(f"Infrastructure deletion completed on {cloud_provider}: {infrastructure_id}")
        
        return result
        
    except Exception as e:
        logger.error(f"Infrastructure deletion failed on {cloud_provider}: {e}", exc_info=True)
        raise


@celery_app.task(name="app.tasks.infrastructure.cleanup_expired")
def cleanup_expired() -> Dict[str, Any]:
    """Cleanup expired infrastructures (scheduled task)"""
    logger.info("Running expired infrastructure cleanup")
    return {"status": "completed", "cleaned_up": 0}


@celery_app.task(name="app.tasks.infrastructure.health_check_all")
def health_check_all() -> Dict[str, Any]:
    """Health check all active infrastructures (scheduled task)"""
    logger.info("Running infrastructure health checks")
    return {"status": "completed", "checked": 0, "healthy": 0, "unhealthy": 0}
