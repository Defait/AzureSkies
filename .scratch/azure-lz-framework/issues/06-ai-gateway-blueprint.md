# 06: `ai-gateway` blueprint

Status: needs-info
Blocked by: 05

## What

Run `Azure/terraform-ai-gateway-landing-zone` v1.0.3 (`31ab0fa5635b5ec87098e7809082ab6af8be0328`) in `alz_spoke` mode from rendered input, and publish a gateway contract.

## Starting point

The blueprint's requirements and pin exist, and `azs runs` lists its stacks. Fetching the source, rendering the stacks' variables and the gateway contract are not built.

## Needed from the user

- Test region and the model quota available there
- A spend limit for the test environment

## Done when

- [ ] Blueprint manifest declares address space, DNS zones, region list and policy exemptions
- [ ] A landing zone can give the gateway settings. An upstream blueprint takes none today
- [ ] The gateway deploys into a vended landing zone and a model call succeeds through it
- [ ] How upstream's own `bootstrap` stack and backend fit ours is decided
- [ ] Checked whether issue 184 of the Bicep accelerator (JWT identity not bound to subscription ownership) applies to this Terraform, with the result written down
- [ ] Gaps against the Bicep accelerator are listed in the blueprint's README
- [ ] Deploy and destroy time and daily idle cost are recorded
