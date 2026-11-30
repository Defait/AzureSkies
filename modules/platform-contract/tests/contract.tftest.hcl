# A run that needs a different contract spells it out in full. Reusing the
# file-level value, as in merge(var.contract, {...}), works on Terraform but not
# on OpenTofu.

variables {
  contract = {
    apiVersion       = "azureskies/v1"
    kind             = "PlatformContract"
    tenantId         = "00000000-0000-0000-0000-000000000000"
    managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
    regions = {
      swedencentral = {
        hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
        egressNextHopIp = "10.0.0.4"
        dnsServers      = ["10.0.0.4"]
      }
    }
    privateDns = {
      recordsCreatedBy = "policy"
      resourceGroupId  = "/subscriptions/sub-hub/resourceGroups/rg-dns"
    }
    logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
  }

  region                     = "swedencentral"
  management_group           = "corp"
  required_private_dns_zones = ["privatelink.openai.azure.com", "privatelink.vaultcore.azure.net"]
}

run "resolves_the_facts_for_one_region" {
  command = plan

  assert {
    condition     = output.management_group_id == "/providers/Microsoft.Management/managementGroups/contoso-corp"
    error_message = "Wrong management group."
  }

  assert {
    condition     = output.hub.egress_next_hop_ip == "10.0.0.4" && endswith(output.hub.vnet_id, "/virtualNetworks/vnet-hub")
    error_message = "Wrong hub facts."
  }

  assert {
    condition     = output.private_dns_zone_ids["privatelink.openai.azure.com"] == "/subscriptions/sub-hub/resourceGroups/rg-dns/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
    error_message = "Zone ID not built from the shared resource group."
  }

  assert {
    condition     = length(output.private_dns_zone_ids) == 2
    error_message = "Expected one ID per required zone."
  }
}

run "does_not_write_to_the_hub_unless_granted" {
  command = plan

  assert {
    condition     = output.can_write_to_hub == false
    error_message = "A contract without permissions must not allow writing to the hub."
  }
}

run "fails_on_an_unknown_region" {
  command = plan

  variables {
    region = "uksouth"
  }

  expect_failures = [output.hub]
}

run "fails_on_an_unknown_management_group" {
  command = plan

  variables {
    management_group = "online"
  }

  expect_failures = [output.management_group_id]
}

run "listed_zone_wins_over_the_resource_group" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns = {
        recordsCreatedBy = "policy"
        resourceGroupId  = "/subscriptions/sub-hub/resourceGroups/rg-dns"
        zoneIds = {
          "privatelink.openai.azure.com" = "/subscriptions/sub-other/resourceGroups/rg-ai-dns/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
        }
      }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  assert {
    condition     = startswith(output.private_dns_zone_ids["privatelink.openai.azure.com"], "/subscriptions/sub-other/")
    error_message = "The listed zone ID was ignored."
  }

  assert {
    condition     = startswith(output.private_dns_zone_ids["privatelink.vaultcore.azure.net"], "/subscriptions/sub-hub/")
    error_message = "An unlisted zone should come from the shared resource group."
  }
}

run "fails_when_a_zone_has_no_source" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns              = { recordsCreatedBy = "deployment" }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [output.private_dns_zone_ids]
}

run "rejects_another_kind_of_document" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "LandingZone"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns              = { recordsCreatedBy = "policy", resourceGroupId = "/subscriptions/sub-hub/resourceGroups/rg-dns" }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [var.contract]
}

run "rejects_a_hub_that_is_not_a_virtual_network" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns              = { recordsCreatedBy = "policy", resourceGroupId = "/subscriptions/sub-hub/resourceGroups/rg-dns" }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [var.contract]
}

run "rejects_a_next_hop_that_is_not_ipv4" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.400"
        }
      }
      privateDns              = { recordsCreatedBy = "policy", resourceGroupId = "/subscriptions/sub-hub/resourceGroups/rg-dns" }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [var.contract]
}

run "rejects_an_unknown_dns_record_mode" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns              = { recordsCreatedBy = "manual", resourceGroupId = "/subscriptions/sub-hub/resourceGroups/rg-dns" }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [var.contract]
}

run "rejects_a_zone_id_filed_under_another_zone" {
  command = plan

  variables {
    contract = {
      apiVersion       = "azureskies/v1"
      kind             = "PlatformContract"
      tenantId         = "00000000-0000-0000-0000-000000000000"
      managementGroups = { corp = "/providers/Microsoft.Management/managementGroups/contoso-corp" }
      regions = {
        swedencentral = {
          hubVnetId       = "/subscriptions/sub-hub/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
          egressNextHopIp = "10.0.0.4"
        }
      }
      privateDns = {
        recordsCreatedBy = "policy"
        resourceGroupId  = "/subscriptions/sub-hub/resourceGroups/rg-dns"
        zoneIds = {
          "privatelink.openai.azure.com" = "/subscriptions/sub-hub/resourceGroups/rg-dns/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
        }
      }
      logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
    }
  }

  expect_failures = [var.contract]
}
