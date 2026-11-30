# 07: `agent-spoke` blueprint and access contracts

Status: needs-triage
Blocked by: 06

## What

An agent spoke from `Azure/agent-landing-zone` v7.5.23 (`infra/terraform`), connected to the AI gateway through an access contract.

## Starting point

The blueprint's requirements and pin, the access contract schema and a `layers/access-contract` skeleton exist.

## Before starting

Spike: can its Terraform run without `azd`? Which of its 200-plus variables and post-provision scripts do we have to reproduce? If the answer is too costly, compare `Azure/avm-ptn-aiml-landing-zone` (pre-1.0, absent from the OpenTofu registry) and bring the choice back to the user.

## Done when

- [ ] An agent spoke deploys into a vended landing zone with no direct model deployments
- [ ] An access contract grants it the gateway, wiring endpoint, connection or key, DNS and RBAC
- [ ] An agent in the spoke reaches a model only through the gateway
- [ ] Post-provision steps run as explicit pipeline steps
