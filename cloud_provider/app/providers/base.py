"""
SSM Platform - Cloud Provider Base Interface
Phase 3: Multi-Cloud Support

Abstract base class defining the contract for all cloud providers.

Author: Platform Engineering Team
Date: 2024
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from enum import Enum
from datetime import datetime


class CloudProvider(str, Enum):
    """Supported cloud providers"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"


class ClusterStatus(str, Enum):
    """Cluster lifecycle status"""
    PENDING = "pending"
    CREATING = "creating"
    ACTIVE = "active"
    UPDATING = "updating"
    DELETING = "deleting"
    DELETED = "deleted"
    ERROR = "error"


class DatabaseEngine(str, Enum):
    """Supported database engines"""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    MARIADB = "mariadb"


@dataclass
class NetworkConfig:
    """Network configuration for cluster"""
    vpc_cidr: str = "10.0.0.0/16"
    public_subnets: List[str] = field(default_factory=lambda: ["10.0.1.0/24", "10.0.2.0/24"])
    private_subnets: List[str] = field(default_factory=lambda: ["10.0.10.0/24", "10.0.11.0/24"])
    enable_nat_gateway: bool = True
    single_nat_gateway: bool = True


@dataclass
class NodePoolConfig:
    """Node pool configuration"""
    name: str
    node_count: int
    min_nodes: int = 1
    max_nodes: int = 10
    node_size: str = "medium"  # small, medium, large, xlarge
    disk_size_gb: int = 100
    labels: Dict[str, str] = field(default_factory=dict)
    taints: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class ClusterConfig:
    """Kubernetes cluster configuration"""
    name: str
    region: str
    kubernetes_version: str
    customer_name: str
    environment_name: str
    environment_type: str  # dev, qa, stage, prod
    
    # Node configuration
    node_pools: List[NodePoolConfig] = field(default_factory=list)
    
    # Network configuration
    network: Optional[NetworkConfig] = None
    use_existing_vpc: bool = False
    existing_vpc_id: Optional[str] = None
    existing_subnet_ids: Optional[List[str]] = None
    
    # Features
    enable_private_cluster: bool = True
    enable_network_policy: bool = True
    enable_pod_security_policy: bool = False
    enable_cluster_autoscaler: bool = True
    
    # Add-ons
    enable_ingress_controller: bool = True
    enable_monitoring: bool = True
    enable_logging: bool = True
    
    # Tags/Labels
    tags: Dict[str, str] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.node_pools:
            self.node_pools = [
                NodePoolConfig(
                    name="default",
                    node_count=3,
                    min_nodes=2,
                    max_nodes=10,
                    node_size="medium"
                )
            ]
        if not self.network:
            self.network = NetworkConfig()
        
        # Add default tags
        self.tags.update({
            "Customer": self.customer_name,
            "Environment": self.environment_name,
            "EnvironmentType": self.environment_type,
            "ManagedBy": "SSM-Platform",
            "CreatedAt": datetime.utcnow().isoformat()
        })


@dataclass
class DatabaseConfig:
    """Database configuration"""
    name: str
    engine: DatabaseEngine = DatabaseEngine.POSTGRESQL
    engine_version: str = "15"
    instance_size: str = "medium"  # small, medium, large
    storage_gb: int = 100
    multi_az: bool = False
    backup_retention_days: int = 7
    admin_username: str = "dbadmin"
    admin_password: Optional[str] = None  # Will be generated if not provided
    
    # Network
    publicly_accessible: bool = False
    vpc_id: Optional[str] = None
    subnet_ids: Optional[List[str]] = None
    
    # Tags
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class ClusterOutput:
    """Output from cluster creation"""
    cluster_id: str
    cluster_name: str
    cluster_endpoint: str
    cluster_status: ClusterStatus
    kubernetes_version: str
    
    # Network info
    vpc_id: str
    subnet_ids: List[str]
    security_group_ids: List[str]
    
    # Node info
    node_pools: List[Dict[str, Any]]
    total_node_count: int
    
    # Access
    kubeconfig: Optional[str] = None
    certificate_authority: Optional[str] = None
    
    # Load balancer
    load_balancer_dns: Optional[str] = None
    load_balancer_ip: Optional[str] = None
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    provider: Optional[CloudProvider] = None
    region: Optional[str] = None
    
    # Raw provider response
    raw_response: Optional[Dict[str, Any]] = None


@dataclass
class DatabaseOutput:
    """Output from database creation"""
    database_id: str
    database_name: str
    engine: str
    engine_version: str
    endpoint: str
    port: int
    status: str
    
    # Credentials
    admin_username: str
    admin_password: Optional[str] = None  # Only returned on creation
    
    # Network
    vpc_id: Optional[str] = None
    subnet_group: Optional[str] = None
    security_group_ids: List[str] = field(default_factory=list)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    provider: Optional[CloudProvider] = None
    region: Optional[str] = None


@dataclass
class SubnetInfo:
    """Subnet information"""
    subnet_id: str
    subnet_name: str
    vpc_id: str
    cidr_block: str
    availability_zone: str
    available_ips: int
    is_public: bool = False
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class HealthCheckResult:
    """Health check result for a cluster"""
    cluster_id: str
    is_healthy: bool
    status: ClusterStatus
    node_status: Dict[str, str]  # node_name -> status
    api_server_healthy: bool
    etcd_healthy: bool
    scheduler_healthy: bool
    controller_manager_healthy: bool
    issues: List[str] = field(default_factory=list)
    checked_at: datetime = field(default_factory=datetime.utcnow)


class CloudProviderInterface(ABC):
    """
    Abstract base class for cloud providers.
    
    All cloud provider implementations must inherit from this class
    and implement all abstract methods.
    """
    
    @property
    @abstractmethod
    def provider_name(self) -> CloudProvider:
        """Return the cloud provider enum value"""
        pass
    
    @property
    @abstractmethod
    def supported_regions(self) -> List[str]:
        """Return list of supported regions"""
        pass
    
    @property
    @abstractmethod
    def supported_kubernetes_versions(self) -> List[str]:
        """Return list of supported Kubernetes versions"""
        pass
    
    # Authentication
    @abstractmethod
    def authenticate(self) -> bool:
        """
        Authenticate with the cloud provider.
        
        Returns:
            bool: True if authentication successful
        
        Raises:
            AuthenticationError: If authentication fails
        """
        pass
    
    @abstractmethod
    def validate_credentials(self) -> Dict[str, Any]:
        """
        Validate credentials and return account info.
        
        Returns:
            Dict with account_id, user/role info, permissions
        """
        pass
    
    # Cluster Operations
    @abstractmethod
    def create_cluster(self, config: ClusterConfig) -> ClusterOutput:
        """
        Create a Kubernetes cluster.
        
        Args:
            config: Cluster configuration
            
        Returns:
            ClusterOutput with cluster details
            
        Raises:
            ClusterCreationError: If cluster creation fails
        """
        pass
    
    @abstractmethod
    def delete_cluster(self, cluster_id: str, force: bool = False) -> bool:
        """
        Delete a Kubernetes cluster.
        
        Args:
            cluster_id: Cluster identifier
            force: Force deletion even if resources exist
            
        Returns:
            bool: True if deletion initiated successfully
        """
        pass
    
    @abstractmethod
    def get_cluster(self, cluster_id: str) -> Optional[ClusterOutput]:
        """
        Get cluster details.
        
        Args:
            cluster_id: Cluster identifier
            
        Returns:
            ClusterOutput or None if not found
        """
        pass
    
    @abstractmethod
    def get_cluster_status(self, cluster_id: str) -> ClusterStatus:
        """
        Get cluster status.
        
        Args:
            cluster_id: Cluster identifier
            
        Returns:
            ClusterStatus enum value
        """
        pass
    
    @abstractmethod
    def list_clusters(self, filters: Optional[Dict[str, str]] = None) -> List[ClusterOutput]:
        """
        List all clusters.
        
        Args:
            filters: Optional filters (e.g., customer_name, environment)
            
        Returns:
            List of ClusterOutput
        """
        pass
    
    @abstractmethod
    def get_kubeconfig(self, cluster_id: str) -> str:
        """
        Get kubeconfig for cluster.
        
        Args:
            cluster_id: Cluster identifier
            
        Returns:
            Kubeconfig YAML string
        """
        pass
    
    @abstractmethod
    def scale_node_pool(
        self, 
        cluster_id: str, 
        node_pool_name: str, 
        desired_count: int
    ) -> bool:
        """
        Scale a node pool.
        
        Args:
            cluster_id: Cluster identifier
            node_pool_name: Name of the node pool
            desired_count: Desired number of nodes
            
        Returns:
            bool: True if scaling initiated
        """
        pass
    
    @abstractmethod
    def health_check(self, cluster_id: str) -> HealthCheckResult:
        """
        Perform health check on cluster.
        
        Args:
            cluster_id: Cluster identifier
            
        Returns:
            HealthCheckResult with detailed status
        """
        pass
    
    # Network Operations
    @abstractmethod
    def list_available_subnets(
        self, 
        region: str, 
        min_available_ips: int = 10
    ) -> List[SubnetInfo]:
        """
        List subnets with available IPs.
        
        Args:
            region: Cloud region
            min_available_ips: Minimum required available IPs
            
        Returns:
            List of SubnetInfo sorted by available IPs (descending)
        """
        pass
    
    @abstractmethod
    def create_vpc(
        self, 
        name: str, 
        region: str, 
        config: NetworkConfig
    ) -> Dict[str, Any]:
        """
        Create a VPC with subnets.
        
        Args:
            name: VPC name
            region: Cloud region
            config: Network configuration
            
        Returns:
            Dict with vpc_id, subnet_ids, etc.
        """
        pass
    
    # Database Operations
    @abstractmethod
    def create_database(self, config: DatabaseConfig) -> DatabaseOutput:
        """
        Create a managed database instance.
        
        Args:
            config: Database configuration
            
        Returns:
            DatabaseOutput with connection details
        """
        pass
    
    @abstractmethod
    def delete_database(self, database_id: str, skip_final_snapshot: bool = False) -> bool:
        """
        Delete a database instance.
        
        Args:
            database_id: Database identifier
            skip_final_snapshot: Skip final backup snapshot
            
        Returns:
            bool: True if deletion initiated
        """
        pass
    
    @abstractmethod
    def get_database(self, database_id: str) -> Optional[DatabaseOutput]:
        """
        Get database details.
        
        Args:
            database_id: Database identifier
            
        Returns:
            DatabaseOutput or None if not found
        """
        pass
    
    # Utility Methods
    @abstractmethod
    def map_node_size(self, generic_size: str) -> str:
        """
        Map generic size to provider-specific instance type.
        
        Args:
            generic_size: Generic size (small, medium, large, xlarge)
            
        Returns:
            Provider-specific instance type
        """
        pass
    
    @abstractmethod
    def map_database_size(self, generic_size: str) -> str:
        """
        Map generic size to provider-specific database instance type.
        
        Args:
            generic_size: Generic size (small, medium, large)
            
        Returns:
            Provider-specific database instance type
        """
        pass
    
    @abstractmethod
    def estimate_cost(
        self, 
        cluster_config: ClusterConfig, 
        database_config: Optional[DatabaseConfig] = None
    ) -> Dict[str, Any]:
        """
        Estimate monthly cost for infrastructure.
        
        Args:
            cluster_config: Cluster configuration
            database_config: Optional database configuration
            
        Returns:
            Dict with cost breakdown
        """
        pass


class CloudProviderError(Exception):
    """Base exception for cloud provider errors"""
    pass


class AuthenticationError(CloudProviderError):
    """Authentication failed"""
    pass


class ClusterCreationError(CloudProviderError):
    """Cluster creation failed"""
    pass


class ClusterDeletionError(CloudProviderError):
    """Cluster deletion failed"""
    pass


class DatabaseCreationError(CloudProviderError):
    """Database creation failed"""
    pass


class ResourceNotFoundError(CloudProviderError):
    """Resource not found"""
    pass


class QuotaExceededError(CloudProviderError):
    """Cloud quota exceeded"""
    pass


class NetworkError(CloudProviderError):
    """Network operation failed"""
    pass
