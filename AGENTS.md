# Working in this repository

Read `CONTEXT.md` before naming anything, and `docs/adr/` before changing how components fit together. The spec is `.scratch/azure-lz-framework/spec.md`; tickets are in its `issues/` folder.

## Rules

- Do not run `apply`, `destroy`, `import` or state commands unless the user asks for that run. Static checks and mocked tests are always fine.
- No customer data in this repository: no real tenant, subscription or object IDs. Use placeholders.
- Compose upstream modules; do not copy or fork them. Pin registry modules to an exact version, git sources and GitHub Actions to a commit SHA.
- `azurerm` stays on 4.x until the upstream modules support 5.x.
- Framework code must work on Terraform and OpenTofu. Do not use a feature only one of them has.

## Checks

Run `python scripts/check.py` before calling a change done. Tests run without Azure access. A new module or blueprint needs tests in its `tests/` folder, and so does a layer once it creates resources; until then the render round-trip in `tests/test_engine_agreement.py` covers it.

## Changing configuration

After editing a tenant's YAML, run `python -m azs validate <tenant> --json` and fix every error. Each one names its file and field. Do not invent fields: the schemas reject them.

## Adding a blueprint

A new kind of resource is a new folder under `blueprints/`, never a field in a schema. Nothing in `azs/` changes: if you are editing `azs/` to add a resource, stop. Copy `blueprints/storage/`.

- `blueprint.yaml`: the folder's name, a description, `implemented`, and under `requires` the private DNS zones and the smallest network it needs.
- `backend.tf` with an empty `azurerm` backend, `versions.tf`, and ordinary Terraform.
- Declare the inputs it uses, out of `tenant`, `platform_contract`, `landing_zone`, `workload` and `tags`. `azs` writes only the ones declared.
- Every other variable is a setting. Give it a type, a description, and a validation rule where only some values are allowed. Keep settings flat: Terraform drops unknown keys inside an object without saying so.
- Tests in its `tests/` folder, and a workload in `examples/` that uses it. `tests/test_engine_agreement.py` fails without one.

A blueprint for one customer goes in that tenant repository's `blueprints/` instead. It cannot use `modules/` here.

## Adding a layer

A folder under `layers/` with a `layer.yaml`. Its `scope` says what it is applied to (the tenant, each landing zone or each access contract), and `azs` makes its runs from that. It gets the inputs it declares; `azs/inputs.py` lists what each scope can have. A tenant layer that reads a `platform/` file needs a schema of the layer's name in `schemas/`. Give it a run in `examples/`.

## Adding a field

- Platform contract: `schemas/platform-contract.schema.json` and `modules/platform-contract/variables.tf`.
- Landing zone, access contract or platform layer config: its schema and the layer's `variables.tf`.

Terraform drops fields a type does not declare, without saying so. Each layer's `inputs` output and `tests/test_engine_agreement.py` are what catch it, provided an example sets the field.

## Filling in a skeleton

A layer is a skeleton until `implemented: true` in its `layer.yaml`; a blueprint likewise in `blueprint.yaml`. Set it only when the layer creates its resources and has tests, because it is what lets pipelines apply it. A new resource type that holds data or that others depend on goes in `policy/protected-resources.yaml`.

## Engine differences found here

- In a `.tftest.hcl` run block, do not refer to a file-level variable (`merge(var.contract, {...})`). OpenTofu only exposes global variables and defaults there. Spell the value out.
