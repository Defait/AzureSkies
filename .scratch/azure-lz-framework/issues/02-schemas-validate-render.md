# 02: Configuration schemas, `azs validate` and `azs render`

Status: resolved
Blocked by: 01

## What

JSON Schemas for `Tenant`, `PlatformContract` and `LandingZone`, and the first two `azs` commands. Starts with the `corp-app` blueprint only.

## Done when

- [x] Every kind has a schema, and example files in `examples/` pass it
- [x] `azs validate` rejects unknown fields, overlapping address spaces and unmet blueprint requirements, with the file and field named
- [x] `azs render` writes `tfvars.json` for a `corp-app` landing zone from tenant YAML plus a platform contract
- [x] The `PlatformContract` schema and `modules/platform-contract` agree, proven by a test that feeds one rendered fixture to both
- [x] Both commands support `--json`

## Comments

2026-11-30

- Verified on Terraform 1.17.2: `python scripts/check.py` passes. OpenTofu 1.13 not verified; the tests pass on 1.7.2 in a scratch copy with `required_version` lowered. OpenTofu 1.13 first runs in CI (ticket 01).
- Added beyond the ticket: optional `reservedAddressSpaces` in the platform contract. Without it, spoke-only validation cannot see the existing hub or spokes, so overlap checking would only cover this repository's landing zones.
- Added beyond the ticket: `layers/landing-zone` with its variables and no resources, so that rendered output has a real consumer.
- Left out: `ownedLayers` in `tenant.yaml`. It has no behaviour until the platform layers exist, and adding an optional field later breaks nothing.
- `tenant.yaml` `name` is validated but not yet passed to any layer. Resource naming is decided in ticket 03.
