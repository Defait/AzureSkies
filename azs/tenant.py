"""Loading a tenant repository, with every rule that makes it valid.

Schemas cover the shape of one file. The rules here are the ones that need two
facts at once, often from two files.
"""

import ipaddress
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

from azs import __version__
from azs.blueprints import load_blueprints
from azs.documents import FRAMEWORK_ROOT, Issue, field_path, read
from azs.layers import load_layers

TENANT_FILE = "tenant.yaml"
CONTRACT_FILE = "contracts/platform.yaml"
PLATFORM_DIR = "platform"
LANDING_ZONE_DIR = "landing-zones"
ACCESS_CONTRACT_DIR = "ai/access-contracts"
BLUEPRINT_DIR = "blueprints"
GATEWAY_BLUEPRINT = "ai-gateway"
SMALLEST_NETWORK = 28  # prefix length; a landing zone smaller than this has no room for subnets


@dataclass
class Tenant:
    settings: dict | None = None
    contract: dict | None = None
    platform: dict = field(default_factory=dict)  # layer name -> config, for the layers switched on
    landing_zones: dict = field(default_factory=dict)  # file label -> document
    access_contracts: dict = field(default_factory=dict)  # file label -> document
    blueprints: dict = field(default_factory=dict)  # name -> Blueprint, the framework's and the tenant's own
    broken_blueprints: set = field(default_factory=set)  # names whose errors are already reported
    layers: dict = field(default_factory=dict)  # name -> Layer, in dependency order
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


def workloads(zone):
    """A landing zone's workloads in apply order, each with its name filled in."""
    return [
        {"name": item.get("name", item["blueprint"]), "blueprint": item["blueprint"], "settings": item.get("settings", {})}
        for item in zone.get("workloads", [])
    ]


def required_zones(blueprint, region):
    """Private DNS zones one blueprint needs in a region."""
    return [zone.replace("{region}", region) for zone in blueprint.requires.get("privateDnsZones", [])]


def required_zones_of(zone, tenant):
    """Private DNS zones a landing zone needs for all its workloads, each once."""
    names = []
    for workload in workloads(zone):
        blueprint = tenant.blueprints.get(workload["blueprint"])
        names += required_zones(blueprint, zone["region"]) if blueprint else []
    return list(dict.fromkeys(names))


def load(root, blueprints_dir=None, layers_dir=None):
    """Load the tenant repository at `root`. Problems are returned, not raised.

    `blueprints_dir` and `layers_dir` are the framework's. The tenant's own
    blueprints are read from its blueprints/ folder.
    """
    root = Path(root)
    tenant = Tenant()
    tenant.layers, issues = load_layers(Path(layers_dir or FRAMEWORK_ROOT / "layers"))
    tenant.errors += issues

    tenant.settings, issues = read(root / TENANT_FILE, TENANT_FILE, "tenant")
    tenant.errors += issues
    _load_platform(root, tenant)
    _load_contract(root, tenant)
    tenant.landing_zones = _load_named(root, LANDING_ZONE_DIR, "landing-zone", tenant)
    tenant.access_contracts = _load_named(root, ACCESS_CONTRACT_DIR, "access-contract", tenant)
    _refuse_unread_files(root, tenant)
    tenant.blueprints, issues, tenant.broken_blueprints = load_blueprints(
        Path(blueprints_dir or FRAMEWORK_ROOT / BLUEPRINT_DIR), root / BLUEPRINT_DIR
    )
    tenant.errors += issues
    if not tenant.landing_zones and not tenant.platform:
        tenant.warnings.append(Issue(LANDING_ZONE_DIR, "", "no landing zones are defined"))

    if tenant.contract:
        _check_contract(tenant)
    if tenant.settings:
        _check_settings(tenant)
    _check_platform(tenant)
    for label, zone in tenant.landing_zones.items():
        _check_landing_zone(label, zone, tenant)
    _check_landing_zones_together(tenant)
    _check_access_contracts(tenant)

    tenant.errors.sort()
    tenant.warnings.sort()
    return tenant


def _yaml_files(directory):
    return sorted(p for p in directory.rglob("*") if p.suffix.lower() in (".yaml", ".yml"))


def _load_platform(root, tenant):
    configs = {layer.config: layer.name for layer in tenant.layers.values() if layer.config}
    for path in _yaml_files(root / PLATFORM_DIR):
        label = path.relative_to(root).as_posix()
        if label not in configs:
            expected = ", ".join(sorted(configs))
            tenant.errors.append(Issue(label, "", f"no layer reads this file. Expected one of: {expected}"))
            continue
        # The file switches the layer on even if its content is wrong.
        document, issues = read(path, label, configs[label])
        tenant.errors += issues
        tenant.platform[configs[label]] = document


def _load_contract(root, tenant):
    path = root / CONTRACT_FILE
    if path.exists() or not tenant.platform:
        tenant.contract, issues = read(path, CONTRACT_FILE, "platform-contract")
        tenant.errors += issues
    else:
        message = "not published yet, so landing zones cannot be rendered"
        tenant.warnings.append(Issue(CONTRACT_FILE, "", message))


def _load_named(root, folder, schema, tenant):
    """Load <folder>/<name>.yaml files, whose `name` must match the file."""
    directory = root / folder
    documents = {}
    for path in _yaml_files(directory):
        label = path.relative_to(root).as_posix()
        # Refuse rather than skip, so that no file is silently left undeployed.
        if path.parent != directory or path.suffix != ".yaml":
            tenant.errors.append(Issue(label, "", f"files here must be {folder}/<name>.yaml"))
            continue
        document, issues = read(path, label, schema)
        tenant.errors += issues
        if document:
            documents[label] = document
            if document["name"] != path.stem:
                tenant.errors.append(Issue(label, "name", f"{document['name']!r} does not match the file name"))
    return documents


def _refuse_unread_files(root, tenant):
    for path in _yaml_files(root / "ai"):
        if (root / ACCESS_CONTRACT_DIR) not in path.parents:
            label = path.relative_to(root).as_posix()
            tenant.errors.append(Issue(label, "", f"nothing reads this file. Only {ACCESS_CONTRACT_DIR}/ is used"))


def _check_contract(tenant):
    for name, zone_id in tenant.contract["privateDns"].get("zoneIds", {}).items():
        if zone_id.rsplit("/", 1)[-1].lower() != name.lower():
            where = field_path(["privateDns", "zoneIds", name])
            tenant.errors.append(Issue(CONTRACT_FILE, where, "holds the ID of a different zone"))


def _check_settings(tenant):
    settings, contract = tenant.settings, tenant.contract
    if contract and contract["tenantId"].lower() != settings["tenantId"].lower():
        tenant.errors.append(Issue(CONTRACT_FILE, "tenantId", f"differs from tenantId in {TENANT_FILE}"))
    if settings["frameworkVersion"] != __version__:
        message = f"tenant is pinned to {settings['frameworkVersion']} but this framework is {__version__}"
        tenant.warnings.append(Issue(TENANT_FILE, "frameworkVersion", message))


def _hubs(tenant):
    """Hubs this tenant builds itself: region -> network."""
    connectivity = tenant.platform.get("platform-connectivity")
    if not connectivity:
        return {}
    return {region: ipaddress.IPv4Network(hub["addressSpace"]) for region, hub in connectivity["hubs"].items()}


def _check_platform(tenant):
    if not tenant.settings:
        return
    regions = tenant.settings["regions"]

    def error(layer, where, message):
        tenant.errors.append(Issue(tenant.layers[layer].config, where, message))

    management = tenant.platform.get("platform-management")
    if management and management["region"] not in regions:
        error("platform-management", "region", f"{management['region']!r} is not listed in {TENANT_FILE} regions")

    hubs = _hubs(tenant)
    for region in hubs:
        if region not in regions:
            error("platform-connectivity", field_path(["hubs", region]), f"is not listed in {TENANT_FILE} regions")
    for (first, a), (second, b) in combinations(hubs.items(), 2):
        if a.overlaps(b):
            where = field_path(["hubs", second, "addressSpace"])
            error("platform-connectivity", where, f"{b} overlaps the {first} hub")


def _check_landing_zone(label, zone, tenant):
    def error(where, message):
        tenant.errors.append(Issue(label, where, message))

    settings, contract = tenant.settings, tenant.contract
    region = zone["region"]
    if settings and region not in settings["regions"]:
        error("region", f"{region!r} is not listed in {TENANT_FILE} regions")
    if contract:
        if region not in contract["regions"]:
            error("region", f"{region!r} has no hub in {CONTRACT_FILE}")
        if zone["managementGroup"] not in contract["managementGroups"]:
            known = ", ".join(contract["managementGroups"]) or "none"
            error("managementGroup", f"{zone['managementGroup']!r} is not in {CONTRACT_FILE}. Known: {known}")
    elif _hubs(tenant) and region not in _hubs(tenant):
        error("region", f"{region!r} has no hub in platform/connectivity.yaml")

    network = ipaddress.IPv4Network(zone["network"]["addressSpace"])
    for hub_region, hub in _hubs(tenant).items():
        if network.overlaps(hub):
            error("network.addressSpace", f"{network} overlaps the {hub_region} hub {hub}")

    if network.prefixlen > SMALLEST_NETWORK:
        error("network.addressSpace", f"/{network.prefixlen} is too small: a landing zone needs /{SMALLEST_NETWORK}")

    names, sizes = set(), {}  # sizes: blueprint name -> the network it needs
    for index, workload in enumerate(workloads(zone)):
        where = ["workloads", index]
        if workload["name"] in names:
            message = f"{workload['name']!r} is already used in this landing zone. Give this workload a `name`"
            error(field_path(where + ["name"]), message)
        names.add(workload["name"])

        blueprint = tenant.blueprints.get(workload["blueprint"])
        if not blueprint:
            if workload["blueprint"] not in tenant.broken_blueprints:
                available = ", ".join(sorted(tenant.blueprints)) or "none"
                message = f"no blueprint named {workload['blueprint']!r}. Available: {available}"
                error(field_path(where + ["blueprint"]), message)
            continue
        _check_settings_of(workload, blueprint, where, error)
        if "minAddressSpace" in blueprint.requires:
            sizes[blueprint.name] = blueprint.requires["minAddressSpace"]

        if contract and "resourceGroupId" not in contract["privateDns"]:
            listed = contract["privateDns"].get("zoneIds", {})
            missing = [name for name in required_zones(blueprint, region) if name not in listed]
            if missing:
                message = (
                    f"blueprint {blueprint.name!r} needs private DNS zones that {CONTRACT_FILE} "
                    f"does not provide: {', '.join(missing)}"
                )
                error(field_path(where + ["blueprint"]), message)

    # Workloads do not share address space, so what they need adds up.
    if sum(2 ** (32 - int(size[1:])) for size in sizes.values()) > network.num_addresses:
        needs = ", ".join(f"blueprint {name!r} needs {size}" for name, size in sizes.items())
        error("network.addressSpace", f"/{network.prefixlen} is too small: {needs}")


def _check_settings_of(workload, blueprint, where, error):
    accepted = blueprint.settings
    for name in workload["settings"]:
        if name not in accepted:
            takes = f"takes: {', '.join(accepted)}" if accepted else "takes no settings"
            error(field_path(where + ["settings", name]), f"unknown setting. Blueprint {blueprint.name!r} {takes}")
    missing = [name for name, needed in accepted.items() if needed and name not in workload["settings"]]
    if missing:
        error(field_path(where + ["settings"]), f"blueprint {blueprint.name!r} needs: {', '.join(missing)}")


def _check_landing_zones_together(tenant):
    networks = {
        label: ipaddress.IPv4Network(zone["network"]["addressSpace"]) for label, zone in tenant.landing_zones.items()
    }

    def error(label, where, message):
        tenant.errors.append(Issue(label, where, message))

    for (first, a), (second, b) in combinations(networks.items(), 2):
        if a.overlaps(b):
            error(second, "network.addressSpace", f"{b} overlaps {a} in {first}")

        one = tenant.landing_zones[first]["subscription"].get("existingId")
        two = tenant.landing_zones[second]["subscription"].get("existingId")
        if one and two and one.lower() == two.lower():
            error(second, "subscription.existingId", f"already used by {first}: a landing zone is one subscription")

    if not tenant.contract:
        return
    reserved = [ipaddress.IPv4Network(r) for r in tenant.contract.get("reservedAddressSpaces", [])]
    for label, network in networks.items():
        for used in reserved:
            if network.overlaps(used):
                error(label, "network.addressSpace", f"{network} overlaps {used}, reserved in {CONTRACT_FILE}")
        for region, hub in tenant.contract["regions"].items():
            if ipaddress.IPv4Address(hub["egressNextHopIp"]) in network:
                message = f"{network} contains the {region} egress next hop {hub['egressNextHopIp']}"
                error(label, "network.addressSpace", message)


def _check_access_contracts(tenant):
    zones = {zone["name"]: zone for zone in tenant.landing_zones.values()}
    for label, contract in tenant.access_contracts.items():
        gateway, consumer = zones.get(contract["gateway"]), zones.get(contract["consumer"])
        for where, zone in (("gateway", gateway), ("consumer", consumer)):
            if not zone:
                tenant.errors.append(Issue(label, where, f"there is no landing zone {contract[where]!r}"))
        if gateway and GATEWAY_BLUEPRINT not in [workload["blueprint"] for workload in workloads(gateway)]:
            message = f"{gateway['name']!r} has no workload with the {GATEWAY_BLUEPRINT} blueprint"
            tenant.errors.append(Issue(label, "gateway", message))
        if contract["gateway"] == contract["consumer"]:
            tenant.errors.append(Issue(label, "consumer", "is the gateway itself"))
        elif gateway and consumer and gateway["environment"] != consumer["environment"]:
            message = f"a {consumer['environment']} consumer uses a {gateway['environment']} gateway"
            tenant.warnings.append(Issue(label, "consumer", message))
