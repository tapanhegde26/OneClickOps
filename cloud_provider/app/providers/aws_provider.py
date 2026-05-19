"""
SSM Platform - AWS Cloud Provider
Phase 3: Multi-Cloud Support

AWS implementation using boto3 for EKS, RDS, and VPC management.

Author: Platform Engineering Team
Date: 2024
"""

import time
import base64
import secrets
import string
from typing import Dict, Any, List, Optional
from datetime import datetime
import boto3
from botocore.exceptions import ClientError, WaiterError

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
    ResourceNotFoundError,
    QuotaExceededError
)
from app.core.logging import get_logger

logger = get_logger(__name__)


class AWSProvider(CloudProviderInterface):
    """AWS cloud provider implementation"""
    
    # Instance type mappings
    NODE_SIZE_MAP = {
        "small": "t3.large",
        "medium": "m5.xlarge", 
        "large": "m5.2xlarge",
        "xlarge": "m5.4xlarge"
    }
    
    DB_SIZE_MAP = {
        "small": "db.t3.medium",
        "medium": "db.r5.large",
        "large": "db.r5.xlarge"
    }
    
    SUPPORTED_K8S_VERSIONS = ["1.28", "1.29", "1.30"]
    
    SUPPORTED_REGIONS = [
        "us-east-1", "us-east-2", "us-west-1", "us-west-2",
        "eu-west-1", "eu-west-2", "eu-central-1",
        "ap-south-1", "ap-southeast-1", "ap-southeast-2", "ap-northeast-1"
    ]
    
    def __init__(self, credentials: Dict[str, str]):
        """
        Initialize AWS provider.
        
        Args:
            credentials: Dict with access_key_id, secret_access_key, region
        """
        self.region = credentials.get("region", "us-east-1")
        self._credentials = credentials
        self._session: Optional[boto3.Session] = None
        self._ec2_client = None
        self._eks_client = None
        self._rds_client = None
        self._iam_client = None
        self._sts_client = None
        self._account_id: Optional[str] = None
    
    @property
    def provider_name(self) -> CloudProvider:
        return CloudProvider.AWS
    
    @property
    def supported_regions(self) -> List[str]:
        return self.SUPPORTED_REGIONS
    
    @property
    def supported_kubernetes_versions(self) -> List[str]:
        return self.SUPPORTED_K8S_VERSIONS
    
    def _get_session(self) -> boto3.Session:
        """Get or create boto3 session"""
        if self._session is None:
            self._session = boto3.Session(
                aws_access_key_id=self._credentials.get("access_key_id"),
                aws_secret_access_key=self._credentials.get("secret_access_key"),
                region_name=self.region
            )
        return self._session
    
    @property
    def ec2(self):
        if self._ec2_client is None:
            self._ec2_client = self._get_session().client("ec2")
        return self._ec2_client
    
    @property
    def eks(self):
        if self._eks_client is None:
            self._eks_client = self._get_session().client("eks")
        return self._eks_client
    
    @property
    def rds(self):
        if self._rds_client is None:
            self._rds_client = self._get_session().client("rds")
        return self._rds_client
    
    @property
    def iam(self):
        if self._iam_client is None:
            self._iam_client = self._get_session().client("iam")
        return self._iam_client
    
    @property
    def sts(self):
        if self._sts_client is None:
            self._sts_client = self._get_session().client("sts")
        return self._sts_client
    
    def authenticate(self) -> bool:
        """Authenticate with AWS"""
        try:
            response = self.sts.get_caller_identity()
            self._account_id = response["Account"]
            logger.info(f"AWS authenticated: account={self._account_id}")
            return True
        except ClientError as e:
            logger.error(f"AWS authentication failed: {e}")
            raise AuthenticationError(f"AWS authentication failed: {e}")
    
    def validate_credentials(self) -> Dict[str, Any]:
        """Validate credentials and return account info"""
        try:
            identity = self.sts.get_caller_identity()
            return {
                "account_id": identity["Account"],
                "user_arn": identity["Arn"],
                "user_id": identity["UserId"],
                "region": self.region,
                "provider": "aws"
            }
        except ClientError as e:
            raise AuthenticationError(f"Invalid AWS credentials: {e}")
    
    def map_node_size(self, generic_size: str) -> str:
        """Map generic size to AWS instance type"""
        return self.NODE_SIZE_MAP.get(generic_size, "t3.large")
    
    def map_database_size(self, generic_size: str) -> str:
        """Map generic size to RDS instance type"""
        return self.DB_SIZE_MAP.get(generic_size, "db.t3.medium")
    
    def _generate_password(self, length: int = 24) -> str:
        """Generate secure password"""
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(secrets.choice(alphabet) for _ in range(length))
    
    def _get_or_create_eks_role(self) -> str:
        """Get or create EKS cluster IAM role"""
        role_name = "SSM-EKS-Cluster-Role"
        
        try:
            response = self.iam.get_role(RoleName=role_name)
            return response["Role"]["Arn"]
        except ClientError:
            pass
        
        trust_policy = {
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "eks.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        }
        
        self.iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=str(trust_policy).replace("'", '"'),
            Description="SSM Platform EKS Cluster Role"
        )
        
        self.iam.attach_role_policy(
            RoleName=role_name,
            PolicyArn="arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
        )
        
        time.sleep(10)
        response = self.iam.get_role(RoleName=role_name)
        return response["Role"]["Arn"]
    
    def _get_or_create_node_role(self) -> str:
        """Get or create EKS node IAM role"""
        role_name = "SSM-EKS-Node-Role"
        
        try:
            response = self.iam.get_role(RoleName=role_name)
            return response["Role"]["Arn"]
        except ClientError:
            pass
        
        trust_policy = {
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "ec2.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        }
        
        self.iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=str(trust_policy).replace("'", '"'),
            Description="SSM Platform EKS Node Role"
        )
        
        policies = [
            "arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy",
            "arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy",
            "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly"
        ]
        
        for policy in policies:
            self.iam.attach_role_policy(RoleName=role_name, PolicyArn=policy)
        
        time.sleep(10)
        response = self.iam.get_role(RoleName=role_name)
        return response["Role"]["Arn"]
    
    def list_available_subnets(
        self, 
        region: str, 
        min_available_ips: int = 10
    ) -> List[SubnetInfo]:
        """List VPC subnets with available IPs"""
        subnets = []
        
        try:
            response = self.ec2.describe_subnets()
            
            for subnet in response["Subnets"]:
                if subnet["AvailableIpAddressCount"] >= min_available_ips:
                    name = subnet["SubnetId"]
                    tags = {t["Key"]: t["Value"] for t in subnet.get("Tags", [])}
                    if "Name" in tags:
                        name = tags["Name"]
                    
                    subnets.append(SubnetInfo(
                        subnet_id=subnet["SubnetId"],
                        subnet_name=name,
                        vpc_id=subnet["VpcId"],
                        cidr_block=subnet["CidrBlock"],
                        availability_zone=subnet["AvailabilityZone"],
                        available_ips=subnet["AvailableIpAddressCount"],
                        is_public=subnet.get("MapPublicIpOnLaunch", False),
                        tags=tags
                    ))
            
            return sorted(subnets, key=lambda x: x.available_ips, reverse=True)
            
        except ClientError as e:
            logger.error(f"Failed to list subnets: {e}")
            return []
    
    def create_vpc(
        self, 
        name: str, 
        region: str, 
        config: NetworkConfig
    ) -> Dict[str, Any]:
        """Create VPC with subnets"""
        logger.info(f"Creating VPC: {name}")
        
        vpc_response = self.ec2.create_vpc(
            CidrBlock=config.vpc_cidr,
            TagSpecifications=[{
                "ResourceType": "vpc",
                "Tags": [{"Key": "Name", "Value": name}]
            }]
        )
        vpc_id = vpc_response["Vpc"]["VpcId"]
        
        self.ec2.modify_vpc_attribute(VpcId=vpc_id, EnableDnsHostnames={"Value": True})
        self.ec2.modify_vpc_attribute(VpcId=vpc_id, EnableDnsSupport={"Value": True})
        
        azs = self.ec2.describe_availability_zones()["AvailabilityZones"][:3]
        
        public_subnet_ids = []
        private_subnet_ids = []
        
        for i, cidr in enumerate(config.public_subnets[:len(azs)]):
            subnet = self.ec2.create_subnet(
                VpcId=vpc_id,
                CidrBlock=cidr,
                AvailabilityZone=azs[i]["ZoneName"],
                TagSpecifications=[{
                    "ResourceType": "subnet",
                    "Tags": [{"Key": "Name", "Value": f"{name}-public-{i+1}"}]
                }]
            )
            public_subnet_ids.append(subnet["Subnet"]["SubnetId"])
        
        for i, cidr in enumerate(config.private_subnets[:len(azs)]):
            subnet = self.ec2.create_subnet(
                VpcId=vpc_id,
                CidrBlock=cidr,
                AvailabilityZone=azs[i]["ZoneName"],
                TagSpecifications=[{
                    "ResourceType": "subnet",
                    "Tags": [{"Key": "Name", "Value": f"{name}-private-{i+1}"}]
                }]
            )
            private_subnet_ids.append(subnet["Subnet"]["SubnetId"])
        
        igw = self.ec2.create_internet_gateway(
            TagSpecifications=[{
                "ResourceType": "internet-gateway",
                "Tags": [{"Key": "Name", "Value": f"{name}-igw"}]
            }]
        )
        igw_id = igw["InternetGateway"]["InternetGatewayId"]
        self.ec2.attach_internet_gateway(InternetGatewayId=igw_id, VpcId=vpc_id)
        
        logger.info(f"VPC created: {vpc_id}")
        
        return {
            "vpc_id": vpc_id,
            "public_subnet_ids": public_subnet_ids,
            "private_subnet_ids": private_subnet_ids,
            "internet_gateway_id": igw_id
        }
    
    def create_cluster(self, config: ClusterConfig) -> ClusterOutput:
        """Create EKS cluster"""
        cluster_name = f"{config.customer_name}-{config.environment_name}"
        logger.info(f"Creating EKS cluster: {cluster_name}")
        
        try:
            cluster_role_arn = self._get_or_create_eks_role()
            node_role_arn = self._get_or_create_node_role()
            
            if config.use_existing_vpc and config.existing_subnet_ids:
                subnet_ids = config.existing_subnet_ids
            else:
                vpc_result = self.create_vpc(
                    name=cluster_name,
                    region=config.region,
                    config=config.network
                )
                subnet_ids = vpc_result["private_subnet_ids"]
            
            vpc_id = self.ec2.describe_subnets(
                SubnetIds=[subnet_ids[0]]
            )["Subnets"][0]["VpcId"]
            
            sg = self.ec2.create_security_group(
                GroupName=f"{cluster_name}-sg",
                Description=f"Security group for {cluster_name}",
                VpcId=vpc_id,
                TagSpecifications=[{
                    "ResourceType": "security-group",
                    "Tags": [{"Key": "Name", "Value": f"{cluster_name}-sg"}]
                }]
            )
            sg_id = sg["GroupId"]
            
            k8s_version = config.kubernetes_version
            if k8s_version not in self.SUPPORTED_K8S_VERSIONS:
                k8s_version = self.SUPPORTED_K8S_VERSIONS[-1]
            
            self.eks.create_cluster(
                name=cluster_name,
                version=k8s_version,
                roleArn=cluster_role_arn,
                resourcesVpcConfig={
                    "subnetIds": subnet_ids,
                    "securityGroupIds": [sg_id],
                    "endpointPublicAccess": not config.enable_private_cluster,
                    "endpointPrivateAccess": True
                },
                tags=config.tags
            )
            
            logger.info(f"Waiting for EKS cluster to be active: {cluster_name}")
            waiter = self.eks.get_waiter("cluster_active")
            waiter.wait(name=cluster_name, WaiterConfig={"Delay": 30, "MaxAttempts": 40})
            
            for pool in config.node_pools:
                self._create_node_group(cluster_name, pool, subnet_ids, node_role_arn, config.tags)
            
            cluster = self.eks.describe_cluster(name=cluster_name)["cluster"]
            
            return ClusterOutput(
                cluster_id=cluster_name,
                cluster_name=cluster_name,
                cluster_endpoint=cluster["endpoint"],
                cluster_status=ClusterStatus.ACTIVE,
                kubernetes_version=cluster["version"],
                vpc_id=vpc_id,
                subnet_ids=subnet_ids,
                security_group_ids=[sg_id],
                node_pools=[{"name": p.name, "count": p.node_count} for p in config.node_pools],
                total_node_count=sum(p.node_count for p in config.node_pools),
                certificate_authority=cluster["certificateAuthority"]["data"],
                provider=CloudProvider.AWS,
                region=self.region,
                created_at=datetime.utcnow()
            )
            
        except ClientError as e:
            logger.error(f"EKS cluster creation failed: {e}")
            raise ClusterCreationError(f"Failed to create EKS cluster: {e}")
    
    def _create_node_group(self, cluster_name, pool, subnet_ids, node_role_arn, tags):
        """Create EKS managed node group"""
        ng_name = f"{cluster_name}-{pool.name}"
        
        self.eks.create_nodegroup(
            clusterName=cluster_name,
            nodegroupName=ng_name,
            scalingConfig={
                "minSize": pool.min_nodes,
                "maxSize": pool.max_nodes,
                "desiredSize": pool.node_count
            },
            diskSize=pool.disk_size_gb,
            subnets=subnet_ids,
            instanceTypes=[self.map_node_size(pool.node_size)],
            nodeRole=node_role_arn,
            labels=pool.labels,
            tags=tags
        )
        logger.info(f"Node group created: {ng_name}")
    
    def delete_cluster(self, cluster_id: str, force: bool = False) -> bool:
        """Delete EKS cluster"""
        logger.info(f"Deleting EKS cluster: {cluster_id}")
        
        try:
            nodegroups = self.eks.list_nodegroups(clusterName=cluster_id)
            for ng in nodegroups.get("nodegroups", []):
                self.eks.delete_nodegroup(clusterName=cluster_id, nodegroupName=ng)
                logger.info(f"Deleting node group: {ng}")
            
            for ng in nodegroups.get("nodegroups", []):
                waiter = self.eks.get_waiter("nodegroup_deleted")
                waiter.wait(clusterName=cluster_id, nodegroupName=ng)
            
            self.eks.delete_cluster(name=cluster_id)
            logger.info(f"EKS cluster deletion initiated: {cluster_id}")
            return True
            
        except ClientError as e:
            logger.error(f"Failed to delete EKS cluster: {e}")
            raise ClusterDeletionError(f"Failed to delete cluster: {e}")
    
    def get_cluster(self, cluster_id: str) -> Optional[ClusterOutput]:
        """Get EKS cluster details"""
        try:
            cluster = self.eks.describe_cluster(name=cluster_id)["cluster"]
            
            status_map = {
                "CREATING": ClusterStatus.CREATING,
                "ACTIVE": ClusterStatus.ACTIVE,
                "DELETING": ClusterStatus.DELETING,
                "FAILED": ClusterStatus.ERROR,
                "UPDATING": ClusterStatus.UPDATING
            }
            
            return ClusterOutput(
                cluster_id=cluster_id,
                cluster_name=cluster["name"],
                cluster_endpoint=cluster["endpoint"],
                cluster_status=status_map.get(cluster["status"], ClusterStatus.PENDING),
                kubernetes_version=cluster["version"],
                vpc_id=cluster["resourcesVpcConfig"]["vpcId"],
                subnet_ids=cluster["resourcesVpcConfig"]["subnetIds"],
                security_group_ids=cluster["resourcesVpcConfig"]["securityGroupIds"],
                node_pools=[],
                total_node_count=0,
                certificate_authority=cluster["certificateAuthority"]["data"],
                provider=CloudProvider.AWS,
                region=self.region
            )
        except ClientError:
            return None
    
    def get_cluster_status(self, cluster_id: str) -> ClusterStatus:
        """Get EKS cluster status"""
        try:
            cluster = self.eks.describe_cluster(name=cluster_id)["cluster"]
            status_map = {
                "CREATING": ClusterStatus.CREATING,
                "ACTIVE": ClusterStatus.ACTIVE,
                "DELETING": ClusterStatus.DELETING,
                "FAILED": ClusterStatus.ERROR,
                "UPDATING": ClusterStatus.UPDATING
            }
            return status_map.get(cluster["status"], ClusterStatus.PENDING)
        except ClientError:
            return ClusterStatus.ERROR
    
    def list_clusters(self, filters: Optional[Dict[str, str]] = None) -> List[ClusterOutput]:
        """List all EKS clusters"""
        clusters = []
        try:
            response = self.eks.list_clusters()
            for name in response.get("clusters", []):
                cluster = self.get_cluster(name)
                if cluster:
                    clusters.append(cluster)
        except ClientError as e:
            logger.error(f"Failed to list clusters: {e}")
        return clusters
    
    def get_kubeconfig(self, cluster_id: str) -> str:
        """Get kubeconfig for EKS cluster"""
        cluster = self.eks.describe_cluster(name=cluster_id)["cluster"]
        
        kubeconfig = f"""apiVersion: v1
clusters:
- cluster:
    server: {cluster["endpoint"]}
    certificate-authority-data: {cluster["certificateAuthority"]["data"]}
  name: {cluster_id}
contexts:
- context:
    cluster: {cluster_id}
    user: {cluster_id}
  name: {cluster_id}
current-context: {cluster_id}
kind: Config
users:
- name: {cluster_id}
  user:
    exec:
      apiVersion: client.authentication.k8s.io/v1beta1
      command: aws
      args:
        - eks
        - get-token
        - --cluster-name
        - {cluster_id}
"""
        return kubeconfig
    
    def scale_node_pool(self, cluster_id: str, node_pool_name: str, desired_count: int) -> bool:
        """Scale EKS node group"""
        try:
            self.eks.update_nodegroup_config(
                clusterName=cluster_id,
                nodegroupName=node_pool_name,
                scalingConfig={"desiredSize": desired_count}
            )
            return True
        except ClientError as e:
            logger.error(f"Failed to scale node group: {e}")
            return False
    
    def health_check(self, cluster_id: str) -> HealthCheckResult:
        """Health check for EKS cluster"""
        try:
            cluster = self.eks.describe_cluster(name=cluster_id)["cluster"]
            is_healthy = cluster["status"] == "ACTIVE"
            
            return HealthCheckResult(
                cluster_id=cluster_id,
                is_healthy=is_healthy,
                status=ClusterStatus.ACTIVE if is_healthy else ClusterStatus.ERROR,
                node_status={},
                api_server_healthy=is_healthy,
                etcd_healthy=is_healthy,
                scheduler_healthy=is_healthy,
                controller_manager_healthy=is_healthy
            )
        except ClientError as e:
            return HealthCheckResult(
                cluster_id=cluster_id,
                is_healthy=False,
                status=ClusterStatus.ERROR,
                node_status={},
                api_server_healthy=False,
                etcd_healthy=False,
                scheduler_healthy=False,
                controller_manager_healthy=False,
                issues=[str(e)]
            )
    
    def create_database(self, config: DatabaseConfig) -> DatabaseOutput:
        """Create RDS database"""
        logger.info(f"Creating RDS database: {config.name}")
        
        password = config.admin_password or self._generate_password()
        
        engine_map = {
            DatabaseEngine.POSTGRESQL: "postgres",
            DatabaseEngine.MYSQL: "mysql",
            DatabaseEngine.MARIADB: "mariadb"
        }
        
        try:
            self.rds.create_db_instance(
                DBInstanceIdentifier=config.name,
                DBInstanceClass=self.map_database_size(config.instance_size),
                Engine=engine_map[config.engine],
                EngineVersion=config.engine_version,
                MasterUsername=config.admin_username,
                MasterUserPassword=password,
                AllocatedStorage=config.storage_gb,
                MultiAZ=config.multi_az,
                PubliclyAccessible=config.publicly_accessible,
                BackupRetentionPeriod=config.backup_retention_days,
                Tags=[{"Key": k, "Value": v} for k, v in config.tags.items()]
            )
            
            waiter = self.rds.get_waiter("db_instance_available")
            waiter.wait(DBInstanceIdentifier=config.name)
            
            db = self.rds.describe_db_instances(
                DBInstanceIdentifier=config.name
            )["DBInstances"][0]
            
            return DatabaseOutput(
                database_id=config.name,
                database_name=config.name,
                engine=db["Engine"],
                engine_version=db["EngineVersion"],
                endpoint=db["Endpoint"]["Address"],
                port=db["Endpoint"]["Port"],
                status=db["DBInstanceStatus"],
                admin_username=config.admin_username,
                admin_password=password,
                provider=CloudProvider.AWS,
                region=self.region
            )
            
        except ClientError as e:
            logger.error(f"RDS creation failed: {e}")
            raise DatabaseCreationError(f"Failed to create database: {e}")
    
    def delete_database(self, database_id: str, skip_final_snapshot: bool = False) -> bool:
        """Delete RDS database"""
        try:
            params = {"DBInstanceIdentifier": database_id}
            if skip_final_snapshot:
                params["SkipFinalSnapshot"] = True
            else:
                params["FinalDBSnapshotIdentifier"] = f"{database_id}-final"
            
            self.rds.delete_db_instance(**params)
            return True
        except ClientError as e:
            logger.error(f"Failed to delete database: {e}")
            return False
    
    def get_database(self, database_id: str) -> Optional[DatabaseOutput]:
        """Get RDS database details"""
        try:
            db = self.rds.describe_db_instances(
                DBInstanceIdentifier=database_id
            )["DBInstances"][0]
            
            return DatabaseOutput(
                database_id=database_id,
                database_name=database_id,
                engine=db["Engine"],
                engine_version=db["EngineVersion"],
                endpoint=db["Endpoint"]["Address"],
                port=db["Endpoint"]["Port"],
                status=db["DBInstanceStatus"],
                admin_username=db["MasterUsername"],
                provider=CloudProvider.AWS,
                region=self.region
            )
        except ClientError:
            return None
    
    def estimate_cost(
        self, 
        cluster_config: ClusterConfig, 
        database_config: Optional[DatabaseConfig] = None
    ) -> Dict[str, Any]:
        """Estimate monthly cost"""
        node_costs = {"small": 150, "medium": 300, "large": 600, "xlarge": 1200}
        db_costs = {"small": 100, "medium": 250, "large": 500}
        
        cluster_cost = 73
        for pool in cluster_config.node_pools:
            cluster_cost += node_costs.get(pool.node_size, 150) * pool.node_count
        
        db_cost = 0
        if database_config:
            db_cost = db_costs.get(database_config.instance_size, 100)
        
        return {
            "currency": "USD",
            "period": "monthly",
            "cluster_cost": cluster_cost,
            "database_cost": db_cost,
            "total_cost": cluster_cost + db_cost,
            "breakdown": {
                "eks_control_plane": 73,
                "compute": cluster_cost - 73,
                "database": db_cost
            }
        }
