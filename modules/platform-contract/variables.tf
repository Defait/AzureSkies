# Attribute names are camelCase so that a YAML contract can be passed through
# yamldecode unchanged. Terraform silently drops attributes it does not know, so
# rejecting unknown fields is the job of the JSON Schema, not of this type.
variable "contract" {
  description = "A parsed platform contract. See README.md."
  nullable    = false

  type = object({
    apiVersion       = string
    kind             = string
    tenantId         = string
    managementGroups = map(string)
    regions = map(object({
      hubVnetId       = string
      egressNextHopIp = string
      dnsServers      = optional(list(string), [])
    }))
    privateDns = object({
      recordsCreatedBy = string
      resourceGroupId  = optional(string)
      zoneIds          = optional(map(string), {})
    })
    logAnalyticsWorkspaceId = string
    reservedAddressSpaces   = optional(list(string), [])
    permissions = optional(object({
      canWriteToHub = optional(bool, false)
    }), {})
  })

  validation {
    condition     = var.contract.apiVersion == "azureskies/v1" && var.contract.kind == "PlatformContract"
    error_message = "The contract must have apiVersion \"azureskies/v1\" and kind \"PlatformContract\"."
  }

  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$", var.contract.tenantId))
    error_message = "contract.tenantId must be a GUID."
  }

  validation {
    condition = alltrue([
      for id in values(var.contract.managementGroups) :
      can(regex("(?i)^/providers/Microsoft\\.Management/managementGroups/[^/]+$", id))
    ])
    error_message = "Every contract.managementGroups value must be a management group resource ID."
  }

  validation {
    condition     = length(var.contract.regions) > 0
    error_message = "contract.regions must name at least one region."
  }

  validation {
    condition = alltrue([
      for region in values(var.contract.regions) :
      can(regex("(?i)^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\\.Network/virtualNetworks/[^/]+$", region.hubVnetId))
    ])
    error_message = "Every contract.regions[*].hubVnetId must be a virtual network resource ID."
  }

  validation {
    condition = alltrue([
      for ip in flatten([for region in values(var.contract.regions) : concat([region.egressNextHopIp], region.dnsServers)]) :
      can(regex("^[0-9]{1,3}(\\.[0-9]{1,3}){3}$", ip)) && can(cidrhost("${ip}/32", 0))
    ])
    error_message = "Every egressNextHopIp and dnsServers entry must be an IPv4 address."
  }

  validation {
    condition     = contains(["policy", "deployment"], var.contract.privateDns.recordsCreatedBy)
    error_message = "contract.privateDns.recordsCreatedBy must be \"policy\" or \"deployment\"."
  }

  validation {
    condition = (
      var.contract.privateDns.resourceGroupId == null ||
      can(regex("(?i)^/subscriptions/[^/]+/resourceGroups/[^/]+$", var.contract.privateDns.resourceGroupId))
    )
    error_message = "contract.privateDns.resourceGroupId must be a resource group resource ID."
  }

  validation {
    condition = alltrue([
      for name, id in var.contract.privateDns.zoneIds :
      can(regex("(?i)^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\\.Network/privateDnsZones/[^/]+$", id))
      && lower(element(reverse(split("/", id)), 0)) == lower(name)
    ])
    error_message = "Every contract.privateDns.zoneIds entry must be keyed by zone name and hold the resource ID of that zone."
  }

  validation {
    condition     = can(regex("(?i)^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\\.OperationalInsights/workspaces/[^/]+$", var.contract.logAnalyticsWorkspaceId))
    error_message = "contract.logAnalyticsWorkspaceId must be a Log Analytics workspace resource ID."
  }

  validation {
    condition     = alltrue([for cidr in var.contract.reservedAddressSpaces : can(cidrhost(cidr, 0))])
    error_message = "Every contract.reservedAddressSpaces entry must be an address range in CIDR form."
  }
}

variable "region" {
  description = "Azure region of the landing zone. Must be a key of contract.regions."
  type        = string
  nullable    = false
}

variable "management_group" {
  description = "Where the landing zone is placed. Must be a key of contract.managementGroups."
  type        = string
  nullable    = false
}

variable "required_private_dns_zones" {
  description = "Private DNS zone names the workload needs, for example privatelink.openai.azure.com."
  type        = set(string)
  default     = []
  nullable    = false
}
