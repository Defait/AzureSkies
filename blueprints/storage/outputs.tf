output "resolved" {
  description = "What this workload was asked for."
  value = {
    landing_zone = var.landing_zone.name
    region       = var.landing_zone.region
    workload     = var.workload.name
    replication  = var.replication
    containers   = var.containers
    tags         = var.tags
  }
}
