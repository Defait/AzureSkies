variables {
  landing_zone = {
    name        = "orders-prod"
    environment = "prod"
    region      = "swedencentral"
  }
  workload = { name = "storage", blueprint = "storage" }
}

run "defaults_to_zone_redundant" {
  command = plan

  assert {
    condition     = output.resolved.replication == "ZRS" && length(output.resolved.containers) == 0
    error_message = "Wrong defaults."
  }
}

run "takes_its_settings" {
  command = plan

  variables {
    replication = "GRS"
    containers  = ["invoices", "exports"]
  }

  assert {
    condition     = output.resolved.replication == "GRS" && contains(output.resolved.containers, "invoices")
    error_message = "Settings did not arrive."
  }
}

run "rejects_an_unknown_replication" {
  command = plan

  variables {
    replication = "triple"
  }

  expect_failures = [var.replication]
}
