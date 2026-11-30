# Compose upstream modules instead of writing or porting them

Status: accepted (2026-11-30)

The platform and landing zone layers call Microsoft's Azure Verified Modules, and the AI blueprints run Microsoft's Terraform repositories at a pinned commit, without forking. The Citadel repository itself holds only documentation, so there is nothing in it to port. What we write is configuration schemas, rendering, contracts and the wiring between components.

## Considered options

- **Own modules:** full control, but we would have to track Azure and ALZ policy changes ourselves.
- **Wrap the Bicep accelerators from Terraform:** newer AI gateway features, but two toolchains and no Terraform plan for the AI layer.

## Consequences

We inherit upstream version floors, the `azurerm` 4.x cap, feature lag against Bicep, and limited OpenTofu support. Upgrading a pin is a deliberate, tested framework release.
