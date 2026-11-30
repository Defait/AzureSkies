---
name: add-landing-zone
description: Add a landing zone to this tenant, whether a plain application one, an AI gateway or an agent spoke. Use when asked for a new spoke, subscription, workload environment or place to run agents.
---

1. Settle with the user: name, blueprint, environment, region, management group, subscription (an existing ID, or a billing scope to create one) and the owner group's object ID.
2. Read `.azureskies/blueprints/<blueprint>/blueprint.yaml` for the smallest network it accepts and the DNS zones it needs.
3. Choose an address space at least that large, clear of every other landing zone, of `reservedAddressSpaces` in the contract and of hubs in `platform/connectivity.yaml`. Confirm it with the user, because those lists may miss ranges used elsewhere.
4. Write `landing-zones/<name>.yaml`, copying the shape of a neighbouring file or one in `.azureskies/examples/`.

Done when `azs validate` reports no errors, `azs runs` lists `landing-zone/<name>`, and you have told the user which of its runs are `skeleton`.
