# Creates nothing yet. Subscription vending is added by ticket 03.

module "platform" {
  source = "../../modules/platform-contract"

  contract                   = var.platform_contract
  region                     = var.landing_zone.region
  management_group           = var.landing_zone.managementGroup
  required_private_dns_zones = var.required_private_dns_zones
}
