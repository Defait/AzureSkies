"""Loading a tenant repository, with every rule that makes it valid.

Schemas cover the shape of one file. The rules here are the ones that need two
facts at once, often from two files.
"""

import ipaddress
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

from azs import __version__
from azs.documents import FRAMEWORK_ROOT, Issue, field_path, read
from azs.layers import load_layers

TENANT_FILE = "tenant.yaml"
CONTRACT_FILE = "contracts/platform.yaml"
PLATFORM_DIR = "platform"
LANDING_ZONE_DIR = "landing-zones"
ACCESS_CONTRACT_DIR = "ai/access-contracts"
GATEWAY_BLUEPRINT = "ai-gateway"


@dataclass
class Tenant:
    settings: dict | None = None
    contract: dict | None = None
    platform: dict = field(default_factory=dict)  # layer name -> config, for the layers switched on
    landing_zones: dict = field(default_factory=dict)  # file label -> document
    access_contracts: dict = field(default_factory=dict)  # file label -> document
    blueprints: dict = field(default_factory=dict)  # name -> manifest
    layers: dict = field(default_factory=dict)  # name -> Layer, in dependency order
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


def required_zones(blueprint, region):
    zones = blueprint["requires"].get("privateDnsZones", [])
    return [zone.replace("{region}", region) for zone in zones]


def load(root, blueprints_dir=None, layers_dir=None):
    """Load the tenant repository at `root`. Problems are returned, not raised."""
    root = Path(root)
    blueprints_dir = Path(blueprints_dir or FRAMEWORK_ROOT / "blueprints")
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
    _load_blueprints(blueprints_dir, tenant)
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


def _load_blueprints(blueprints_dir, tenant):
    available = sorted(p.parent.name for p in blueprints_dir.glob("*/blueprint.yaml"))
    for label, zone in tenant.landing_zones.items():
        name = zone["blueprint"]
        if name not in available:
            message = f"no blueprint named {name!r}. Available: {', '.join(available) or 'none'}"
            tenant.errors.append(Issue(label, "blueprint", message))
        elif name not in tenant.blueprints:
            manifest, issues = read(
                blueprints_dir / name / "blueprint.yaml", f"blueprints/{name}/blueprint.yaml", "blueprint"
            )
            tenant.errors += issues
            if manifest:
                tenant.blueprints[name] = manifest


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

    blueprint = tenant.blueprints.get(zone["blueprint"])
    if not blueprint:
        return

    smallest = blueprint["requires"].get("minAddressSpace")
    if smallest and network.prefixlen > int(smallest[1:]):
        message = f"/{network.prefixlen} is too small: blueprint {blueprint['name']!r} needs {smallest}"
        error("network.addressSpace", message)

    if contract and "resourceGroupId" not in contract["privateDns"]:
        listed = contract["privateDns"].get("zoneIds", {})
        missing = [name for name in required_zones(blueprint, region) if name not in listed]
        if missing:
            message = (
                f"blueprint {blueprint['name']!r} needs private DNS zones that {CONTRACT_FILE} "
                f"does not provide: {', '.join(missing)}"
            )
            error("blueprint", message)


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
        if gateway and gateway["blueprint"] != GATEWAY_BLUEPRINT:
            message = f"{gateway['name']!r} does not use the {GATEWAY_BLUEPRINT} blueprint"
            tenant.errors.append(Issue(label, "gateway", message))
        if contract["gateway"] == contract["consumer"]:
            tenant.errors.append(Issue(label, "consumer", "is the gateway itself"))
        elif gateway and consumer and gateway["environment"] != consumer["environment"]:
            message = f"a {consumer['environment']} consumer uses a {gateway['environment']} gateway"
            tenant.warnings.append(Issue(label, "consumer", message))
