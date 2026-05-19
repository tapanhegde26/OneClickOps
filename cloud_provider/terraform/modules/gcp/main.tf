# SSM Platform - GCP Module
# Phase 3: Multi-Cloud Support

terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

# Variables
variable "cluster_name" { type = string }
variable "project_id" { type = string }
variable "region" { type = string }
variable "kubernetes_version" { type = string }
variable "network_cidr" { type = string }
variable "public_subnets" { type = list(string) }
variable "private_subnets" { type = list(string) }
variable "node_pools" { type = list(any) }
variable "enable_private_cluster" { type = bool }
variable "enable_database" { type = bool }
variable "database_tier" { type = string }
variable "database_disk_size" { type = number }
variable "database_admin_password" { type = string }
variable "labels" { type = map(string) }

# VPC Network
resource "google_compute_network" "main" {
  name                    = "${var.cluster_name}-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

# Subnets
resource "google_compute_subnetwork" "private" {
  count         = length(var.private_subnets)
  name          = "${var.cluster_name}-private-${count.index + 1}"
  project       = var.project_id
  region        = var.region
  network       = google_compute_network.main.id
  ip_cidr_range = var.private_subnets[count.index]

  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.${100 + count.index}.0.0/16"
  }

  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.${200 + count.index}.0.0/20"
  }

  private_ip_google_access = true
}

resource "google_compute_subnetwork" "public" {
  count         = length(var.public_subnets)
  name          = "${var.cluster_name}-public-${count.index + 1}"
  project       = var.project_id
  region        = var.region
  network       = google_compute_network.main.id
  ip_cidr_range = var.public_subnets[count.index]
}

# Cloud Router for NAT
resource "google_compute_router" "main" {
  name    = "${var.cluster_name}-router"
  project = var.project_id
  region  = var.region
  network = google_compute_network.main.id
}

resource "google_compute_router_nat" "main" {
  name                               = "${var.cluster_name}-nat"
  project                            = var.project_id
  router                             = google_compute_router.main.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}

# GKE Cluster
resource "google_container_cluster" "main" {
  name     = var.cluster_name
  project  = var.project_id
  location = var.region

  network    = google_compute_network.main.id
  subnetwork = google_compute_subnetwork.private[0].id

  min_master_version = var.kubernetes_version

  # We can't create a cluster with no node pool defined, but we want to only use
  # separately managed node pools. So we create the smallest possible default
  # node pool and immediately delete it.
  remove_default_node_pool = true
  initial_node_count       = 1

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }

  private_cluster_config {
    enable_private_nodes    = var.enable_private_cluster
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = "0.0.0.0/0"
      display_name = "All"
    }
  }

  network_policy {
    enabled  = true
    provider = "CALICO"
  }

  resource_labels = var.labels
}

# Node Pools
resource "google_container_node_pool" "main" {
  for_each = { for pool in var.node_pools : pool.name => pool }

  name       = each.value.name
  project    = var.project_id
  location   = var.region
  cluster    = google_container_cluster.main.name
  node_count = each.value.node_count

  autoscaling {
    min_node_count = each.value.min_nodes
    max_node_count = each.value.max_nodes
  }

  node_config {
    machine_type = each.value.machine_type
    disk_size_gb = each.value.disk_size
    disk_type    = "pd-ssd"

    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform"
    ]

    labels = each.value.labels

    metadata = {
      disable-legacy-endpoints = "true"
    }
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }
}

# Cloud SQL
resource "google_sql_database_instance" "main" {
  count = var.enable_database ? 1 : 0

  name             = "${var.cluster_name}-db"
  project          = var.project_id
  region           = var.region
  database_version = "POSTGRES_15"

  settings {
    tier              = var.database_tier
    disk_size         = var.database_disk_size
    disk_type         = "PD_SSD"
    availability_type = "ZONAL"

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.main.id
    }

    backup_configuration {
      enabled = true
    }

    user_labels = var.labels
  }

  deletion_protection = false
}

resource "google_sql_user" "main" {
  count = var.enable_database ? 1 : 0

  name     = "dbadmin"
  project  = var.project_id
  instance = google_sql_database_instance.main[0].name
  password = var.database_admin_password
}

# Outputs
output "cluster_id" { value = google_container_cluster.main.id }
output "cluster_endpoint" { value = google_container_cluster.main.endpoint }
output "cluster_ca_certificate" { 
  value     = google_container_cluster.main.master_auth[0].cluster_ca_certificate
  sensitive = true
}
output "network_id" { value = google_compute_network.main.id }
output "private_subnet_ids" { value = google_compute_subnetwork.private[*].id }
output "public_subnet_ids" { value = google_compute_subnetwork.public[*].id }
output "database_endpoint" { 
  value = var.enable_database ? google_sql_database_instance.main[0].private_ip_address : null 
}
output "database_port" { value = var.enable_database ? 5432 : null }
output "load_balancer_ip" { value = null }
