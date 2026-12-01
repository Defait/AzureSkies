# Blueprints of your own

A blueprint is one type of workload a landing zone can hold. `azs blueprints` lists the ones the framework ships. Add one here when this tenant needs resources that none of them covers.

One folder per blueprint, named after it:

| File | Holds |
|---|---|
| `blueprint.yaml` | Its name and description, `implemented`, and what it requires from the platform |
| `backend.tf` | An empty `azurerm` backend block. `azs` supplies the state settings |
| other `.tf` files | Ordinary Terraform |

`azs` gives the Terraform each of these variables that it declares: `tenant`, `platform_contract`, `landing_zone`, `workload` and `tags`. Every other variable is a setting, set under `settings:` where a landing zone lists the workload.

`.azureskies/blueprints/storage/` is one to copy.

Terraform here runs with this repository's Azure identities: the plan identity on every pull request, the apply identity once an apply is approved. Review a change to it as code.
