---
name: upgrade-framework
description: Move this tenant to another AzureSkies framework version. Use when asked to upgrade or pin the framework.
---

1. Settle the target tag, and read what changed in the framework since the current one.
2. Change the version in `tenant.yaml` (`frameworkVersion`) and in both files in `.github/workflows/` (the `uses:` tag and `framework-ref`).
3. Update the checkout: `git -C .azureskies fetch --tags`, check out the tag, then `python -m pip install -e .azureskies`.
4. Run `azs validate` and fix what the new schemas reject.

Done when `azs validate` reports no errors and no version warning, and every run that `azs runs` lists as `ready` has a plan the user has reviewed.
