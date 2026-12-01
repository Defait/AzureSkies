"""Turning a valid tenant into each run's variable and state files."""

import json
from pathlib import Path

from azs.runs import plan_runs
from azs.tenant import required_zones_of, workloads

VARIABLES_FILE = "terraform.tfvars.json"
BACKEND_FILE = "backend.tfbackend"
DEFAULT_CONTAINER = "tfstate"
_ENVELOPE = ("apiVersion", "kind")


def render(tenant, out_dir, only=None):
    """Write the files for every run that can have them, and return their paths.

    `tenant` must be valid. `only` limits output to those run IDs. Blocked runs
    and upstream stacks have no files yet.
    """
    if not tenant.ok:
        raise ValueError("cannot render a tenant that has errors")

    written = []
    for run in plan_runs(tenant):
        if run.stack or run.blocked or (only and run.id not in only):
            continue
        folder = Path(out_dir) / run.id
        folder.mkdir(parents=True, exist_ok=True)

        values = json.dumps(variables(tenant, run), indent=2, sort_keys=True) + "\n"
        written.append(_write(folder / VARIABLES_FILE, values))
        if not run.manual:  # a manual layer keeps local state
            written.append(_write(folder / BACKEND_FILE, _backend(tenant, run)))
    return written


def _write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _without(document, *fields):
    return {key: value for key, value in document.items() if key not in fields}


def variables(tenant, run):
    """The values for one run: each input its Terraform declares, and a workload's settings."""
    offered = offer(tenant, run)
    if run.blueprint:
        declared = tenant.blueprints[run.blueprint].variables
        zone = _named(tenant.landing_zones, run.subject)
        settings = next(w["settings"] for w in workloads(zone) if w["name"] == run.workload)
    else:
        declared, settings = tenant.layers[run.layer].variables, {}
    return {**{name: offered[name] for name in declared if name in offered}, **settings}


def offer(tenant, run):
    """Every input azs can give this run. The names are listed in azs.inputs.PROVIDED."""
    settings = tenant.settings
    offered = {
        "tenant": {"name": settings["name"], "tenantId": settings["tenantId"]},
        "tags": settings.get("tags", {}),
    }
    scope = "workload" if run.blueprint else tenant.layers[run.layer].scope

    if scope == "tenant":
        offered["state"] = {"container": DEFAULT_CONTAINER, **settings["state"]}
        if run.layer in tenant.platform:
            offered["config"] = _without(tenant.platform[run.layer], *_ENVELOPE)
    elif scope == "access-contract":
        offered["access_contract"] = _without(_named(tenant.access_contracts, run.subject), *_ENVELOPE)
    else:
        zone = _named(tenant.landing_zones, run.subject)
        offered["platform_contract"] = tenant.contract
        # Workloads have their own runs, and tags are merged below.
        offered["landing_zone"] = _without(zone, *_ENVELOPE, "workloads", "tags")
        offered["tags"] = {**offered["tags"], **zone.get("tags", {})}
        if scope == "workload":
            offered["workload"] = {"name": run.workload, "blueprint": run.blueprint}
        else:
            offered["required_private_dns_zones"] = required_zones_of(zone, tenant)
    return offered


def _named(documents, name):
    return next(document for document in documents.values() if document["name"] == name)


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
