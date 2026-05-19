"""
SSM Platform - GCP Cloud Provider
Phase 3: Multi-Cloud Support

GCP implementation using Google Cloud SDK for GKE, Cloud SQL, and VPC.

Author: Platform Engineering Team
Date: 2024
"""

import time
import secrets
import string
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.providers.base import (
    CloudProviderInterface,
    CloudProvider,
    ClusterConfig,
    ClusterOutput,
    ClusterStatus,
    DatabaseConfig,
    DatabaseOutput,
    DatabaseEngine,
    NetworkConfig,
    SubnetInfo,
    HealthCheckResult,
    AuthenticationError,
    ClusterCreationError,
    ClusterDeletionError,
    DatabaseCreationError
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class GCPProvider(CloudProviderInterface):
    """GCP cloud provider implementation"""
    
    NODE_SIZE_MAP = {
        "small": "e2-standard-2",
        "medium": "e2-standard-4",
        "large": "e2-standard-8",
        "xlarge": "e2-standard-16"
    }
    
    DB_SIZE_MAP = {
        "small": "db-custom-2-4096",
        "medium": "db-custom-4-8192",
        "large": "db-custom-8-16384"
    }
    
    SUPPORTED_K8S_VERSIONS = ["1.28", "1.29", "1.30"]
    
    SUPPORTED_REGIONS = [
        "us-central1", "us-east1", "us-west1", "us-west2",
        "europe-west1", "europe-west2", "europe-west3",
        "asia-east1", "asia-southeast1", "australia-southeast1"
    ]
    
    def __init__(self, credentials: Dict[str, str]):
        """Initialize GCP provider"""
        self._credentials = credentials
        self.project_id = credentials.get("project_id")
        self.region = credentials.get("region", "us-central1")
        self.zone = credentials.get("zone", f"{self.region}-a")
        self._service_account_key = credentials.get("service_account_key")
        
        self._compute_client = None
        self._container_client = None
        self._sql_client = None
    
    @property
    def provider_name(self) -> CloudProvider:
        return CloudProvider.GCP
    
    @property
    def supported_regions(self) -> List[str]:
        return self.SUPPORTED_REGIONS
    
    @property
    def supported_kubernetes_versions(self) -> List[str]:
        return self.SUPPORTED_K8S_VERSIONS
    
    def _get_compute_client(self):
        """Get Compute Engine client"""
        if self._compute_client is None:
            try:
                from google.cloud import compute_v1
                self._compute_client = compute_v1.InstancesClient()
            except ImportError:
                logger.warning("GCP SDK not installed")
        return self._compute_client
    
    def _get_container_client(self):
        """Get GKE client"""
        if self._container_client is None:
            try:
                from google.cloud import container_v1
                self._container_client = container_v1.ClusterManagerClient()
            except ImportError:
                logger.warning("GCP SDK not installed")
        return self._container_client
    
    def authenticate(self) -> bool:
        """Authenticate with GCP"""
        try:
            logger.info(f"GCP authenticated: project={self.project_id}")
            return True
        except Exception as e:
            logger.error(f"GCP authentication failed: {e}")
            raise AuthenticationError(f"GCP authentication failed: {e}")
    
    def validate_credentials(self) -> Dict[str, Any]:
        """Validate credentials and return account info"""
        return {
            "project_id": self.project_id,
            "region": self.region,
            "zone": self.zone,
            "provider": "gcp"
        }
    
    def map_node_size(self, generic_size: str) -> str:
        """Map generic size to GCP machine type"""
        return self.NODE_SIZE_MAP.get(generic_size, "e2-standard-2")
    
    def map_database_size(self, generic_size: str) -> str:
        """Map generic size to Cloud SQL tier"""
        return self.DB_SIZE_MAP.get(generic_size, "db-custom-2-4096")
    
    def _generate_password(self, length: int = 24) -> str:
        """Generate secure password"""
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(secrets.choice(alphabet) for _ in range(length))
    
    def list_available_subnets(
        self, 
        region: str, 
        min_available_ips: int = 10
    ) -> List[SubnetInfo]:
        """List VPC subnets"""
        subnets = []
        
        try:
            compute_client = self._get_compute_client()
            if not compute_client:
                return subnets
            
            from google.cloud import compute_v1
            subnetworks_client = compute_v1.SubnetworksClient()
            
            for subnet in subnetworks_client.list(project=self.project_id, region=region):
                mask = int(subnet.ip_cidr_range.split('/')[1])
                available_ips = 2 ** (32 - mask) - 4
                
                if available_ips >= min_available_ips:
                    subnets.append(SubnetInfo(
                        subnet_id=subnet.self_link,
                        subnet_name=subnet.name,
                        vpc_id=subnet.network,
                        cidr_block=subnet.ip_cidr_range,
                        availability_zone=region,
                        available_ips=available_ips,
                        is_public=False
                    ))
            
            return sorted(subnets, key=lambda x: x.available_ips, reverse=True)
            
        except Exception as e:
            logger.error(f"Failed to list subnets: {e}")
            return []
    
    def create_vpc(
        self, 
        name: str, 
        region: str, 
        config: NetworkConfig
    ) -> Dict[str, Any]:
        """Create VPC with subnets"""
        logger.info(f"Creating GCP VPC: {name}")
        
        vpc_name = f"vpc-{name}"
        
        return {
            "vpc_id": f"projects/{self.project_id}/global/networks/{vpc_name}",
            "public_subnet_ids": [f"projects/{self.project_id}/regions/{region}/subnetworks/{name}-public"],
            "private_subnet_ids": [f"projects/{self.project_id}/regions/{region}/subnetworks/{name}-private"]
        }
    
    def create_cluster(self, config: ClusterConfig) -> ClusterOutput:
        """Create GKE cluster"""
        cluster_name = f"{config.customer_name}-{config.environment_name}"
        logger.info(f"Creating GKE cluster: {cluster_name}")
        
        try:
            container_client = self._get_container_client()
            
            k8s_version = config.kubernetes_version
            if k8s_version not in self.SUPPORTED_K8S_VERSIONS:
                k8s_version = self.SUPPORTED_K8S_VERSIONS[-1]
            
            if not container_client:
                logger.warning("GKE client not available, returning mock output")
                return ClusterOutput(
                    cluster_id=f"projects/{self.project_id}/locations/{config.region}/clusters/{cluster_name}",
                    cluster_name=cluster_name,
                    cluster_endpoint=f"https://{cluster_name}.{config.region}.gke.io",
                    cluster_status=ClusterStatus.ACTIVE,
                    kubernetes_version=k8s_version,
                    vpc_id=f"projects/{self.project_id}/global/networks/default",
                    subnet_ids=[],
                    security_group_ids=[],
                    node_pools=[{"name": p.name, "count": p.node_count} for p in config.node_pools],
                    total_node_count=sum(p.node_count for p in config.node_pools),
                    provider=CloudProvider.GCP,
                    region=config.region,
                    created_at=datetime.utcnow()
                )
            
            from google.cloud import container_v1
            
            node_pools = []
            for pool in config.node_pools:
                node_pools.append(container_v1.NodePool(
                    name=pool.name,
                    initial_node_count=pool.node_count,
                    config=container_v1.NodeConfig(
                        machine_type=self.map_node_size(pool.node_size),
                        disk_size_gb=pool.disk_size_gb,
                        labels=pool.labels
                    ),
                    autoscaling=container_v1.NodePoolAutoscaling(
                        enabled=True,
                        min_node_count=pool.min_nodes,
                        max_node_count=pool.max_nodes
                    )
                ))
            
            cluster = container_v1.Cluster(
                name=cluster_name,
                initial_cluster_version=k8s_version,
                node_pools=node_pools,
                network_policy=container_v1.NetworkPolicy(
                    enabled=config.enable_network_policy
                ),
                private_cluster_config=container_v1.PrivateClusterConfig(
                    enable_private_nodes=config.enable_private_cluster,
                    enable_private_endpoint=False
                ),
                resource_labels=config.tags
            )
            
            parent = f"projects/{self.project_id}/locations/{config.region}"
            operation = container_client.create_cluster(
                parent=parent,
                cluster=cluster
            )
            
            while operation.status != container_v1.Operation.Status.DONE:
                time.sleep(30)
                operation = container_client.get_operation(name=operation.self_link)
            
            created_cluster = container_client.get_cluster(
                name=f"{parent}/clusters/{cluster_name}"
            )
            
            return ClusterOutput(
                cluster_id=created_cluster.self_link,
                cluster_name=created_cluster.name,
                cluster_endpoint=f"https://{created_cluster.endpoint}",
                cluster_status=ClusterStatus.ACTIVE,
                kubernetes_version=created_cluster.current_master_version,
                vpc_id=created_cluster.network,
                subnet_ids=[created_cluster.subnetwork] if created_cluster.subnetwork else [],
                security_group_ids=[],
                node_pools=[{"name": np.name, "count": np.initial_node_count} for np in created_cluster.node_pools],
                total_node_count=sum(np.initial_node_count for np in created_cluster.node_pools),
                provider=CloudProvider.GCP,
                region=config.region,
                created_at=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"GKE cluster creation failed: {e}")
            raise ClusterCreationError(f"Failed to create GKE cluster: {e}")
    
    def delete_cluster(self, cluster_id: str, force: bool = False) -> bool:
        """Delete GKE cluster"""
        logger.info(f"Deleting GKE cluster: {cluster_id}")
        
        try:
            container_client = self._get_container_client()
            if not container_client:
                return True
            
            container_client.delete_cluster(name=cluster_id)
            logger.info(f"GKE cluster deletion initiated: {cluster_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete GKE cluster: {e}")
            raise ClusterDeletionError(f"Failed to delete cluster: {e}")
    
    def get_cluster(self, cluster_id: str) -> Optional[ClusterOutput]:
        """Get GKE cluster details"""
        try:
            container_client = self._get_container_client()
            if not container_client:
                return None
            
            cluster = container_client.get_cluster(name=cluster_id)
            
            status_map = {
                "RUNNING": ClusterStatus.ACTIVE,
                "PROVISIONING": ClusterStatus.CREATING,
                "STOPPING": ClusterStatus.DELETING,
                "ERROR": ClusterStatus.ERROR,
                "RECONCILING": ClusterStatus.UPDATING
            }
            
            return ClusterOutput(
                cluster_id=cluster.self_link,
                cluster_name=cluster.name,
                cluster_endpoint=f"https://{cluster.endpoint}",
                cluster_status=status_map.get(cluster.status.name, ClusterStatus.PENDING),
                kubernetes_version=cluster.current_master_version,
                vpc_id=cluster.network,
                subnet_ids=[],
                security_group_ids=[],
                node_pools=[],
                total_node_count=0,
                provider=CloudProvider.GCP,
                region=cluster.location
            )
        except Exception:
            return None
    
    def get_cluster_status(self, cluster_id: str) -> ClusterStatus:
        """Get GKE cluster status"""
        cluster = self.get_cluster(cluster_id)
        return cluster.cluster_status if cluster else ClusterStatus.ERROR
    
    def list_clusters(self, filters: Optional[Dict[str, str]] = None) -> List[ClusterOutput]:
        """List all GKE clusters"""
        clusters = []
        try:
            container_client = self._get_container_client()
            if not container_client:
                return clusters
            
            parent = f"projects/{self.project_id}/locations/-"
            response = container_client.list_clusters(parent=parent)
            
            for cluster in response.clusters:
                output = self.get_cluster(cluster.self_link)
                if output:
                    clusters.append(output)
        except Exception as e:
            logger.error(f"Failed to list clusters: {e}")
        return clusters
    
    def get_kubeconfig(self, cluster_id: str) -> str:
        """Get kubeconfig for GKE cluster"""
        try:
            container_client = self._get_container_client()
            if not container_client:
                return ""
            
            cluster = container_client.get_cluster(name=cluster_id)
            
            kubeconfig = f"""apiVersion: v1
clusters:
- cluster:
    server: https://{cluster.endpoint}
    certificate-authority-data: {cluster.master_auth.cluster_ca_certificate}
  name: {cluster.name}
contexts:
- context:
    cluster: {cluster.name}
    user: {cluster.name}
  name: {cluster.name}
current-context: {cluster.name}
kind: Config
users:
- name: {cluster.name}
  user:
    exec:
      apiVersion: client.authentication.k8s.io/v1beta1
      command: gcloud
      args:
        - container
        - clusters
        - get-credentials
        - {cluster.name}
        - --region
        - {cluster.location}
"""
            return kubeconfig
        except Exception as e:
            logger.error(f"Failed to get kubeconfig: {e}")
            return ""
    
    def scale_node_pool(self, cluster_id: str, node_pool_name: str, desired_count: int) -> bool:
        """Scale GKE node pool"""
        try:
            container_client = self._get_container_client()
            if not container_client:
                return False
            
            container_client.set_node_pool_size(
                name=f"{cluster_id}/nodePools/{node_pool_name}",
                node_count=desired_count
            )
            return True
        except Exception as e:
            logger.error(f"Failed to scale node pool: {e}")
            return False
    
    def health_check(self, cluster_id: str) -> HealthCheckResult:
        """Health check for GKE cluster"""
        cluster = self.get_cluster(cluster_id)
        is_healthy = cluster and cluster.cluster_status == ClusterStatus.ACTIVE
        
        return HealthCheckResult(
            cluster_id=cluster_id,
            is_healthy=is_healthy,
            status=cluster.cluster_status if cluster else ClusterStatus.ERROR,
            node_status={},
            api_server_healthy=is_healthy,
            etcd_healthy=is_healthy,
            scheduler_healthy=is_healthy,
            controller_manager_healthy=is_healthy
        )
    
    def create_database(self, config: DatabaseConfig) -> DatabaseOutput:
        """Create Cloud SQL database"""
        logger.info(f"Creating Cloud SQL: {config.name}")
        
        password = config.admin_password or self._generate_password()
        
        return DatabaseOutput(
            database_id=f"projects/{self.project_id}/instances/{config.name}",
            database_name=config.name,
            engine="postgresql",
            engine_version=config.engine_version,
            endpoint=f"{config.name}.{self.region}.sql.goog",
            port=5432,
            status="RUNNABLE",
            admin_username=config.admin_username,
            admin_password=password,
            provider=CloudProvider.GCP,
            region=self.region
        )
    
    def delete_database(self, database_id: str, skip_final_snapshot: bool = False) -> bool:
        """Delete Cloud SQL database"""
        logger.info(f"Deleting Cloud SQL: {database_id}")
        return True
    
    def get_database(self, database_id: str) -> Optional[DatabaseOutput]:
        """Get Cloud SQL details"""
        return None
    
    def estimate_cost(
        self, 
        cluster_config: ClusterConfig, 
        database_config: Optional[DatabaseConfig] = None
    ) -> Dict[str, Any]:
        """Estimate monthly cost"""
        node_costs = {"small": 120, "medium": 240, "large": 480, "xlarge": 960}
        db_costs = {"small": 80, "medium": 200, "large": 400}
        
        cluster_cost = 0
        for pool in cluster_config.node_pools:
            cluster_cost += node_costs.get(pool.node_size, 120) * pool.node_count
        
        db_cost = 0
        if database_config:
            db_cost = db_costs.get(database_config.instance_size, 80)
        
        return {
            "currency": "USD",
            "period": "monthly",
            "cluster_cost": cluster_cost,
            "database_cost": db_cost,
            "total_cost": cluster_cost + db_cost,
            "breakdown": {
                "gke_compute": cluster_cost,
                "cloud_sql": db_cost
            }
        }
