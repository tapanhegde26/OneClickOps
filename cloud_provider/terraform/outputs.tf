# SSM Platform - Terraform Outputs
# Phase 3: Multi-Cloud Support
# Unified outputs from all providers

# Cluster Outputs
output "cluster_id" {
  description = "Kubernetes cluster ID"
  value = coalesce(
    try(module.aws[0].cluster_id, null),
    try(module.azure[0].cluster_id, null),
    try(module.gcp[0].cluster_id, null)
  )
}

output "cluster_name" {
  description = "Kubernetes cluster name"
  value = local.cluster_name
}

output "cluster_endpoint" {
  description = "Kubernetes API endpoint"
  value = coalesce(
    try(module.aws[0].cluster_endpoint, null),
    try(module.azure[0].cluster_endpoint, null),
    try(module.gcp[0].cluster_endpoint, null)
  )
}

output "cluster_ca_certificate" {
  description = "Cluster CA certificate"
  value = coalesce(
    try(module.aws[0].cluster_ca_certificate, null),
    try(module.azure[0].cluster_ca_certificate, null),
    try(module.gcp[0].cluster_ca_certificate, null)
  )
  sensitive = true
}

# Network Outputs
output "vpc_id" {
  description = "VPC/VNet ID"
  value = coalesce(
    try(module.aws[0].vpc_id, null),
    try(module.azure[0].vnet_id, null),
    try(module.gcp[0].network_id, null)
  )
}

output "private_subnet_ids" {
  description = "Private subnet IDs"
  value = coalesce(
    try(module.aws[0].private_subnet_ids, null),
    try(module.azure[0].private_subnet_ids, null),
    try(module.gcp[0].private_subnet_ids, null)
  )
}

output "public_subnet_ids" {
  description = "Public subnet IDs"
  value = coalesce(
    try(module.aws[0].public_subnet_ids, null),
    try(module.azure[0].public_subnet_ids, null),
    try(module.gcp[0].public_subnet_ids, null)
  )
}

# Database Outputs
output "database_endpoint" {
  description = "Database endpoint"
  value = coalesce(
    try(module.aws[0].database_endpoint, null),
    try(module.azure[0].database_endpoint, null),
    try(module.gcp[0].database_endpoint, null)
  )
}

output "database_port" {
  description = "Database port"
  value = coalesce(
    try(module.aws[0].database_port, null),
    try(module.azure[0].database_port, null),
    try(module.gcp[0].database_port, null)
  )
}

# Load Balancer
output "load_balancer_dns" {
  description = "Load balancer DNS name"
  value = coalesce(
    try(module.aws[0].load_balancer_dns, null),
    try(module.azure[0].load_balancer_ip, null),
    try(module.gcp[0].load_balancer_ip, null)
  )
}

# Provider Info
output "cloud_provider" {
  description = "Cloud provider used"
  value       = var.cloud_provider
}

output "region" {
  description = "Deployment region"
  value       = var.region
}

# Kubeconfig command
output "kubeconfig_command" {
  description = "Command to configure kubectl"
  value = var.cloud_provider == "aws" ? "aws eks update-kubeconfig --name ${local.cluster_name} --region ${var.region}" : (
    var.cloud_provider == "azure" ? "az aks get-credentials --resource-group rg-${local.cluster_name} --name ${local.cluster_name}" : (
      var.cloud_provider == "gcp" ? "gcloud container clusters get-credentials ${local.cluster_name} --region ${var.region}" : ""
    )
  )
}
