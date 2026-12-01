output "resolved" {
  description = "What this workload was asked for."
  value = {
    landing_zone = var.landing_zone.name
    log_sink     = var.platform_contract.logAnalyticsWorkspaceId
    plan_sku     = var.plan_sku
    always_on    = var.always_on
    tags         = var.tags
  }
}
