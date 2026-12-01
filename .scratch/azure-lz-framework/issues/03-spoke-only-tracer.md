# 03: Tracer bullet, spoke-only landing zone vending

Status: needs-info
Blocked by: 09

## What

From a hand-written platform contract, vend one landing zone against a minimal fixture hub in the test tenant, using `Azure/avm-ptn-alz-sub-vending/azure` 0.3.4.

## Needed from the user

- Azure region of the test tenant
- Whether landing zones use existing subscriptions or are created (needs billing-scope rights)
- Subscription IDs for the fixture hub and the landing zone, and an `az login` with rights on both

## Starting point

`layers/landing-zone` already takes the output of `azs render` and joins it with the platform contract. It creates nothing. This ticket adds sub-vending, and decides resource naming (`tenant.yaml` `name` is not passed to the layer yet).

## Done when

- [ ] `layers/landing-zone` plans and applies from rendered input
- [ ] The vended network is peered to the fixture hub and routes default egress to the contract's next hop
- [ ] With `canWriteToHub: false`, nothing is written to the hub. Confirm whether sub-vending can skip reverse peering
- [ ] A second apply shows no changes
- [ ] Destroy removes everything the layer created
- [ ] What the landing zone creates (subscription, network, subnets) reaches its workloads in their `landing_zone` input. Today they get only what its file says
