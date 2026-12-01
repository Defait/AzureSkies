# AzureSkies: config-driven Azure landing zone framework

Status: ready-for-agent

Design approved 2026-11-30. How workloads are added was changed on 2026-12-01 ([ADR 0006](../../docs/adr/0006-workloads-are-folders-of-terraform.md)). Work is tracked in [issues](issues/).

Terms in this spec are defined in [CONTEXT.md](../../CONTEXT.md). Decisions are in [docs/adr](../../docs/adr/).

## Problem

Standing up an enterprise Azure estate means stitching together separate Microsoft modules and sample repos for the platform, for subscriptions and for AI. Each has its own inputs, and none describes how to start from a platform that someone else already runs.

## Goals

1. One framework that builds a whole hub-spoke platform, or only adds spokes to an existing one.
2. Everything a person normally changes is YAML. Agents do the rest through the same files and one command-line tool.
3. Workload types compose: a new one is added as a folder, without editing the tool or the other layers.
4. First AI workload set follows [Foundry Citadel](https://github.com/Azure-Samples/foundry-citadel-platform): an AI gateway plus agent spokes.
5. Usable across many customer tenants, each pinned to a framework version.

## Not in the first release

- Virtual WAN, multi-region active/active, NVA firewalls other than as a next-hop IP.
- Citadel's agent-management and security layers (Agent 365, Entra Agent ID, Purview). These are product activation; document them as a checklist.
- Azure DevOps pipelines.
- Migrating an existing `caf-enterprise-scale` deployment.

## Decided with the user (2026-11-30)

| Topic | Decision |
|---|---|
| Audience | Many customers or tenants |
| Engine | Terraform is the reference; OpenTofu is checked |
| CI/CD | GitHub Actions |
| Testing | A test tenant with management group rights is available |

## How it composes

Three ideas: **layers** (what gets applied), **contracts** (what one layer tells the next), **blueprints** (the kinds of workload a landing zone can hold).

```
bootstrap            state storage, deployment identities, GitHub OIDC
   |
platform-management  \
platform-connectivity > publish -> PLATFORM CONTRACT <- or hand-written (spoke-only)
platform-governance  /                    |
                                          v
                          landing-zone (one per subscription)
                                          |
                    its workloads, in the order its file lists them
            +-----------------------------+-----------------------+
            v                             v                       v
    blueprint: storage,        blueprint: ai-gateway    blueprint: agent-spoke
    or one of the tenant's                |                       ^
                                 publishes GATEWAY CONTRACT       |
                                          +---- access contract --+
```

Nothing below the platform contract knows or cares who built the platform. That one seam gives both the full build and spoke-only. A customer can also adopt part of the platform (for example their own governance, our connectivity) by supplying the missing contract fields by hand.

The apply order between the three platform layers is not settled: policy parameters and role assignments refer to resources in the other two. Settle it in the platform slice, following the ALZ accelerator's arrangement.

## Platform contract (draft)

```yaml
apiVersion: azureskies/v1
kind: PlatformContract
tenantId: 00000000-0000-0000-0000-000000000000
managementGroups:
  corp: /providers/Microsoft.Management/managementGroups/contoso-corp
  online: /providers/Microsoft.Management/managementGroups/contoso-online
regions:
  swedencentral:
    hubVnetId: /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.Network/virtualNetworks/<hub>
    egressNextHopIp: 10.0.0.4
    dnsServers: [10.0.0.4]
privateDns:
  resourceGroupId: /subscriptions/<sub>/resourceGroups/<rg-dns>
  recordsCreatedBy: policy        # policy | deployment
  # zoneIds:                      # optional, for zones kept elsewhere; wins over resourceGroupId
  #   privatelink.openai.azure.com: /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com
logAnalyticsWorkspaceId: /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.OperationalInsights/workspaces/<law>
reservedAddressSpaces: [10.0.0.0/16]   # optional: hub, existing spokes, on-premises
permissions:
  canWriteToHub: false            # false -> emit platform team requests instead
```

The two upstream AI components already ask for most of these facts under different names: both take the egress IP, private DNS zone IDs, whether policy creates DNS records, and an existing Log Analytics workspace. The agent spoke also takes the hub network ID; the gateway instead expects a network that is already peered.

When `canWriteToHub` is false the framework cannot create reverse peering, firewall rules, DNS zone links or policy exemptions. `azs requests` writes those out as a document for the customer's platform team, and the pipeline stops before any layer that depends on them.

## Blueprints

A blueprint is a folder: a manifest, and either ordinary Terraform or the pin of an upstream repository that holds it. The framework's blueprints are shared by every tenant. A tenant repository can hold its own in `blueprints/`, for resources only that customer needs.

```yaml
# blueprints/storage/blueprint.yaml, beside its *.tf files
name: storage
implemented: false
requires:
  privateDnsZones: [privatelink.blob.core.windows.net]
```

```yaml
# blueprints/ai-gateway/blueprint.yaml, with no Terraform of its own
name: ai-gateway
implemented: false
requires:
  minAddressSpace: /22
  privateDnsZones: [privatelink.openai.azure.com, privatelink.vaultcore.azure.net]   # excerpt
upstream:
  source: https://github.com/Azure/terraform-ai-gateway-landing-zone
  ref: 31ab0fa5635b5ec87098e7809082ab6af8be0328
  version: v1.0.3
  stacks: [identity, network, app-hosting, platform, gateway-config, llm-backend-onboarding]
```

- **Inputs:** `azs` gives a blueprint's Terraform each of these variables that it declares: `tenant`, `platform_contract`, `landing_zone`, `workload`, `tags`.
- **Settings:** every other variable is a setting, set per workload in the landing zone file. They are declared nowhere else. `azs` checks their names and which are required; the engine checks types and values at plan.
- **Requirements:** `requires` is checked before anything is planned, and is satisfied by the platform layers or turned into platform team requests. Across a landing zone's workloads, address space is summed and DNS zones are merged.
- Policy exemptions and a published contract (the gateway's) are not in the manifest yet; they come with slices 5 and 6.

A landing zone with no workloads is the plain application landing zone.

| Blueprint | Built on | Notes |
|---|---|---|
| `storage` | Terraform in its folder | A skeleton, and the one to copy |
| `ai-gateway` | [terraform-ai-gateway-landing-zone](https://github.com/Azure/terraform-ai-gateway-landing-zone), `alz_spoke` mode | Expects a vended, already peered network |
| `agent-spoke` | [agent-landing-zone](https://github.com/Azure/agent-landing-zone) `infra/terraform` | Highest integration risk, see Risks |

Connecting an agent spoke to the gateway (endpoint, connection or key, DNS, RBAC) is the part no upstream repo provides. The framework owns it.

## Upstream pins (versions checked 2026-11-30)

| Layer | Source | Version |
|---|---|---|
| platform-management | `Azure/avm-ptn-alz-management/azurerm` | 0.10.0 |
| platform-governance | `Azure/avm-ptn-alz/azurerm` with the `Azure/alz` provider and ALZ library `platform/alz/2026.11.0` | 0.23.0 |
| platform-connectivity | `Azure/avm-ptn-alz-connectivity-hub-and-spoke-vnet/azurerm` | 0.18.4 |
| landing-zone | `Azure/avm-ptn-alz-sub-vending/azure` | 0.3.4 |
| ai-gateway | `Azure/terraform-ai-gateway-landing-zone` | v1.0.3 |
| agent-spoke | `Azure/agent-landing-zone` | v7.5.23 |

- `azurerm` stays on 4.x. The platform and AI modules cap there although 5.x is released.
- Terraform: `>= 1.13, < 2.0` (the agent spoke's floor); CI pins 1.17.2. OpenTofu check: 1.13.x.
- Each layer has its own lock file, so the agent spoke's exact provider pins do not spread.
- Git sources are pinned by commit SHA.

## Tenant repository

```
tenant.yaml                 # tenant id, short name, regions, framework version, state, tags
platform/                   # management.yaml, connectivity.yaml, governance.yaml:
                            # a file switches its layer on; none of them means spoke-only
contracts/platform.yaml     # hand-written when the platform is not ours, published otherwise
landing-zones/<name>.yaml   # one landing zone and the workloads in it
blueprints/<name>/          # optional: blueprints of the tenant's own, as Terraform
ai/access-contracts/<use-case>.yaml
                            # gateway settings (ai/gateway.yaml) are designed in slice 6
.github/workflows/          # thin callers of the framework's reusable workflows
AGENTS.md
```

```yaml
# landing-zones/ai-gateway-prod.yaml
apiVersion: azureskies/v1
kind: LandingZone
name: ai-gateway-prod
environment: prod
region: swedencentral
managementGroup: corp
subscription: { existingId: 00000000-0000-0000-0000-000000000000 }   # or create: { billingScope: ... }
network: { addressSpace: 10.20.4.0/22 }
owners: [<entra-group-object-id>]
budget: { monthlyAmount: 5000, alertEmails: [platform@example.com] }
workloads:                       # in apply order; leave out for an empty landing zone
  - blueprint: ai-gateway
  - blueprint: storage
    name: audit-logs             # needed only when a blueprint is used twice
    settings: { replication: GRS }
```

Every kind has a published JSON Schema.

## Execution

`azs` is a small Python tool. It does not replace Terraform.

| Command | Does |
|---|---|
| `azs init` | Creates a tenant repository from the framework's template |
| `azs validate` | Schema, address overlap, blueprint requirements, region support, references between files |
| `azs runs` | Every run for the tenant, in order, with what each needs |
| `azs blueprints` | Every blueprint a landing zone can hold, where it comes from, and its settings |
| `azs render` | Tenant YAML and contracts to `tfvars.json` and state settings per run |
| `azs plan` | Plans one run and fails if it destroys a protected resource |
| `azs apply` | Plans, checks and applies one run. Refuses skeletons |
| `azs check-plan` | The same check on a plan made elsewhere |
| `azs discover` (not built) | Read-only Azure queries that draft a platform contract |
| `azs requests` (not built) | Writes the platform team request document |

All commands support `--json`. Fetching upstream sources at their pins comes with slices 6 and 7.

- A run is one layer, blueprint or upstream stack, applied to one subject, with its own state key. `azs runs` replaces an orchestration tool. It finds layers by their `scope` and workloads in the landing zone files, so adding either changes nothing in `azs`.
- State: one Azure Storage account per tenant, Entra authentication, blob versioning.
- Identities: separate plan and apply identities, federated to GitHub with OIDC. No stored Azure secrets. A private framework needs a read token.
- Contracts travel as files, so a workload identity never needs to read platform state.
- Pull request runs `validate` and `plan`. Apply is started by hand for one run, behind a GitHub Environment with required reviewers. Applying on merge, in order, is slice 4. So is applying the exact plan that was reviewed: today the apply job plans again.

## Agent operation

- `AGENTS.md` in both the framework and the tenant template.
- Skills in the tenant template: add a landing zone (including agent spokes), grant AI access, adopt an existing platform, review a plan, upgrade the framework.
- Limits enforced outside the agent: it holds no apply credential, it changes things by pull request, and a plan that deletes or replaces protected resources fails the check.

## Testing

1. Static: format, validate, tflint, checkov, schema tests.
2. Unit: `terraform test` with mocked providers; renderer tests with fixture contracts.
3. The same two on OpenTofu. Blocking for framework code; reporting only for upstream-based layers until proven.
4. Deploy and destroy in the test tenant, on demand, under a dedicated test management group and a budget.

## Delivery slices

Reordered on 2026-11-30: the user asked for the scaffolding before any deployment.

1. Repo skeleton, toolchain, CI static checks on both engines.
2. Schemas, `azs validate` and `azs render`.
- **Scaffolding** (ticket 09): every layer and blueprint registered and wired end to end, creating nothing; run order, plan guard, tenant template, workflows, skills.
- **Restructure** (ticket 10, 2026-12-01): blueprints hold their own Terraform, landing zones list workloads, and `azs` runs both without naming them.
3. **Tracer bullet:** spoke-only. Hand-written platform contract, vend one landing zone against a minimal fixture hub in the test tenant.
4. Bootstrap, OIDC, reusable workflows, tenant repository template.
5. Platform layers that publish the same contract slice 3 consumed.
6. `ai-gateway` blueprint.
7. `agent-spoke` blueprint and access contracts.
8. `azs discover`, platform team requests, agent skills.

## Risks

| Risk | Detail |
|---|---|
| Overlap with Microsoft | [Azure Catalyst](https://learn.microsoft.com/en-us/azure/migrate/platform-landing-zone) generates a Terraform platform landing zone from `config/inputs.yaml` with agent help. Its page does not state spoke-only, vending or AI coverage. Try it before slice 5. |
| Agent spoke was built for `azd` | Over 200 variables, an adapter that generates them, and post-provision scripts for data-plane setup. Spike it before committing to slice 7. |
| Terraform gateway lags Bicep | 1.0.3 against 1.1.0: no publish contracts, secondary-key rotation or alert rules found. |
| Gateway security issue | [Issue 184](https://github.com/Azure-Samples/ai-hub-gateway-solution-accelerator/issues/184) (open, Bicep accelerator): JWT identity is not bound to subscription ownership. Whether the Terraform gateway has it is unchecked. Check before production. |
| Private-only endpoints | CI runners need network access: self-hosted, or GitHub-hosted with Azure private networking. |
| ALZ policy conflicts | The gateway needs exemptions or App Service Environment under default ALZ policy. |
| Cost and time | API Management, firewall and App Service Environment bill while idle. ASE can take 2 to 4 hours. |
| OpenTofu unsupported upstream | Azure Verified Modules are not tested against it. |
| Steps outside Terraform | Logic App publishing, data seeding and spoke post-provisioning need scripts as explicit pipeline steps. |

## Open questions

1. Where do customer tenant repositories live? If in the customer's own GitHub organisation, a private framework's reusable workflows will not be reachable, so the framework must be public or vendored.
2. Can customers grant billing-scope rights to create subscriptions, or do we expect existing subscriptions?
3. Which region does the test tenant use? Model quota there limits slices 6 and 7.

## Not verified

No module has been planned or applied. Upstream behaviour above comes from reading repositories and documentation.

No blueprint with an Azure provider has been planned. Whether `azs plan --offline` then needs an Azure sign-in is unknown.
