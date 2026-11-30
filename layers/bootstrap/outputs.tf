# Echoes what the types kept. Terraform drops undeclared fields without saying so,
# and tests/test_engine_agreement.py compares this with what azs rendered.
output "inputs" {
  description = "The inputs as this layer received them."
  value = {
    tenant = var.tenant
    state  = var.state
    tags   = var.tags
  }
}
