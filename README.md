# AzureSkies

A framework that deploys Azure landing zones, and the AI workloads on them, from configuration. It is meant to build a whole hub-spoke platform or add spokes to one that already exists.

**Status: skeleton.** Every part of the design has its place and is wired together, but **no layer creates anything in Azure yet**. The [spec](.scratch/azure-lz-framework/spec.md) describes the design, and the [tickets](.scratch/azure-lz-framework/issues/) track what is built.

## Using it

Needs Python 3.11 or later. Install from a checkout, because `azs` reads the files beside it:

```powershell
python -m pip install -e .
```

Create a tenant repository, spoke-only or with `--mode full` for the whole platform:

```powershell
python -m azs init ../contoso-config --name contoso --region swedencentral
```

`validate` then lists what is still to fill in. Or try the examples:

```powershell
python -m azs validate examples/full
```

```powershell
python -m azs runs examples/full
```

| Command | Does |
|---|---|
| `init` | Creates a tenant repository: configuration, workflows and agent skills |
| `validate` | Checks every configuration file, and how they fit together |
| `runs` | Lists what has to be applied, in order |
| `render` | Writes each run's variable and state files to `<tenant>/build/` |
| `plan` | Plans one run and fails if it destroys a protected resource. `--offline` needs no sign-in |
| `apply` | Plans, checks and applies one run. Refuses skeleton layers |
| `check-plan` | Checks the JSON of a plan made elsewhere |

All take `--json`. They exit with 0 on success, 1 if something is wrong and 2 on bad usage. A file that fails its schema is not checked further, so fixing it can reveal more errors.

`validate` does not look at Azure. It knows only the ranges in your own files and in the contract's `reservedAddressSpaces`.

## A tenant repository

[`examples/spoke-only`](examples/spoke-only) and [`examples/full`](examples/full) are complete ones.

| File | Holds | Schema |
|---|---|---|
| `tenant.yaml` | Tenant ID, framework version, regions, state storage | [tenant](schemas/tenant.schema.json) |
| `platform/*.yaml` | Switches a platform layer on and configures it | [management](schemas/platform-management.schema.json), [connectivity](schemas/platform-connectivity.schema.json), [governance](schemas/platform-governance.schema.json) |
| `contracts/platform.yaml` | The [platform contract](CONTEXT.md) | [platform-contract](schemas/platform-contract.schema.json) |
| `landing-zones/<name>.yaml` | One landing zone each | [landing-zone](schemas/landing-zone.schema.json) |
| `ai/access-contracts/<name>.yaml` | One consumer's access to the AI gateway | [access-contract](schemas/access-contract.schema.json) |

## Layout of this repository

| Path | Holds |
|---|---|
| `azs/` | The command line tool |
| `layers/` | Terraform root modules. `layer.yaml` says how each fits with the others |
| `modules/` | Terraform modules the layers share |
| `blueprints/` | Workload types a landing zone can have, with upstream pins |
| `schemas/` | JSON Schema for each kind of file |
| `policy/` | What a plan may not destroy |
| `templates/tenant/` | What `init` copies |
| `.github/workflows/` | CI, and the workflows tenant repositories call |
| `examples/`, `tests/`, `scripts/` | Examples, Python tests, tooling |
| `docs/adr/`, `CONTEXT.md`, `.scratch/` | Decisions, vocabulary, spec and tickets |

## Checks

No Azure sign-in is needed. Needs the Python packages in `requirements.txt` and Terraform 1.13 or later ([pinned version](.terraform-version)).

```powershell
python scripts/check.py
```

The same checks on OpenTofu 1.13 or later ([pinned version](.opentofu-version)):

```powershell
python scripts/check.py --engine tofu
```

If the engine is installed but not found, open a new terminal or pass `--binary <path>`.

CI runs both, plus [tflint](.tflint.hcl) and checkov.
