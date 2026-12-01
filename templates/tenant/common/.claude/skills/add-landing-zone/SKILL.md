---
name: add-landing-zone
description: Add a landing zone to this tenant, whether an empty one or one for an application, an AI gateway or an agent spoke. Use when asked for a new spoke, subscription, workload environment or place to run agents.
---

1. Settle with the user: name, what will run in it, environment, region, management group, subscription (an existing ID, or a billing scope to create one) and the owner group's object ID.
2. Run `azs blueprints` to see what a landing zone can hold. For each workload, read its `blueprint.yaml` (in `.azureskies/blueprints/<name>/`, or `blueprints/<name>/` here) for the smallest network it accepts and the DNS zones it needs. If nothing fits, use the `add-workload` skill.
3. Choose an address space with room for all the workloads together, clear of every other landing zone, of `reservedAddressSpaces` in the contract and of hubs in `platform/connectivity.yaml`. Confirm it with the user, because those lists may miss ranges used elsewhere.
4. Write `landing-zones/<name>.yaml`, copying the shape of a neighbouring file or one in `.azureskies/examples/`. List the workloads under `workloads:`, or leave it out for an empty landing zone.

Done when `azs validate` reports no errors, `azs runs` lists `landing-zone/<name>` and a `workload/<name>/...` run for each workload, and you have told the user which of its runs are `skeleton`.
