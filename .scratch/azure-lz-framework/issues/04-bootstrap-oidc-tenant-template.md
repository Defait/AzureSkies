# 04: Bootstrap, OIDC, reusable workflows and tenant repository template

Status: needs-info
Blocked by: 03

## What

State storage, separate plan and apply identities federated to GitHub, reusable workflows, and the template a new tenant repository starts from.

## Starting point

Ticket 09 built the tenant template (`azs init`), the reusable plan and apply workflows, the destroy guard and a `layers/bootstrap` skeleton. This ticket creates the Azure resources and identities, applies runs in order on merge, makes apply use the reviewed plan, and runs the workflows for real.

## Needed from the user

- Do tenant repositories live in the customer's GitHub organisation or ours? This decides whether the framework can stay private.

## Done when

- [ ] A fresh tenant can be bootstrapped from documented steps
- [ ] A pull request in a tenant repository validates and plans with no stored secrets
- [ ] Apply runs only after approval on a GitHub Environment, with a different identity from plan
- [ ] A plan that deletes or replaces a protected resource fails
- [ ] The runner story for private-only endpoints is decided and written down
