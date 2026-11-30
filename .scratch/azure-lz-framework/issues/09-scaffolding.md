# 09: Scaffolding for the whole design

Status: resolved
Blocked by: 02

## What

Asked for by the user on 2026-11-30, ahead of the first deployment: every layer and blueprint in the spec has its place and is wired end to end, and none creates resources.

## Done when

- [x] Every layer is registered, has a Terraform root and typed inputs, and rendered input reaches it intact
- [x] `azs runs` lists a tenant's runs in dependency order
- [x] AI gateway and agent spoke blueprints state their requirements and upstream pins
- [x] `azs init` creates a spoke-only or full tenant repository whose validation errors are its to-do list
- [x] A plan that destroys a protected resource fails
- [x] Tenant repositories have plan and apply workflows, agent instructions and skills

## Comments

2026-11-30

- Verified on Terraform 1.17.2. The same tests pass on OpenTofu 1.7.2 in a scratch copy with `required_version` lowered; OpenTofu 1.13 is still unverified.
- Not run: any GitHub workflow, tflint, checkov, and anything that signs in to Azure, including whether the generated `backend.tfbackend` is accepted.
- The apply workflow's shell was tested with stand-ins for `jq` and `python`.
- The guard was tested against real plan output using `terraform_data`, not against Azure resource types.
- CI skips checkov rule CKV_GHA_7; the reason is beside it in the workflow.
- The platform and access contract configuration schemas are minimal first drafts. Tickets 05 to 07 will extend them when they map onto upstream inputs.
