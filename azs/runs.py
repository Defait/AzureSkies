"""What has to be applied for a tenant, in order.

A run is one layer applied to one subject, with its own state. This list takes
the place of an orchestration tool (ADR 0005).
"""

from dataclasses import dataclass

LANDING_ZONE_LAYER = "landing-zone"
ACCESS_CONTRACT_LAYER = "access-contract"


@dataclass(frozen=True)
class Run:
    id: str  # also the folder under build/ and the state key
    layer: str | None  # None for a stack of an upstream repository
    needs: tuple = ()
    implemented: bool = False
    manual: bool = False
    blocked: str = ""  # why it cannot run yet
    subject: str = ""  # landing zone or access contract name


def plan_runs(tenant):
    """Every run for a valid tenant. A run comes after everything it needs."""
    runs = {}

    def add(run_id, layer, needs=(), blocked="", subject="", implemented=None):
        waiting = next((need for need in needs if runs[need].blocked), None)
        definition = tenant.layers.get(layer)
        runs[run_id] = Run(
            id=run_id,
            layer=layer,
            needs=tuple(needs),
            implemented=definition.implemented if implemented is None else implemented,
            manual=bool(definition and definition.manual),
            blocked=blocked or (f"waiting for {waiting}" if waiting else ""),
            subject=subject,
        )

    for layer in tenant.layers.values():
        if layer.scope == "tenant" and (not layer.config or layer.name in tenant.platform):
            add(layer.name, layer.name, [need for need in layer.needs if need in runs])

    platform = [name for name in runs if name in tenant.platform]
    last_run_of = {}  # landing zone name -> its last run
    for zone in sorted(tenant.landing_zones.values(), key=lambda z: z["name"]):
        name = zone["name"]
        run_id = f"{LANDING_ZONE_LAYER}/{name}"
        blocked = "" if tenant.contract else "waiting for the platform contract"
        add(run_id, LANDING_ZONE_LAYER, platform, blocked=blocked, subject=name)
        last_run_of[name] = run_id

        workload = tenant.blueprints[zone["blueprint"]].get("workload")
        for stack in workload["stacks"] if workload else []:
            stack_id = f"workload/{name}/{stack.replace('/', '-')}"
            add(stack_id, None, [last_run_of[name]], subject=name, implemented=workload["implemented"])
            last_run_of[name] = stack_id

    for contract in sorted(tenant.access_contracts.values(), key=lambda c: c["name"]):
        needs = [last_run_of[contract["gateway"]], last_run_of[contract["consumer"]]]
        add(f"{ACCESS_CONTRACT_LAYER}/{contract['name']}", ACCESS_CONTRACT_LAYER, needs, subject=contract["name"])

    return list(runs.values())
