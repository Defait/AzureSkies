---
name: review-plan
description: Review what a Terraform plan would change in this tenant. Use when asked to check a plan or a pull request, or why the plan check failed.
---

Get the plan with `azs plan --run <id>` (needs an Azure sign-in that may plan), or run `azs check-plan <file>` on the output of `terraform show -json`.

Report the counts, then every resource deleted or replaced, with what would be lost. `BLOCKED` marks a protected resource. Find the change that causes it and offer a way to keep the resource. Allowing the destruction is the user's decision.

Done when every delete and replace in the plan is explained.
