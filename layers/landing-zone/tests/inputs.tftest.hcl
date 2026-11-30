variables {
  platform_contract = {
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
    }
    logAnalyticsWorkspaceId = "/subscriptions/sub-mgmt/resourceGroups/rg-mgmt/providers/Microsoft.OperationalInsights/workspaces/law"
  }

  landing_zone = {
    name            = "orders-prod"
    environment     = "prod"
    region          = "swedencentral"
    managementGroup = "corp"
    subscription    = { existingId = "00000000-0000-0000-0000-000000000101" }
    network         = { addressSpace = "10.20.0.0/24" }
    owners          = ["00000000-0000-0000-0000-000000000201"]
  }
}

run "joins_the_landing_zone_with_the_platform" {
  command = plan

  assert {
    condition     = endswith(output.resolved.management_group_id, "/contoso-corp")
    error_message = "Wrong management group."
  }

  assert {
    condition     = output.resolved.hub.egress_next_hop_ip == "10.0.0.4"
    error_message = "Wrong hub facts."
  }

  assert {
    condition     = output.resolved.can_write_to_hub == false
    error_message = "Hub writes must be off unless the contract grants them."
  }
}

run "rejects_a_subscription_with_no_choice" {
  command = plan

  variables {
    landing_zone = {
      name            = "orders-prod"
      environment     = "prod"
      region          = "swedencentral"
      managementGroup = "corp"
      subscription    = {}
      network         = { addressSpace = "10.20.0.0/24" }
      owners          = ["00000000-0000-0000-0000-000000000201"]
    }
  }

  expect_failures = [var.landing_zone]
}

run "rejects_a_subscription_with_both_choices" {
  command = plan

  variables {
    landing_zone = {
      name            = "orders-prod"
      environment     = "prod"
      region          = "swedencentral"
      managementGroup = "corp"
      subscription = {
        existingId = "00000000-0000-0000-0000-000000000101"
        create     = { billingScope = "/providers/Microsoft.Billing/billingAccounts/x" }
      }
      network = { addressSpace = "10.20.0.0/24" }
      owners  = ["00000000-0000-0000-0000-000000000201"]
    }
  }

  expect_failures = [var.landing_zone]
}
