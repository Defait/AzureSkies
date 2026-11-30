output "resolved" {
  description = "The configuration joined with the platform facts it selects."
  value = {
    landing_zone         = var.landing_zone
    tags                 = var.tags
    tenant_id            = module.platform.tenant_id
    management_group_id  = module.platform.management_group_id
    hub                  = module.platform.hub
    private_dns_zone_ids = module.platform.private_dns_zone_ids
    dns_records_by       = module.platform.dns_records_created_by
    log_analytics_id     = module.platform.log_analytics_workspace_id
    can_write_to_hub     = module.platform.can_write_to_hub
  }
}

# Echoes what the types kept. Terraform drops undeclared fields without saying so,
# and tests/test_engine_agreement.py compares this with what azs rendered.
output "inputs" {
  description = "The inputs as this layer received them."
  value = {
    platform_contract          = var.platform_contract
    landing_zone               = var.landing_zone
    required_private_dns_zones = var.required_private_dns_zones
    tags                       = var.tags
  }
}
