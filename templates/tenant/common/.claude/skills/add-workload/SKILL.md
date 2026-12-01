---
name: add-workload
description: Put Azure resources into a landing zone, from an existing blueprint or a new one written in this repository. Use when asked to add storage, a database, an application, an AI gateway or any other resource to a spoke or landing zone.
---

1. Run `azs blueprints`. If one of them fits, go to step 4.
2. Otherwise write a blueprint in `blueprints/<name>/`, starting from a copy of `.azureskies/blueprints/storage/`. It is ordinary Terraform. Declare the inputs it uses out of `tenant`, `platform_contract`, `landing_zone`, `workload` and `tags`. Every other variable is a setting: give it a type, a description, and a validation rule where only some values are allowed.
3. In its `blueprint.yaml`, list under `requires` the private DNS zones and the smallest network its resources need. Keep `implemented: false` until it creates resources and the user has agreed that the pipeline may apply it.
4. Add the workload under `workloads:` in `landing-zones/<name>.yaml`, with its `settings`.

Done when `azs validate` reports no errors and `azs runs` lists `workload/<landing zone>/<name>`. For a new blueprint, also try `azs plan --run <that ID> --offline`; it downloads the providers the Terraform names and may need an Azure sign-in. Tell the user if the run is still `skeleton`.
