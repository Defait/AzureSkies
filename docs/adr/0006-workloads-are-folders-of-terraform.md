# Workloads are folders of Terraform that the tool runs without knowing them

Status: accepted (2026-12-01)

A new kind of resource is added as a blueprint: a folder of ordinary Terraform, kept in the framework for every tenant or in a tenant repository for that tenant alone. A landing zone file lists its workloads, each naming a blueprint and giving its settings. `azs` finds layers by their scope and blueprints by their folder, reads the variables each one declares, and gives it the inputs it asks for. A blueprint's remaining variables are its settings. Nothing in `azs` names a layer or a blueprint, and no list of fields is kept beside the code.

This replaces the first design, in which a landing zone had exactly one blueprint, a blueprint could only point at an upstream repository, and each field was declared three times: in a schema, in a Python list and in a Terraform type. Adding a resource meant editing the framework's core, and a layer the tool did not name was silently never run. [ADR 0005](0005-thin-renderer-not-terragrunt.md) justified a thin tool by a layer order that is small and fixed. That still holds for the platform, but not for what goes into a landing zone.

## Considered options

- **A YAML field for each resource type:** everything stays configuration, but every Azure resource is modelled a second time and the core grows with each one.
- **Terragrunt:** arbitrary units with dependencies between them, but not the checks before plan, the contracts, or the translation into upstream inputs. Workloads here depend only on their landing zone and on the order they are listed in, so the order stays a rule and needs no dependency language.
- **A settings schema beside each blueprint:** stricter and earlier checks, at the price of declaring every setting twice. It can be added later as an option.

## Consequences

- `azs` reads variable declarations from the Terraform text instead of parsing it. It checks the names of settings and which ones are required. Types and allowed values are checked by the engine, at plan.
- Terraform drops unknown keys inside an object-typed variable without saying so, so settings are best kept flat.
- A tenant's own blueprint cannot use the framework's shared modules.
- A tenant repository now holds code as well as configuration. Terraform in its `blueprints/` runs with the plan identity when a pull request is planned, and with the apply identity once an apply is approved, so a change there needs a code review.
- A workload receives what is known from configuration. What its landing zone creates, such as subnets, reaches it only once landing zones publish a contract (ticket 03).
- Requirements add up across a landing zone's workloads: address space is summed and DNS zones are merged.
