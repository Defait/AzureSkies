# platform-contract

Takes a [platform contract](../../CONTEXT.md) and returns the facts one landing zone needs. It creates nothing and needs no provider or Azure access.

Layers use this instead of reading the contract themselves, so a contract built by our platform layers and one written by hand behave the same.

```hcl
module "platform" {
  source = "../../modules/platform-contract"

  contract                   = var.platform_contract # written by azs render
  region                     = "swedencentral"
  management_group           = "corp"
  required_private_dns_zones = ["privatelink.openai.azure.com"]
}
```

The module fails the plan when the contract is malformed, or does not cover the region, management group or DNS zones asked for.

It does **not** check that anything in the contract exists in Azure, and it ignores unknown fields. `azs validate` rejects those, using [the schema](../../schemas/platform-contract.schema.json). A new field goes in both places; [a test](../../tests/test_engine_agreement.py) fails if they differ.
