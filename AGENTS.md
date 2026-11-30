# Working in this repository

Read `CONTEXT.md` before naming anything, and `docs/adr/` before changing how components fit together. The spec is `.scratch/azure-lz-framework/spec.md`; tickets are in its `issues/` folder.

## Rules

- Do not run `apply`, `destroy`, `import` or state commands unless the user asks for that run. Static checks and mocked tests are always fine.
- No customer data in this repository: no real tenant, subscription or object IDs. Use placeholders.
- Compose upstream modules; do not copy or fork them. Pin registry modules to an exact version, git sources and GitHub Actions to a commit SHA.
- `azurerm` stays on 4.x until the upstream modules support 5.x.
- Framework code must work on Terraform and OpenTofu. Do not use a feature only one of them has.

## Checks

Run `python scripts/check.py` before calling a change done. Tests run without Azure access. A new module needs tests in its `tests/` folder, and so does a layer once it creates resources; until then the render round-trip in `tests/test_engine_agreement.py` covers it.

## Changing configuration

After editing a tenant's YAML, run `python -m azs validate <tenant> --json` and fix every error. Each one names its file and field. Do not invent fields: the schemas reject them.

## Adding a field

- Platform contract: `schemas/platform-contract.schema.json` and `modules/platform-contract/variables.tf`.
- Landing zone or access contract: its schema, the field list in `azs/render.py` and the layer's `variables.tf`.
- Platform layer config: its schema and the layer's `variables.tf`.

Terraform drops fields a type does not declare, without saying so. Each layer's `inputs` output and `tests/test_engine_agreement.py` are what catch it.

## Filling in a skeleton

A layer is a skeleton until `implemented: true` in its `layer.yaml`; a blueprint's workload likewise in `blueprint.yaml`. Set it only when the layer creates its resources and has tests, because it is what lets pipelines apply it. A new resource type that holds data or that others depend on goes in `policy/protected-resources.yaml`.

## Engine differences found here

- In a `.tftest.hcl` run block, do not refer to a file-level variable (`merge(var.contract, {...})`). OpenTofu only exposes global variables and defaults there. Spell the value out.
