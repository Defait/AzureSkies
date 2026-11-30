# Terraform is the reference engine; OpenTofu is checked

Status: accepted (2026-11-30)

Deployments and releases are validated with Terraform because the upstream modules are tested only there. CI also runs OpenTofu so that switching stays possible.

## Consequences

Framework code avoids features only one engine has, including OpenTofu state encryption. Users who need a non-BSL tool carry more risk on upstream-based layers.
