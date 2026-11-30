"""Turning a valid tenant into each run's variable and state files."""

import json
from pathlib import Path

from azs.runs import ACCESS_CONTRACT_LAYER, LANDING_ZONE_LAYER, plan_runs
from azs.tenant import required_zones

VARIABLES_FILE = "terraform.tfvars.json"
BACKEND_FILE = "backend.tfbackend"
DEFAULT_CONTAINER = "tfstate"

# The fields each layer's types declare. Add a field here and to the layer together.
_LANDING_ZONE_FIELDS = (
    "name",
    "environment",
    "region",
    "managementGroup",
    "subscription",
    "network",
    "owners",
    "budget",
)
_ACCESS_CONTRACT_FIELDS = ("name", "gateway", "consumer", "models")


def render(tenant, out_dir, only=None):
    """Write the files for every run that can have them, and return their paths.

    `tenant` must be valid. `only` limits output to those run IDs. Blocked runs
    and upstream stacks have no files yet.
    """
    if not tenant.ok:
        raise ValueError("cannot render a tenant that has errors")

    written = []
    for run in plan_runs(tenant):
        if run.layer is None or run.blocked or (only and run.id not in only):
            continue
        folder = Path(out_dir) / run.id
        folder.mkdir(parents=True, exist_ok=True)

        values = json.dumps(_variables(tenant, run), indent=2, sort_keys=True) + "\n"
        written.append(_write(folder / VARIABLES_FILE, values))
        if not run.manual:  # a manual layer keeps local state
            written.append(_write(folder / BACKEND_FILE, _backend(tenant, run)))
    return written


def _write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _variables(tenant, run):
    settings = tenant.settings
    tags = settings.get("tags", {})

    if run.layer == LANDING_ZONE_LAYER:
        zone = next(z for z in tenant.landing_zones.values() if z["name"] == run.subject)
        return {
            "platform_contract": tenant.contract,
            "landing_zone": {key: zone[key] for key in _LANDING_ZONE_FIELDS if key in zone},
            "required_private_dns_zones": required_zones(tenant.blueprints[zone["blueprint"]], zone["region"]),
            "tags": {**tags, **zone.get("tags", {})},
        }

    values = {"tenant": {"name": settings["name"], "tenantId": settings["tenantId"]}, "tags": tags}
    if run.layer == ACCESS_CONTRACT_LAYER:
        contract = next(c for c in tenant.access_contracts.values() if c["name"] == run.subject)
        values["access_contract"] = {key: contract[key] for key in _ACCESS_CONTRACT_FIELDS}
    elif run.layer in tenant.platform:
        config = tenant.platform[run.layer]
        values["config"] = {key: value for key, value in config.items() if key not in ("apiVersion", "kind")}
    else:  # bootstrap
        values["state"] = {"container": DEFAULT_CONTAINER, **settings["state"]}
    return values


def _backend(tenant, run):
    state = tenant.settings["state"]
    settings = {
        "subscription_id": state["subscriptionId"],
        "resource_group_name": state["resourceGroup"],
        "storage_account_name": state["storageAccount"],
        "container_name": state.get("container", DEFAULT_CONTAINER),
        "key": f"{run.id}.tfstate",
    }
    # The schema's patterns keep these free of quotes and ${...}.
    lines = [f'{name.ljust(20)} = "{value}"' for name, value in settings.items()]
    return "\n".join(lines + [f"{'use_azuread_auth'.ljust(20)} = true"]) + "\n"
