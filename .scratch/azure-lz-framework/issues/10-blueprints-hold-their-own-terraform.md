# 10: Blueprints hold their own Terraform, and landing zones list workloads

Status: resolved
Blocked by: 09

## What

Asked for by the user on 2026-12-01. Adding a resource to the scaffolding meant editing a schema, a list in `azs/render.py`, a layer's types and its code, and a resource for one application could not be added at all. The user's words: "This doesn't scale at all."

Decision: [ADR 0006](../../../docs/adr/0006-workloads-are-folders-of-terraform.md).

## Done when

- [x] A blueprint can hold its own Terraform, in the framework or in a tenant repository
- [x] A landing zone lists any number of workloads, each with settings
- [x] Settings are declared once, as the blueprint's variables, and `azs validate` checks their names and which are required
- [x] `azs` runs layers by their scope and gives each folder of Terraform the inputs it declares; it names no layer or blueprint
- [x] A layer that would never run, or a variable `azs` cannot fill, is an error rather than being ignored
- [x] `azs blueprints` lists what a landing zone can hold
- [x] The tenant template explains blueprints and has a skill for adding a workload

## Comments

2026-12-01

- Verified on Terraform 1.17.2: `scripts/check.py` passes, and the tests plan a framework blueprint and a tenant's own, and apply the tenant's own with local state. The same passes on OpenTofu 1.7.2 in a scratch copy with `required_version` lowered; OpenTofu 1.13 is still unverified.
- Not run: any GitHub workflow, tflint, checkov, and anything that signs in to Azure.
- A tenant repository now holds Terraform that its pipeline runs. The plan workflow runs it on every pull request with the plan identity.
- `storage` is a skeleton with invented settings. It shows the shape; it creates nothing.
- Not done: what a landing zone creates does not reach its workloads (added to ticket 03), upstream blueprints take no settings (added to ticket 06), and a tenant's own blueprint cannot use the framework's `modules/`.
- No blueprint with an Azure provider has been planned, so whether `azs plan --offline` then needs a sign-in is unknown.
- `corp-app` was removed: a landing zone with no workloads takes its place. The smallest landing zone network stays /28.
- Run IDs changed: `workload/<landing zone>/<workload>`, with `/<stack>` after it for an upstream blueprint.
