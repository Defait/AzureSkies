"""What has to be applied for a tenant, in order.

A run is one folder of Terraform applied to one subject, with its own state.
Nothing here names a layer or a blueprint: a layer's scope says what it is
applied to, and a landing zone's file lists its workloads. This list takes the
place of an orchestration tool (ADR 0005).
"""

from dataclasses import dataclass

from azs.tenant import workloads


@dataclass(frozen=True)
class Run:
    id: str  # also the folder under build/ and the state key
    layer: str | None = None  # the framework layer it applies,
    blueprint: str | None = None  # or the blueprint of the workload it deploys
    stack: str | None = None  # one stack of an upstream blueprint, which cannot run yet
    needs: tuple = ()
    implemented: bool = False
    manual: bool = False
    blocked: str = ""  # why it cannot run yet
    subject: str = ""  # landing zone or access contract name
    workload: str = ""  # the workload's name within its landing zone


def plan_runs(tenant):
    """Every run for a valid tenant. A run comes after everything it needs."""
    runs = {}

    def add(run_id, needs, blocked="", **details):
        waiting = next((need for need in needs if runs[need].blocked), None)
        blocked = blocked or (f"waiting for {waiting}" if waiting else "")
        runs[run_id] = Run(id=run_id, needs=tuple(needs), blocked=blocked, **details)

    def add_layer(layer, subject="", extra_needs=(), blocked=""):
        run_id = f"{layer.name}/{subject}" if subject else layer.name
        # A need is a tenant-wide run, or another layer's run for the same subject.
        needs = [found for need in layer.needs for found in (need, f"{need}/{subject}") if found in runs]
        needs += [need for need in extra_needs if need not in needs]
        add(
            run_id,
            needs,
            blocked,
            layer=layer.name,
            subject=subject,
            implemented=layer.implemented,
            manual=layer.manual,
        )
        return run_id

    def of_scope(scope):
        return [layer for layer in tenant.layers.values() if layer.scope == scope]

    for layer in of_scope("tenant"):
        if not layer.config or layer.name in tenant.platform:
            add_layer(layer)

    last_run_of = {}  # landing zone name -> its last run
    for zone in sorted(tenant.landing_zones.values(), key=lambda z: z["name"]):
        name = zone["name"]
        blocked = "" if tenant.contract else "waiting for the platform contract"
        for layer in of_scope("landing-zone"):
            last_run_of[name] = add_layer(layer, name, blocked=blocked)

        for workload in workloads(zone):
            blueprint = tenant.blueprints[workload["blueprint"]]
            base = f"workload/{name}/{workload['name']}"
            for stack in blueprint.upstream["stacks"] if blueprint.upstream else [None]:
                run_id = f"{base}/{stack.replace('/', '-')}" if stack else base
                add(
                    run_id,
                    [last_run_of[name]] if name in last_run_of else [],
                    blocked,
                    blueprint=blueprint.name,
                    stack=stack,
                    subject=name,
                    workload=workload["name"],
                    implemented=blueprint.implemented,
                )
                last_run_of[name] = run_id

    for contract in sorted(tenant.access_contracts.values(), key=lambda c: c["name"]):
        ends = [last_run_of[zone] for zone in (contract["gateway"], contract["consumer"]) if zone in last_run_of]
        for layer in of_scope("access-contract"):
            add_layer(layer, contract["name"], extra_needs=ends)

    return list(runs.values())
