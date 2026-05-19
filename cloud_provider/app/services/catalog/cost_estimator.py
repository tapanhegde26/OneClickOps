"""
SSM Platform - Cost Estimation Service
Phase 4: Platform Engineering

Cost estimation and tracking for multi-cloud infrastructure.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

from app.providers import CloudProvider
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PricingTier:
    """Pricing tier for a resource"""
    name: str
    hourly_rate: float
    monthly_rate: float
    description: str = ""


@dataclass
class ResourceCost:
    """Cost for a single resource"""
    resource_type: str
    resource_name: str
    quantity: int
    unit_cost: float
    total_cost: float
    period: str = "monthly"
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CostEstimate:
    """Complete cost estimate"""
    provider: CloudProvider
    region: str
    currency: str = "USD"
    period: str = "monthly"
    resources: List[ResourceCost] = field(default_factory=list)
    subtotal: float = 0.0
    discount: float = 0.0
    total: float = 0.0
    estimated_at: datetime = field(default_factory=datetime.utcnow)
    notes: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider.value,
            "region": self.region,
            "currency": self.currency,
            "period": self.period,
            "resources": [
                {
                    "type": r.resource_type,
                    "name": r.resource_name,
                    "quantity": r.quantity,
                    "unit_cost": r.unit_cost,
                    "total_cost": r.total_cost,
                    "details": r.details
                }
                for r in self.resources
            ],
            "subtotal": self.subtotal,
            "discount": self.discount,
            "total": self.total,
            "estimated_at": self.estimated_at.isoformat(),
            "notes": self.notes
        }


class CostEstimator:
    """Multi-cloud cost estimation service"""
    
    # Pricing data (simplified - in production, use cloud pricing APIs)
    PRICING = {
        CloudProvider.AWS: {
            "compute": {
                "small": {"hourly": 0.0832, "monthly": 60},      # t3.large
                "medium": {"hourly": 0.192, "monthly": 138},     # m5.xlarge
                "large": {"hourly": 0.384, "monthly": 276},      # m5.2xlarge
                "xlarge": {"hourly": 0.768, "monthly": 553}      # m5.4xlarge
            },
            "eks_control_plane": {"monthly": 73},
            "database": {
                "small": {"hourly": 0.068, "monthly": 49},       # db.t3.medium
                "medium": {"hourly": 0.228, "monthly": 164},     # db.r5.large
                "large": {"hourly": 0.456, "monthly": 328}       # db.r5.xlarge
            },
            "storage": {
                "gp3": {"gb_monthly": 0.08},
                "io1": {"gb_monthly": 0.125}
            },
            "nat_gateway": {"hourly": 0.045, "monthly": 32},
            "load_balancer": {"hourly": 0.0225, "monthly": 16}
        },
        CloudProvider.AZURE: {
            "compute": {
                "small": {"hourly": 0.077, "monthly": 55},       # Standard_D2s_v3
                "medium": {"hourly": 0.154, "monthly": 111},     # Standard_D4s_v3
                "large": {"hourly": 0.308, "monthly": 222},      # Standard_D8s_v3
                "xlarge": {"hourly": 0.616, "monthly": 443}      # Standard_D16s_v3
            },
            "aks_control_plane": {"monthly": 0},  # Free tier
            "database": {
                "small": {"hourly": 0.051, "monthly": 37},
                "medium": {"hourly": 0.204, "monthly": 147},
                "large": {"hourly": 0.408, "monthly": 294}
            },
            "storage": {
                "premium_ssd": {"gb_monthly": 0.12}
            },
            "nat_gateway": {"hourly": 0.045, "monthly": 32},
            "load_balancer": {"hourly": 0.025, "monthly": 18}
        },
        CloudProvider.GCP: {
            "compute": {
                "small": {"hourly": 0.067, "monthly": 48},       # e2-standard-2
                "medium": {"hourly": 0.134, "monthly": 96},      # e2-standard-4
                "large": {"hourly": 0.268, "monthly": 193},      # e2-standard-8
                "xlarge": {"hourly": 0.536, "monthly": 386}      # e2-standard-16
            },
            "gke_control_plane": {"monthly": 0},  # Free for one zonal cluster
            "database": {
                "small": {"hourly": 0.045, "monthly": 32},
                "medium": {"hourly": 0.18, "monthly": 130},
                "large": {"hourly": 0.36, "monthly": 259}
            },
            "storage": {
                "pd_ssd": {"gb_monthly": 0.17}
            },
            "nat_gateway": {"hourly": 0.044, "monthly": 32},
            "load_balancer": {"hourly": 0.025, "monthly": 18}
        }
    }
    
    # Size to node count mapping
    SIZE_NODE_COUNT = {
        "small": 3,
        "medium": 5,
        "large": 8,
        "xlarge": 12
    }
    
    def __init__(self):
        self._usage_data: Dict[str, List[Dict]] = {}
    
    def estimate(
        self,
        provider: CloudProvider,
        region: str,
        environment_size: str,
        node_count: Optional[int] = None,
        enable_database: bool = True,
        database_size: str = "small",
        storage_gb: int = 100,
        enable_nat: bool = True,
        enable_load_balancer: bool = True,
        discount_percent: float = 0.0
    ) -> CostEstimate:
        """
        Estimate infrastructure costs.
        
        Args:
            provider: Cloud provider
            region: Deployment region
            environment_size: Size (small, medium, large, xlarge)
            node_count: Override node count
            enable_database: Include database costs
            database_size: Database size
            storage_gb: Storage per node in GB
            enable_nat: Include NAT gateway
            enable_load_balancer: Include load balancer
            discount_percent: Discount percentage (0-100)
        """
        pricing = self.PRICING.get(provider, self.PRICING[CloudProvider.AWS])
        
        if node_count is None:
            node_count = self.SIZE_NODE_COUNT.get(environment_size, 3)
        
        resources = []
        subtotal = 0.0
        
        # Control plane cost
        control_plane_key = {
            CloudProvider.AWS: "eks_control_plane",
            CloudProvider.AZURE: "aks_control_plane",
            CloudProvider.GCP: "gke_control_plane"
        }.get(provider, "eks_control_plane")
        
        control_plane_cost = pricing.get(control_plane_key, {}).get("monthly", 0)
        if control_plane_cost > 0:
            resources.append(ResourceCost(
                resource_type="control_plane",
                resource_name=f"{provider.value.upper()} Control Plane",
                quantity=1,
                unit_cost=control_plane_cost,
                total_cost=control_plane_cost
            ))
            subtotal += control_plane_cost
        
        # Compute costs
        compute_pricing = pricing["compute"].get(environment_size, pricing["compute"]["small"])
        compute_cost = compute_pricing["monthly"] * node_count
        resources.append(ResourceCost(
            resource_type="compute",
            resource_name=f"Worker Nodes ({environment_size})",
            quantity=node_count,
            unit_cost=compute_pricing["monthly"],
            total_cost=compute_cost,
            details={"size": environment_size, "hourly_rate": compute_pricing["hourly"]}
        ))
        subtotal += compute_cost
        
        # Storage costs
        storage_pricing = list(pricing["storage"].values())[0]
        storage_cost = storage_pricing["gb_monthly"] * storage_gb * node_count
        resources.append(ResourceCost(
            resource_type="storage",
            resource_name="Node Storage",
            quantity=storage_gb * node_count,
            unit_cost=storage_pricing["gb_monthly"],
            total_cost=storage_cost,
            details={"gb_per_node": storage_gb}
        ))
        subtotal += storage_cost
        
        # Database costs
        if enable_database:
            db_pricing = pricing["database"].get(database_size, pricing["database"]["small"])
            db_cost = db_pricing["monthly"]
            resources.append(ResourceCost(
                resource_type="database",
                resource_name=f"Managed Database ({database_size})",
                quantity=1,
                unit_cost=db_cost,
                total_cost=db_cost,
                details={"size": database_size, "hourly_rate": db_pricing["hourly"]}
            ))
            subtotal += db_cost
        
        # NAT Gateway
        if enable_nat:
            nat_cost = pricing["nat_gateway"]["monthly"]
            resources.append(ResourceCost(
                resource_type="networking",
                resource_name="NAT Gateway",
                quantity=1,
                unit_cost=nat_cost,
                total_cost=nat_cost
            ))
            subtotal += nat_cost
        
        # Load Balancer
        if enable_load_balancer:
            lb_cost = pricing["load_balancer"]["monthly"]
            resources.append(ResourceCost(
                resource_type="networking",
                resource_name="Load Balancer",
                quantity=1,
                unit_cost=lb_cost,
                total_cost=lb_cost
            ))
            subtotal += lb_cost
        
        # Calculate discount
        discount = subtotal * (discount_percent / 100)
        total = subtotal - discount
        
        notes = [
            "Estimates are approximate and may vary based on actual usage",
            "Data transfer costs are not included",
            "Prices are based on on-demand rates"
        ]
        
        if discount_percent > 0:
            notes.append(f"Applied {discount_percent}% discount (reserved instances/committed use)")
        
        return CostEstimate(
            provider=provider,
            region=region,
            resources=resources,
            subtotal=round(subtotal, 2),
            discount=round(discount, 2),
            total=round(total, 2),
            notes=notes
        )
    
    def compare_providers(
        self,
        environment_size: str,
        node_count: Optional[int] = None,
        enable_database: bool = True,
        database_size: str = "small"
    ) -> Dict[str, CostEstimate]:
        """Compare costs across all providers"""
        estimates = {}
        
        for provider in CloudProvider:
            region = {
                CloudProvider.AWS: "us-east-1",
                CloudProvider.AZURE: "eastus",
                CloudProvider.GCP: "us-central1"
            }.get(provider, "us-east-1")
            
            estimates[provider.value] = self.estimate(
                provider=provider,
                region=region,
                environment_size=environment_size,
                node_count=node_count,
                enable_database=enable_database,
                database_size=database_size
            )
        
        return estimates
    
    def estimate_annual(
        self,
        provider: CloudProvider,
        region: str,
        environment_size: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Estimate annual costs with reserved instance savings"""
        monthly = self.estimate(provider, region, environment_size, **kwargs)
        
        # Reserved instance discounts (approximate)
        reserved_1yr_discount = 0.30  # 30% discount
        reserved_3yr_discount = 0.50  # 50% discount
        
        on_demand_annual = monthly.total * 12
        reserved_1yr_annual = on_demand_annual * (1 - reserved_1yr_discount)
        reserved_3yr_annual = on_demand_annual * (1 - reserved_3yr_discount)
        
        return {
            "monthly_estimate": monthly.to_dict(),
            "annual_estimates": {
                "on_demand": round(on_demand_annual, 2),
                "reserved_1yr": round(reserved_1yr_annual, 2),
                "reserved_3yr": round(reserved_3yr_annual, 2)
            },
            "savings": {
                "reserved_1yr": round(on_demand_annual - reserved_1yr_annual, 2),
                "reserved_3yr": round(on_demand_annual - reserved_3yr_annual, 2)
            }
        }
    
    def track_usage(
        self,
        infrastructure_id: str,
        provider: CloudProvider,
        resources: Dict[str, Any],
        timestamp: Optional[datetime] = None
    ) -> None:
        """Track resource usage for cost analysis"""
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        if infrastructure_id not in self._usage_data:
            self._usage_data[infrastructure_id] = []
        
        self._usage_data[infrastructure_id].append({
            "timestamp": timestamp.isoformat(),
            "provider": provider.value,
            "resources": resources
        })
    
    def get_usage_report(
        self,
        infrastructure_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Get usage report for an infrastructure"""
        usage = self._usage_data.get(infrastructure_id, [])
        
        if start_date:
            usage = [u for u in usage if datetime.fromisoformat(u["timestamp"]) >= start_date]
        if end_date:
            usage = [u for u in usage if datetime.fromisoformat(u["timestamp"]) <= end_date]
        
        return {
            "infrastructure_id": infrastructure_id,
            "data_points": len(usage),
            "usage": usage
        }


# Global instance
_estimator: Optional[CostEstimator] = None


def get_cost_estimator() -> CostEstimator:
    """Get the global cost estimator instance"""
    global _estimator
    if _estimator is None:
        _estimator = CostEstimator()
    return _estimator
