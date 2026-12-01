# {{name}}

Azure landing zone configuration for one tenant, built on AzureSkies {{frameworkVersion}}. Agents: see [AGENTS.md](AGENTS.md).

## Before the first deployment

1. Set up the framework as in [AGENTS.md](AGENTS.md), then run `azs validate` and replace every `REPLACE_ME`.
2. Create the state storage and identities. The `bootstrap` layer will do this; it creates nothing yet.
3. In GitHub, set the repository variables `AZURE_TENANT_ID`, `AZURE_PLAN_CLIENT_ID` and `AZURE_APPLY_CLIENT_ID`.
4. If the framework repository is private, add a `FRAMEWORK_TOKEN` secret that can read it.
5. **Create an environment called `apply` and require reviewers on it.** GitHub creates a missing environment with no protection, so without this step an apply needs no approval.

## Files

| File | Holds |
|---|---|
| `tenant.yaml` | Tenant ID, framework version, regions, state storage |
| `platform/*.yaml` | Platform layers the framework runs. Absent when someone else runs the platform |
| `contracts/platform.yaml` | What landing zones need to know about the platform |
| `landing-zones/<name>.yaml` | One landing zone each, with the workloads deployed into it |
| `blueprints/<name>/` | Workload types of your own, as Terraform. See [its README](blueprints/README.md) |
| `ai/access-contracts/<name>.yaml` | One consumer's access to the AI gateway |
