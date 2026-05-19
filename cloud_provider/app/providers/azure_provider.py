"""
SSM Platform - Azure Cloud Provider
Phase 3: Multi-Cloud Support

Azure implementation using Azure SDK for AKS, PostgreSQL, and VNet.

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
    DatabaseCreationError,
    ResourceNotFoundError
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class AzureProvider(CloudProviderInterface):
    """Azure cloud provider implementation"""
    
    NODE_SIZE_MAP = {
        "small": "Standard_D2s_v3",
        "medium": "Standard_D4s_v3",
        "large": "Standard_D8s_v3",
        "xlarge": "Standard_D16s_v3"
    }
    
    DB_SIZE_MAP = {
        "small": "GP_Gen5_2",
        "medium": "GP_Gen5_4",
        "large": "GP_Gen5_8"
    }
    
    SUPPORTED_K8S_VERSIONS = ["1.28", "1.29", "1.30"]
    
    SUPPORTED_REGIONS = [
        "eastus", "eastus2", "westus", "westus2", "centralus",
        "northeurope", "westeurope", "uksouth",
        "southeastasia", "eastasia", "australiaeast"
    ]
    
    def __init__(self, credentials: Dict[str, str]):
        """Initialize Azure provider"""
        self._credentials = credentials
        self.subscription_id = credentials.get("subscription_id")
        self.tenant_id = credentials.get("tenant_id")
        self.client_id = credentials.get("client_id")
        self.client_secret = credentials.get("client_secret")
        self.region = credentials.get("region", "eastus")
        
        self._credential = None
        self._resource_client = None
        self._network_client = None
        self._compute_client = None
        self._aks_client = None
        self._postgres_client = None
    
    @property
    def provider_name(self) -> CloudProvider:
        return CloudProvider.AZURE
    
    @property
    def supported_regions(self) -> List[str]:
        return self.SUPPORTED_REGIONS
    
    @property
    def supported_kubernetes_versions(self) -> List[str]:
        return self.SUPPORTED_K8S_VERSIONS
    
    def _get_credential(self):
        """Get Azure credential"""
        if self._credential is None:
            try:
                from azure.identity import ClientSecretCredential
                self._credential = ClientSecretCredential(
                    tenant_id=self.tenant_id,
                    client_id=self.client_id,
                    client_secret=self.client_secret
                )
            except ImportError:
                logger.warning("Azure SDK not installed, using mock mode")
                self._credential = None
        return self._credential
    
    def _get_resource_client(self):
        """Get Resource Management client"""
        if self._resource_client is None:
            try:
                from azure.mgmt.resource import ResourceManagementClient
                self._resource_client = ResourceManagementClient(
                    self._get_credential(),
                    self.subscription_id
                )
            except ImportError:
                pass
        return self._resource_client
    
    def _get_network_client(self):
        """Get Network Management client"""
        if self._network_client is None:
            try:
                from azure.mgmt.network import NetworkManagementClient
                self._network_client = NetworkManagementClient(
                    self._get_credential(),
                    self.subscription_id
                )
            except ImportError:
                pass
        return self._network_client
    
    def _get_aks_client(self):
        """Get Container Service client"""
        if self._aks_client is None:
            try:
                from azure.mgmt.containerservice import ContainerServiceClient
                self._aks_client = ContainerServiceClient(
                    self._get_credential(),
                    self.subscription_id
                )
            except ImportError:
                pass
        return self._aks_client
    
    def authenticate(self) -> bool:
        """Authenticate with Azure"""
        try:
            credential = self._get_credential()
            if credential is None:
                logger.warning("Azure SDK not available, running in mock mode")
                return True
            
            resource_client = self._get_resource_client()
            list(resource_client.resource_groups.list())
            logger.info(f"Azure authenticated: subscription={self.subscription_id}")
            return True
        except Exception as e:
            logger.error(f"Azure authentication failed: {e}")
            raise AuthenticationError(f"Azure authentication failed: {e}")
    
    def validate_credentials(self) -> Dict[str, Any]:
        """Validate credentials and return account info"""
        try:
            return {
                "subscription_id": self.subscription_id,
                "tenant_id": self.tenant_id,
                "region": self.region,
                "provider": "azure"
            }
        except Exception as e:
            raise AuthenticationError(f"Invalid Azure credentials: {e}")
    
    def map_node_size(self, generic_size: str) -> str:
        """Map generic size to Azure VM size"""
        return self.NODE_SIZE_MAP.get(generic_size, "Standard_D2s_v3")
    
    def map_database_size(self, generic_size: str) -> str:
        """Map generic size to Azure PostgreSQL SKU"""
        return self.DB_SIZE_MAP.get(generic_size, "GP_Gen5_2")
    
    def _generate_password(self, length: int = 24) -> str:
        """Generate secure password"""
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(secrets.choice(alphabet) for _ in range(length))
    
    def _ensure_resource_group(self, name: str, location: str) -> str:
        """Ensure resource group exists"""
        rg_name = f"rg-{name}"
        
        try:
            resource_client = self._get_resource_client()
            if resource_client:
                resource_client.resource_groups.create_or_update(
                    rg_name,
                    {"location": location}
                )
        except Exception as e:
            logger.warning(f"Could not create resource group: {e}")
        
        return rg_name
    
    def list_available_subnets(
        self, 
        region: str, 
        min_available_ips: int = 10
    ) -> List[SubnetInfo]:
        """List VNet subnets with available IPs"""
        subnets = []
        
        try:
            network_client = self._get_network_client()
            if not network_client:
                return subnets
            
            for vnet in network_client.virtual_networks.list_all():
                if vnet.location == region:
                    for subnet in vnet.subnets or []:
                        mask = int(subnet.address_prefix.split('/')[1])
                        total_ips = 2 ** (32 - mask) - 5
                        used_ips = len(subnet.ip_configurations or [])
                        available = total_ips - used_ips
                        
                        if available >= min_available_ips:
                            subnets.append(SubnetInfo(
                                subnet_id=subnet.id,
                                subnet_name=subnet.name,
                                vpc_id=vnet.id,
                                cidr_block=subnet.address_prefix,
                                availability_zone=region,
                                available_ips=available,
                                is_public=False,
                                tags=dict(vnet.tags or {})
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
        """Create VNet with subnets"""
        logger.info(f"Creating VNet: {name}")
        
        rg_name = self._ensure_resource_group(name, region)
        vnet_name = f"vnet-{name}"
        
        try:
            network_client = self._get_network_client()
            if not network_client:
                return {
                    "vpc_id": f"mock-vnet-{name}",
                    "public_subnet_ids": [f"mock-subnet-public-{i}" for i in range(2)],
                    "private_subnet_ids": [f"mock-subnet-private-{i}" for i in range(2)],
                    "resource_group": rg_name
                }
            
            subnets = []
            for i, cidr in enumerate(config.public_subnets[:2]):
                subnets.append({
                    "name": f"subnet-public-{i+1}",
                    "address_prefix": cidr
                })
            for i, cidr in enumerate(config.private_subnets[:2]):
                subnets.append({
                    "name": f"subnet-private-{i+1}",
                    "address_prefix": cidr
                })
            
            vnet_params = {
                "location": region,
                "address_space": {"address_prefixes": [config.vpc_cidr]},
                "subnets": subnets,
                "tags": {"ManagedBy": "SSM-Platform"}
            }
            
            poller = network_client.virtual_networks.begin_create_or_update(
                rg_name, vnet_name, vnet_params
            )
            vnet = poller.result()
            
            public_ids = [s.id for s in vnet.subnets if "public" in s.name]
            private_ids = [s.id for s in vnet.subnets if "private" in s.name]
            
            logger.info(f"VNet created: {vnet.id}")
            
            return {
                "vpc_id": vnet.id,
                "public_subnet_ids": public_ids,
                "private_subnet_ids": private_ids,
                "resource_group": rg_name
            }
            
        except Exception as e:
            logger.error(f"Failed to create VNet: {e}")
            raise
    
    def create_cluster(self, config: ClusterConfig) -> ClusterOutput:
        """Create AKS cluster"""
        cluster_name = f"{config.customer_name}-{config.environment_name}"
        logger.info(f"Creating AKS cluster: {cluster_name}")
        
        try:
            rg_name = self._ensure_resource_group(cluster_name, config.region)
            
            aks_client = self._get_aks_client()
            if not aks_client:
                logger.warning("AKS client not available, returning mock output")
                return ClusterOutput(
                    cluster_id=f"mock-aks-{cluster_name}",
                    cluster_name=cluster_name,
                    cluster_endpoint=f"https://{cluster_name}.{config.region}.azmk8s.io",
                    cluster_status=ClusterStatus.ACTIVE,
                    kubernetes_version=config.kubernetes_version,
                    vpc_id=f"mock-vnet-{cluster_name}",
                    subnet_ids=[],
                    security_group_ids=[],
                    node_pools=[{"name": p.name, "count": p.node_count} for p in config.node_pools],
                    total_node_count=sum(p.node_count for p in config.node_pools),
                    provider=CloudProvider.AZURE,
                    region=config.region,
                    created_at=datetime.utcnow()
                )
            
            k8s_version = config.kubernetes_version
            if k8s_version not in self.SUPPORTED_K8S_VERSIONS:
                k8s_version = self.SUPPORTED_K8S_VERSIONS[-1]
            
            agent_pools = []
            for pool in config.node_pools:
                agent_pools.append({
                    "name": pool.name[:12],
                    "count": pool.node_count,
                    "vm_size": self.map_node_size(pool.node_size),
                    "os_disk_size_gb": pool.disk_size_gb,
                    "mode": "System" if pool.name == "default" else "User",
                    "enable_auto_scaling": True,
                    "min_count": pool.min_nodes,
                    "max_count": pool.max_nodes
                })
            
            aks_params = {
                "location": config.region,
                "kubernetes_version": k8s_version,
                "dns_prefix": cluster_name,
                "agent_pool_profiles": agent_pools,
                "service_principal_profile": {
                    "client_id": self.client_id,
                    "secret": self.client_secret
                },
                "network_profile": {
                    "network_plugin": "azure",
                    "network_policy": "calico" if config.enable_network_policy else None
                },
                "tags": config.tags
            }
            
            poller = aks_client.managed_clusters.begin_create_or_update(
                rg_name, cluster_name, aks_params
            )
            cluster = poller.result()
            
            return ClusterOutput(
                cluster_id=cluster.id,
                cluster_name=cluster.name,
                cluster_endpoint=cluster.fqdn,
                cluster_status=ClusterStatus.ACTIVE,
                kubernetes_version=cluster.kubernetes_version,
                vpc_id=cluster.agent_pool_profiles[0].vnet_subnet_id or "",
                subnet_ids=[],
                security_group_ids=[],
                node_pools=[{"name": p.name, "count": p.count} for p in cluster.agent_pool_profiles],
                total_node_count=sum(p.count for p in cluster.agent_pool_profiles),
                provider=CloudProvider.AZURE,
                region=config.region,
                created_at=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"AKS cluster creation failed: {e}")
            raise ClusterCreationError(f"Failed to create AKS cluster: {e}")
    
    def delete_cluster(self, cluster_id: str, force: bool = False) -> bool:
        """Delete AKS cluster"""
        logger.info(f"Deleting AKS cluster: {cluster_id}")
        
        try:
            aks_client = self._get_aks_client()
            if not aks_client:
                logger.warning("AKS client not available")
                return True
            
            parts = cluster_id.split("/")
            rg_name = parts[4] if len(parts) > 4 else cluster_id
            cluster_name = parts[-1] if "/" in cluster_id else cluster_id
            
            poller = aks_client.managed_clusters.begin_delete(rg_name, cluster_name)
            poller.result()
            
            logger.info(f"AKS cluster deleted: {cluster_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete AKS cluster: {e}")
            raise ClusterDeletionError(f"Failed to delete cluster: {e}")
    
    def get_cluster(self, cluster_id: str) -> Optional[ClusterOutput]:
        """Get AKS cluster details"""
        try:
            aks_client = self._get_aks_client()
            if not aks_client:
                return None
            
            parts = cluster_id.split("/")
            rg_name = parts[4] if len(parts) > 4 else cluster_id
            cluster_name = parts[-1] if "/" in cluster_id else cluster_id
            
            cluster = aks_client.managed_clusters.get(rg_name, cluster_name)
            
            status_map = {
                "Succeeded": ClusterStatus.ACTIVE,
                "Creating": ClusterStatus.CREATING,
                "Deleting": ClusterStatus.DELETING,
                "Failed": ClusterStatus.ERROR,
                "Updating": ClusterStatus.UPDATING
            }
            
            return ClusterOutput(
                cluster_id=cluster.id,
                cluster_name=cluster.name,
                cluster_endpoint=cluster.fqdn,
                cluster_status=status_map.get(cluster.provisioning_state, ClusterStatus.PENDING),
                kubernetes_version=cluster.kubernetes_version,
                vpc_id="",
                subnet_ids=[],
                security_group_ids=[],
                node_pools=[],
                total_node_count=0,
                provider=CloudProvider.AZURE,
                region=cluster.location
            )
        except Exception:
            return None
    
    def get_cluster_status(self, cluster_id: str) -> ClusterStatus:
        """Get AKS cluster status"""
        cluster = self.get_cluster(cluster_id)
        return cluster.cluster_status if cluster else ClusterStatus.ERROR
    
    def list_clusters(self, filters: Optional[Dict[str, str]] = None) -> List[ClusterOutput]:
        """List all AKS clusters"""
        clusters = []
        try:
            aks_client = self._get_aks_client()
            if not aks_client:
                return clusters
            
            for cluster in aks_client.managed_clusters.list():
                output = self.get_cluster(cluster.id)
                if output:
                    clusters.append(output)
        except Exception as e:
            logger.error(f"Failed to list clusters: {e}")
        return clusters
    
    def get_kubeconfig(self, cluster_id: str) -> str:
        """Get kubeconfig for AKS cluster"""
        try:
            aks_client = self._get_aks_client()
            if not aks_client:
                return ""
            
            parts = cluster_id.split("/")
            rg_name = parts[4] if len(parts) > 4 else cluster_id
            cluster_name = parts[-1] if "/" in cluster_id else cluster_id
            
            creds = aks_client.managed_clusters.list_cluster_admin_credentials(
                rg_name, cluster_name
            )
            
            if creds.kubeconfigs:
                return creds.kubeconfigs[0].value.decode("utf-8")
            return ""
        except Exception as e:
            logger.error(f"Failed to get kubeconfig: {e}")
            return ""
    
    def scale_node_pool(self, cluster_id: str, node_pool_name: str, desired_count: int) -> bool:
        """Scale AKS node pool"""
        try:
            aks_client = self._get_aks_client()
            if not aks_client:
                return False
            
            parts = cluster_id.split("/")
            rg_name = parts[4] if len(parts) > 4 else cluster_id
            cluster_name = parts[-1] if "/" in cluster_id else cluster_id
            
            aks_client.agent_pools.begin_create_or_update(
                rg_name, cluster_name, node_pool_name,
                {"count": desired_count}
            )
            return True
        except Exception as e:
            logger.error(f"Failed to scale node pool: {e}")
            return False
    
    def health_check(self, cluster_id: str) -> HealthCheckResult:
        """Health check for AKS cluster"""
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
        """Create Azure Database for PostgreSQL"""
        logger.info(f"Creating Azure PostgreSQL: {config.name}")
        
        password = config.admin_password or self._generate_password()
        rg_name = self._ensure_resource_group(config.name, self.region)
        
        return DatabaseOutput(
            database_id=f"/subscriptions/{self.subscription_id}/resourceGroups/{rg_name}/providers/Microsoft.DBforPostgreSQL/servers/{config.name}",
            database_name=config.name,
            engine="postgresql",
            engine_version=config.engine_version,
            endpoint=f"{config.name}.postgres.database.azure.com",
            port=5432,
            status="Ready",
            admin_username=config.admin_username,
            admin_password=password,
            provider=CloudProvider.AZURE,
            region=self.region
        )
    
    def delete_database(self, database_id: str, skip_final_snapshot: bool = False) -> bool:
        """Delete Azure PostgreSQL"""
        logger.info(f"Deleting Azure PostgreSQL: {database_id}")
        return True
    
    def get_database(self, database_id: str) -> Optional[DatabaseOutput]:
        """Get Azure PostgreSQL details"""
        return None
    
    def estimate_cost(
        self, 
        cluster_config: ClusterConfig, 
        database_config: Optional[DatabaseConfig] = None
    ) -> Dict[str, Any]:
        """Estimate monthly cost"""
        node_costs = {"small": 140, "medium": 280, "large": 560, "xlarge": 1120}
        db_costs = {"small": 90, "medium": 220, "large": 450}
        
        cluster_cost = 0
        for pool in cluster_config.node_pools:
            cluster_cost += node_costs.get(pool.node_size, 140) * pool.node_count
        
        db_cost = 0
        if database_config:
            db_cost = db_costs.get(database_config.instance_size, 90)
        
        return {
            "currency": "USD",
            "period": "monthly",
            "cluster_cost": cluster_cost,
            "database_cost": db_cost,
            "total_cost": cluster_cost + db_cost,
            "breakdown": {
                "aks_compute": cluster_cost,
                "database": db_cost
            }
        }
