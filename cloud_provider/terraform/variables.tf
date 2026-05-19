# SSM Platform - Unified Terraform Variables
# Phase 3: Multi-Cloud Support
# Common variables used across all cloud providers

# Cloud Provider Selection
variable "cloud_provider" {
  description = "Cloud provider to use (aws, azure, gcp)"
  type        = string
  default     = "aws"

  validation {
    condition     = contains(["aws", "azure", "gcp"], var.cloud_provider)
    error_message = "Cloud provider must be one of: aws, azure, gcp"
  }
}

# Environment Configuration
variable "customer_name" {
  description = "Customer identifier"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.customer_name))
    error_message = "Customer name must be lowercase alphanumeric with hyphens"
  }
}

variable "environment_name" {
  description = "Environment name"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.environment_name))
    error_message = "Environment name must be lowercase alphanumeric with hyphens"
  }
}

variable "environment_type" {
  description = "Environment type (dev, qa, stage, uat, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "qa", "stage", "uat", "prod"], var.environment_type)
    error_message = "Environment type must be one of: dev, qa, stage, uat, prod"
  }
}

variable "region" {
  description = "Cloud region for deployment"
  type        = string
}

# Kubernetes Configuration
variable "kubernetes_version" {
  description = "Kubernetes version"
  type        = string
  default     = "1.29"
}

variable "node_pools" {
  description = "Node pool configurations"
  type = list(object({
    name       = string
    node_count = number
    min_nodes  = number
    max_nodes  = number
    node_size  = string
    disk_size  = number
    labels     = map(string)
  }))
  default = [{
    name       = "default"
    node_count = 3
    min_nodes  = 2
    max_nodes  = 10
    node_size  = "medium"
    disk_size  = 100
    labels     = {}
  }]
}

# Network Configuration
variable "vpc_cidr" {
  description = "VPC CIDR block"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnets" {
  description = "Public subnet CIDRs"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
}

variable "private_subnets" {
  description = "Private subnet CIDRs"
  type        = list(string)
  default     = ["10.0.10.0/24", "10.0.11.0/24", "10.0.12.0/24"]
}

variable "enable_private_cluster" {
  description = "Enable private cluster (no public endpoint)"
  type        = bool
  default     = true
}

variable "enable_nat_gateway" {
  description = "Enable NAT gateway for private subnets"
  type        = bool
  default     = true
}

# Database Configuration
variable "enable_database" {
  description = "Enable managed database"
  type        = bool
  default     = true
}

variable "database_engine" {
  description = "Database engine (postgresql, mysql)"
  type        = string
  default     = "postgresql"
}

variable "database_version" {
  description = "Database engine version"
  type        = string
  default     = "15"
}

variable "database_size" {
  description = "Database instance size (small, medium, large)"
  type        = string
  default     = "small"
}

variable "database_storage_gb" {
  description = "Database storage in GB"
  type        = number
  default     = 100
}

variable "database_multi_az" {
  description = "Enable multi-AZ for database"
  type        = bool
  default     = false
}

variable "database_admin_username" {
  description = "Database admin username"
  type        = string
  default     = "dbadmin"
}

variable "database_admin_password" {
  description = "Database admin password"
  type        = string
  sensitive   = true
}

# Features
variable "enable_monitoring" {
  description = "Enable monitoring stack"
  type        = bool
  default     = true
}

variable "enable_logging" {
  description = "Enable centralized logging"
  type        = bool
  default     = true
}

variable "enable_ingress" {
  description = "Enable ingress controller"
  type        = bool
  default     = true
}

variable "enable_autoscaling" {
  description = "Enable cluster autoscaler"
  type        = bool
  default     = true
}

# Tags
variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default     = {}
}

# Locals for computed values
locals {
  cluster_name = "${var.customer_name}-${var.environment_name}"
  
  common_tags = merge(var.tags, {
    Customer      = var.customer_name
    Environment   = var.environment_name
    EnvironmentType = var.environment_type
    ManagedBy     = "SSM-Platform"
    Terraform     = "true"
  })
  
  # Node size mappings per provider
  node_size_map = {
    aws = {
      small  = "t3.large"
      medium = "m5.xlarge"
      large  = "m5.2xlarge"
      xlarge = "m5.4xlarge"
    }
    azure = {
      small  = "Standard_D2s_v3"
      medium = "Standard_D4s_v3"
      large  = "Standard_D8s_v3"
      xlarge = "Standard_D16s_v3"
    }
    gcp = {
      small  = "e2-standard-2"
      medium = "e2-standard-4"
      large  = "e2-standard-8"
      xlarge = "e2-standard-16"
    }
  }
  
  db_size_map = {
    aws = {
      small  = "db.t3.medium"
      medium = "db.r5.large"
      large  = "db.r5.xlarge"
    }
    azure = {
      small  = "GP_Gen5_2"
      medium = "GP_Gen5_4"
      large  = "GP_Gen5_8"
    }
    gcp = {
      small  = "db-custom-2-4096"
      medium = "db-custom-4-8192"
      large  = "db-custom-8-16384"
    }
  }
}
