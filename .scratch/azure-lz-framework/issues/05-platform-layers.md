# 05: Platform layers that publish the platform contract

Status: needs-triage
Blocked by: 04

## What

`platform-management`, `platform-connectivity` and `platform-governance` on the Azure Verified Modules pinned in the spec, publishing the same contract slice 03 consumed by hand.

## Starting point

The three layers exist as skeletons with their configuration schemas. Their `publishes` lists in `layer.yaml` say what each contributes to the contract. The step that assembles `contracts/platform.yaml` from their outputs is not built.

## Before starting

- Try Azure Catalyst and record whether it changes what we build here
- Settle the apply order between the three layers, following the ALZ accelerator
- Check whether `avm-ptn-alz` under OpenTofu is affected by its out-of-step `terraform.tofu`

## Done when

- [ ] A test-tenant platform deploys under a dedicated test management group
- [ ] The published contract passes `azs validate`
- [ ] Slice 03's landing zone deploys unchanged against the published contract
- [ ] Policy exemptions a blueprint requires are applied from its manifest
