# A thin rendering tool rather than Terragrunt

Status: accepted (2026-11-30)

A small Python tool (`azs`) validates tenant YAML and turns it, with the contracts, into each layer's variable files; plain Terraform does the rest. The main work is translating one configuration model into the very different inputs of several upstream components, which Terragrunt would not do for us, and the layer order is small and fixed. Terraform Stacks is ruled out because it needs HCP Terraform or Terraform Enterprise.

## Consequences

We maintain ordering and source fetching ourselves. Revisit if the number of layers or cross-layer dependencies grows enough that we are rebuilding Terragrunt.

Revisited on 2026-12-01: workloads are not a fixed list. [ADR 0006](0006-workloads-are-folders-of-terraform.md) keeps the tool and makes it run them without knowing them.
