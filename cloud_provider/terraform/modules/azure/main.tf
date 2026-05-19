# SSM Platform - Azure Module
# Phase 3: Multi-Cloud Support

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

# Variables
variable "cluster_name" { type = string }
variable "location" { type = string }
variable "kubernetes_version" { type = string }
variable "vnet_cidr" { type = string }
variable "public_subnets" { type = list(string) }
variable "private_subnets" { type = list(string) }
variable "node_pools" { type = list(any) }
variable "enable_private_cluster" { type = bool }
variable "enable_database" { type = bool }
variable "database_sku" { type = string }
variable "database_storage_mb" { type = number }
variable "database_admin_username" { type = string }
variable "database_admin_password" { type = string }
variable "tags" { type = map(string) }

# Resource Group
resource "azurerm_resource_group" "main" {
  name     = "rg-${var.cluster_name}"
  location = var.location
  tags     = var.tags
}

# Virtual Network
resource "azurerm_virtual_network" "main" {
  name                = "vnet-${var.cluster_name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  address_space       = [var.vnet_cidr]
  tags                = var.tags
}

# Subnets
resource "azurerm_subnet" "public" {
  count                = length(var.public_subnets)
  name                 = "subnet-public-${count.index + 1}"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.public_subnets[count.index]]
}

resource "azurerm_subnet" "private" {
  count                = length(var.private_subnets)
  name                 = "subnet-private-${count.index + 1}"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.private_subnets[count.index]]
}

# AKS Cluster
resource "azurerm_kubernetes_cluster" "main" {
  name                = var.cluster_name
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  dns_prefix          = var.cluster_name
  kubernetes_version  = var.kubernetes_version

  default_node_pool {
    name                = "default"
    node_count          = var.node_pools[0].node_count
    vm_size             = var.node_pools[0].vm_size
    os_disk_size_gb     = var.node_pools[0].disk_size
    vnet_subnet_id      = azurerm_subnet.private[0].id
    enable_auto_scaling = true
    min_count           = var.node_pools[0].min_nodes
    max_count           = var.node_pools[0].max_nodes
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin    = "azure"
    network_policy    = "calico"
    load_balancer_sku = "standard"
  }

  private_cluster_enabled = var.enable_private_cluster

  tags = var.tags
}

# Additional Node Pools
resource "azurerm_kubernetes_cluster_node_pool" "additional" {
  for_each = { for idx, pool in var.node_pools : pool.name => pool if idx > 0 }

  name                  = substr(each.value.name, 0, 12)
  kubernetes_cluster_id = azurerm_kubernetes_cluster.main.id
  vm_size               = each.value.vm_size
  node_count            = each.value.node_count
  os_disk_size_gb       = each.value.disk_size
  vnet_subnet_id        = azurerm_subnet.private[0].id
  enable_auto_scaling   = true
  min_count             = each.value.min_nodes
  max_count             = each.value.max_nodes
  node_labels           = each.value.labels

  tags = var.tags
}

# PostgreSQL Flexible Server
resource "azurerm_postgresql_flexible_server" "main" {
  count = var.enable_database ? 1 : 0

  name                   = "${var.cluster_name}-db"
  resource_group_name    = azurerm_resource_group.main.name
  location               = azurerm_resource_group.main.location
  version                = "15"
  administrator_login    = var.database_admin_username
  administrator_password = var.database_admin_password
  storage_mb             = var.database_storage_mb
  sku_name               = var.database_sku

  tags = var.tags
}

# Outputs
output "cluster_id" { value = azurerm_kubernetes_cluster.main.id }
output "cluster_endpoint" { value = azurerm_kubernetes_cluster.main.fqdn }
output "cluster_ca_certificate" { 
  value     = azurerm_kubernetes_cluster.main.kube_config[0].cluster_ca_certificate
  sensitive = true
}
output "vnet_id" { value = azurerm_virtual_network.main.id }
output "private_subnet_ids" { value = azurerm_subnet.private[*].id }
output "public_subnet_ids" { value = azurerm_subnet.public[*].id }
output "database_endpoint" { 
  value = var.enable_database ? azurerm_postgresql_flexible_server.main[0].fqdn : null 
}
output "database_port" { value = var.enable_database ? 5432 : null }
output "load_balancer_ip" { value = null }
