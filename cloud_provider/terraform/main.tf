# SSM Platform - Main Terraform Configuration
# Phase 3: Multi-Cloud Support
# Unified entry point that delegates to provider-specific modules

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    # Backend configuration provided via -backend-config
  }
}

# AWS Provider
provider "aws" {
  region = var.cloud_provider == "aws" ? var.region : "us-east-1"

  default_tags {
    tags = local.common_tags
  }
}

# Azure Provider
provider "azurerm" {
  features {}
  skip_provider_registration = true
}

# GCP Provider
provider "google" {
  project = var.cloud_provider == "gcp" ? var.gcp_project_id : null
  region  = var.cloud_provider == "gcp" ? var.region : "us-central1"
}

# AWS Module
module "aws" {
  source = "./modules/aws"
  count  = var.cloud_provider == "aws" ? 1 : 0

  cluster_name       = local.cluster_name
  region             = var.region
  kubernetes_version = var.kubernetes_version
  
  vpc_cidr        = var.vpc_cidr
  public_subnets  = var.public_subnets
  private_subnets = var.private_subnets
  
  node_pools = [for pool in var.node_pools : {
    name       = pool.name
    node_count = pool.node_count
    min_nodes  = pool.min_nodes
    max_nodes  = pool.max_nodes
    node_size  = local.node_size_map["aws"][pool.node_size]
    disk_size  = pool.disk_size
    labels     = pool.labels
  }]
  
  enable_private_cluster = var.enable_private_cluster
  enable_nat_gateway     = var.enable_nat_gateway
  
  enable_database         = var.enable_database
  database_engine         = var.database_engine
  database_version        = var.database_version
  database_instance_class = local.db_size_map["aws"][var.database_size]
  database_storage_gb     = var.database_storage_gb
  database_multi_az       = var.database_multi_az
  database_admin_username = var.database_admin_username
  database_admin_password = var.database_admin_password
  
  tags = local.common_tags
}

# Azure Module
module "azure" {
  source = "./modules/azure"
  count  = var.cloud_provider == "azure" ? 1 : 0

  cluster_name       = local.cluster_name
  location           = var.region
  kubernetes_version = var.kubernetes_version
  
  vnet_cidr       = var.vpc_cidr
  public_subnets  = var.public_subnets
  private_subnets = var.private_subnets
  
  node_pools = [for pool in var.node_pools : {
    name       = pool.name
    node_count = pool.node_count
    min_nodes  = pool.min_nodes
    max_nodes  = pool.max_nodes
    vm_size    = local.node_size_map["azure"][pool.node_size]
    disk_size  = pool.disk_size
    labels     = pool.labels
  }]
  
  enable_private_cluster = var.enable_private_cluster
  
  enable_database         = var.enable_database
  database_sku            = local.db_size_map["azure"][var.database_size]
  database_storage_mb     = var.database_storage_gb * 1024
  database_admin_username = var.database_admin_username
  database_admin_password = var.database_admin_password
  
  tags = local.common_tags
}

# GCP Module
module "gcp" {
  source = "./modules/gcp"
  count  = var.cloud_provider == "gcp" ? 1 : 0

  cluster_name       = local.cluster_name
  project_id         = var.gcp_project_id
  region             = var.region
  kubernetes_version = var.kubernetes_version
  
  network_cidr    = var.vpc_cidr
  public_subnets  = var.public_subnets
  private_subnets = var.private_subnets
  
  node_pools = [for pool in var.node_pools : {
    name         = pool.name
    node_count   = pool.node_count
    min_nodes    = pool.min_nodes
    max_nodes    = pool.max_nodes
    machine_type = local.node_size_map["gcp"][pool.node_size]
    disk_size    = pool.disk_size
    labels       = pool.labels
  }]
  
  enable_private_cluster = var.enable_private_cluster
  
  enable_database         = var.enable_database
  database_tier           = local.db_size_map["gcp"][var.database_size]
  database_disk_size      = var.database_storage_gb
  database_admin_password = var.database_admin_password
  
  labels = local.common_tags
}

# GCP-specific variable
variable "gcp_project_id" {
  description = "GCP Project ID"
  type        = string
  default     = ""
}
