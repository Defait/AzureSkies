# Echoes what the types kept. Terraform drops undeclared fields without saying so,
# and tests/test_engine_agreement.py compares this with what azs rendered.
output "inputs" {
  description = "The inputs as this layer received them."
  value = {
    tenant          = var.tenant
    access_contract = var.access_contract
    tags            = var.tags
  }
}
