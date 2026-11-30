locals {
  # A zone listed in zoneIds wins; otherwise it is assumed to be in the shared
  # resource group. null means the contract gives no way to find it.
  private_dns_zone_ids = {
    for name in var.required_private_dns_zones : name => try(
      var.contract.privateDns.zoneIds[name],
      "${var.contract.privateDns.resourceGroupId}/providers/Microsoft.Network/privateDnsZones/${name}",
      null,
    )
  }

  unresolved_private_dns_zones = [for name, id in local.private_dns_zone_ids : name if id == null]
}

output "tenant_id" {
  description = "Entra tenant ID."
  value       = var.contract.tenantId
}

output "management_group_id" {
  description = "Resource ID of the landing zone's management group."
  value       = try(var.contract.managementGroups[var.management_group], null)

  precondition {
    condition     = contains(keys(var.contract.managementGroups), var.management_group)
    error_message = "Management group \"${var.management_group}\" is not in contract.managementGroups. Known: ${join(", ", keys(var.contract.managementGroups))}."
  }
}

output "hub" {
  description = "Connectivity hub facts for the landing zone's region."
  value = try({
    vnet_id            = var.contract.regions[var.region].hubVnetId
    egress_next_hop_ip = var.contract.regions[var.region].egressNextHopIp
    dns_servers        = var.contract.regions[var.region].dnsServers
  }, null)

  precondition {
    condition     = contains(keys(var.contract.regions), var.region)
    error_message = "Region \"${var.region}\" is not in contract.regions. Known: ${join(", ", keys(var.contract.regions))}."
  }
}

output "private_dns_zone_ids" {
  description = "Zone name to resource ID, for every required zone. Existence is not checked."
  value       = local.private_dns_zone_ids

  precondition {
    condition     = length(local.unresolved_private_dns_zones) == 0
    error_message = "No source for private DNS zones: ${join(", ", local.unresolved_private_dns_zones)}. Set contract.privateDns.resourceGroupId or list them in zoneIds."
  }
}

output "dns_records_created_by" {
  description = "policy: Azure Policy creates DNS records for private endpoints. deployment: the workload must."
  value       = var.contract.privateDns.recordsCreatedBy
}

output "log_analytics_workspace_id" {
  description = "Central Log Analytics workspace."
  value       = var.contract.logAnalyticsWorkspaceId
}

output "can_write_to_hub" {
  description = "false: changes to the platform are raised as platform team requests."
  value       = var.contract.permissions.canWriteToHub
}
