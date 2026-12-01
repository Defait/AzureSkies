# AzureSkies

A framework that deploys Azure landing zones, and the workloads on them, from configuration.

## Language

**Framework**:
This repository. Versioned and released, holding no customer data.

**Tenant repository**:
One per customer tenant. Holds that tenant's configuration, contracts and any blueprints of its own, and pins a framework version.

**Layer**:
One of the framework's Terraform root modules, applied to the tenant, to each landing zone or to each access contract.
_Avoid_: stack (reserved for upstream repositories' own units)

**Run**:
One layer, blueprint or upstream stack, applied to one subject, with its own state.

**Skeleton**:
A layer or blueprint that has its place and inputs but creates nothing yet. It is never applied.

**Platform**:
The shared governance, management and connectivity that landing zones depend on.
_Avoid_: platform landing zone when only the network hub is meant

**Landing zone**:
A subscription with its baseline (placement, network, access, budget), ready for workloads.
_Avoid_: spoke, when more than the network is meant

**Blueprint**:
A type of workload: a folder holding its Terraform, or naming the upstream repository that does, with the requirements it places on the platform. Kept in the framework, or in a tenant repository for that tenant alone.
_Avoid_: template, archetype (ALZ uses archetype for management group policy sets)

**Workload**:
One use of a blueprint in a landing zone, with its settings. A landing zone lists its workloads in the order they are applied.
_Avoid_: component, resource

**Setting**:
A value a landing zone gives to one workload. A blueprint's settings are the variables its Terraform declares, other than the inputs the framework provides.

**Contract**:
The typed facts one layer publishes for later layers to rely on.

**Platform contract**:
The contract describing the platform, whether the framework built it or not.

**Gateway contract**:
The contract describing the AI gateway to its consumers.

**Spoke-only**:
Adoption where the platform already exists and the framework adds only landing zones and workloads.
_Avoid_: brownfield, which can also mean taking over an existing hub. The framework does not do that.

**Platform team request**:
A change the framework needs but has no right to make in a platform someone else owns.

**Connectivity hub**:
The central network that landing zone networks peer to.
_Avoid_: hub on its own

**AI gateway**:
The workload that fronts models and tools for all agent consumers. Citadel calls it the Governance Hub. It sits in its own landing zone, so on the network it is a spoke.
_Avoid_: AI hub, hub

**Agent spoke**:
A landing zone running one team's agents, consuming models through the AI gateway.
_Avoid_: AI landing zone (ambiguous between this and the AI gateway)

**Access contract**:
Citadel's term for one use case's grant to consume the AI gateway. Despite the name it is a request that gets applied, not a published Contract.
