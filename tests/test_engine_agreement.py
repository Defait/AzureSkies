"""azs and Terraform check the same inputs, so they must not drift apart.

Needs Terraform or OpenTofu: set AZS_ENGINE_BIN, or run scripts/check.py.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from azs.blueprints import load_blueprints
from azs.render import render
from azs.runs import plan_runs
from azs.tenant import load
from support import CONTRACT, EXAMPLE, FULL_EXAMPLE, ROOT, TenantCase

ENGINE = os.environ.get("AZS_ENGINE_BIN")
REGION = "swedencentral"
ZONE = "privatelink.openai.azure.com"
ZONE_ID = f"/subscriptions/s/resourceGroups/r/providers/Microsoft.Network/privateDnsZones/{ZONE}"


def example_contract():
    return yaml.safe_load((EXAMPLE / CONTRACT).read_text(encoding="utf-8"))


def hub(contract):
    return contract["regions"][REGION]


def list_zones_individually(contract):
    contract["privateDns"]["zoneIds"] = {ZONE: ZONE_ID}
    del contract["privateDns"]["resourceGroupId"]


# name -> (is it a valid contract?, how to make it from the example)
CASES = {
    "the example": (True, lambda c: None),
    "zones listed, no resource group": (True, list_zones_individually),
    "optional fields left out": (
        True,
        lambda c: (hub(c).pop("dnsServers"), c.pop("permissions"), c.pop("reservedAddressSpaces")),
    ),
    "resource ID in lower case": (True, lambda c: hub(c).update(hubVnetId=hub(c)["hubVnetId"].lower())),
    "wrong apiVersion": (False, lambda c: c.update(apiVersion="azureskies/v2")),
    "wrong kind": (False, lambda c: c.update(kind="LandingZone")),
    "tenant ID not a GUID": (False, lambda c: c.update(tenantId="contoso")),
    "management group not an ID": (False, lambda c: c["managementGroups"].update(corp="corp")),
    "no regions": (False, lambda c: c.update(regions={})),
    "hub is not a virtual network": (False, lambda c: hub(c).update(hubVnetId="/subscriptions/s")),
    "next hop out of range": (False, lambda c: hub(c).update(egressNextHopIp="10.0.0.400")),
    "next hop missing": (False, lambda c: hub(c).pop("egressNextHopIp")),
    "DNS server not an address": (False, lambda c: hub(c).update(dnsServers=["dns.contoso.com"])),
    "unknown DNS record mode": (False, lambda c: c["privateDns"].update(recordsCreatedBy="manual")),
    "resource group not an ID": (False, lambda c: c["privateDns"].update(resourceGroupId="rg-dns")),
    "zone filed under another name": (
        False,
        lambda c: c["privateDns"].update(zoneIds={"privatelink.vaultcore.azure.net": ZONE_ID}),
    ),
    "workspace not an ID": (False, lambda c: c.update(logAnalyticsWorkspaceId="law")),
    "workspace missing": (False, lambda c: c.pop("logAnalyticsWorkspaceId")),
    "reserved range not CIDR": (False, lambda c: c.update(reservedAddressSpaces=["10.0.0.0"])),
}


def declared_paths(schema, prefix=()):
    """Every field the schema names. "*" stands for the keys of a map."""
    for name, inner in schema.get("properties", {}).items():
        yield prefix + (name,)
        yield from declared_paths(inner, prefix + (name,))
    if isinstance(schema.get("additionalProperties"), dict):
        yield from declared_paths(schema["additionalProperties"], prefix + ("*",))


def used_paths(value, schema, prefix=()):
    """Every field present in `value`, named the same way."""
    if not isinstance(value, dict):
        return
    each = schema.get("additionalProperties")
    for name, inner in value.items():
        if isinstance(each, dict):
            yield from used_paths(inner, each, prefix + ("*",))
        elif inner is not None:
            yield prefix + (name,)
            yield from used_paths(inner, schema.get("properties", {}).get(name, {}), prefix + (name,))


@unittest.skipUnless(ENGINE, "needs AZS_ENGINE_BIN; scripts/check.py sets it")
class EngineAgreement(TenantCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        work = Path(temporary.name)
        # Without backend.tf, a layer can be planned with no Azure sign-in.
        for name in ("modules", "layers"):
            shutil.copytree(ROOT / name, work / name, ignore=shutil.ignore_patterns(".terraform*", "backend.tf"))
        cls.module = work / "modules" / "platform-contract"
        cls.layers = work / "layers"
        for directory in (cls.module, *sorted(p for p in cls.layers.iterdir())):
            done = cls.engine(directory, "init", "-backend=false", "-input=false")
            if done.returncode:
                raise RuntimeError(done.stderr)

    @staticmethod
    def engine(directory, command, *arguments, stdin=None):
        env = {k: v for k, v in os.environ.items() if k != "TF_DATA_DIR" and not k.startswith("TF_VAR_")}
        return subprocess.run(
            [ENGINE, command, "-no-color", *arguments],
            cwd=directory,
            env=env,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def with_values(self, directory, values, command, *arguments, **options):
        (directory / "case.tfvars.json").write_text(json.dumps(values), encoding="utf-8")
        return self.engine(directory, command, "-var-file=case.tfvars.json", *arguments, **options)

    def module_values(self, contract):
        return {"contract": contract, "region": REGION, "management_group": "corp", "required_private_dns_zones": [ZONE]}

    def azs_accepts(self, contract):
        (self.root / CONTRACT).write_text(json.dumps(contract), encoding="utf-8")  # JSON is YAML
        return not [error for error in load(self.root).errors if error.file == CONTRACT]

    def assert_survives(self, sent, kept, where):
        """Everything azs wrote reaches the layer. A type drops what it does not declare."""
        if isinstance(sent, dict):
            for key, value in sent.items():
                self.assertIn(key, kept, f"{where}.{key} was dropped")
                self.assert_survives(value, kept[key], f"{where}.{key}")
        elif isinstance(sent, list):
            self.assertEqual(sorted(map(json.dumps, sent)), sorted(map(json.dumps, kept)), where)
        else:
            self.assertEqual(sent, kept, where)

    def outputs(self, directory, values):
        done = self.with_values(directory, values, "plan", "-input=false", "-out=plan.bin")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("undeclared", done.stdout + done.stderr)
        shown = self.engine(directory, "show", "-json", "plan.bin")
        return {k: v["value"] for k, v in json.loads(shown.stdout)["planned_values"]["outputs"].items()}

    def test_every_rendered_run_reaches_its_terraform_intact(self):
        layers, blueprints = set(), set()
        for example in (EXAMPLE, FULL_EXAMPLE):
            out = self.tmp / example.name
            tenant = load(example)
            render(tenant, out)
            for run in plan_runs(tenant):
                path = out / run.id / "terraform.tfvars.json"
                if not path.is_file():
                    continue
                values = json.loads(path.read_text(encoding="utf-8"))
                with self.subTest(f"{example.name}: {run.id}"):
                    if run.layer:
                        kept = self.outputs(self.layers / run.layer, values)["inputs"]
                        self.assert_survives(values, kept, run.layer)
                        layers.add(run.layer)
                    else:
                        # A blueprint's types are its own, so only what azs promises is checked:
                        # the plan works and no value was written that the blueprint does not declare.
                        self.outputs(self.blueprint_copy(tenant.blueprints[run.blueprint]), values)
                        blueprints.add(run.blueprint)
        self.assertEqual(layers, {p.name for p in self.layers.iterdir()}, "an example is needed for each layer")
        own = {b.name for b in load_blueprints(ROOT / "blueprints")[0].values() if not b.upstream}
        self.assertLessEqual(own, blueprints, "an example is needed for each blueprint that holds Terraform")
        self.assertIn("orders-api", blueprints, "the tenant's own blueprint was not planned")

    def blueprint_copy(self, blueprint):
        copy = self.tmp / "blueprints" / blueprint.name
        if not copy.exists():
            shutil.copytree(blueprint.folder, copy, ignore=shutil.ignore_patterns(".terraform*", "backend.tf"))
            done = self.engine(copy, "init", "-backend=false", "-input=false")
            self.assertEqual(done.returncode, 0, done.stderr)
        return copy

    def test_the_rendered_contract_is_accepted_by_both(self):
        render(load(self.root), self.tmp / "out")
        path = self.tmp / "out" / "landing-zone" / "orders-prod" / "terraform.tfvars.json"
        values = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(self.azs_accepts(values["platform_contract"]))
        resolved = self.outputs(self.layers / "landing-zone", values)["resolved"]
        self.assertTrue(resolved["management_group_id"].endswith("/contoso-corp"))
        self.assertEqual(resolved["hub"]["egress_next_hop_ip"], "10.0.0.4")

    def test_same_verdict_on_each_contract(self):
        for name, (valid, change) in CASES.items():
            with self.subTest(name):
                contract = example_contract()
                change(contract)
                self.assertEqual(self.azs_accepts(contract), valid, "azs")
                done = self.with_values(self.module, self.module_values(contract), "plan", "-input=false")
                self.assertEqual(done.returncode == 0, valid, f"module\n{done.stderr}")
                if not valid:
                    self.assertIn("Invalid value for", done.stderr)

    def test_the_module_keeps_every_field_the_schema_allows(self):
        schema = json.loads((ROOT / "schemas" / "platform-contract.schema.json").read_text(encoding="utf-8"))
        contract = example_contract()
        contract["privateDns"]["zoneIds"] = {ZONE: ZONE_ID}
        declared = set(declared_paths(schema))
        self.assertEqual(set(used_paths(contract, schema)), declared, "add the new field to this fixture")

        done = self.with_values(
            self.module, self.module_values(contract), "console", stdin="jsonencode(var.contract)\n"
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        kept = json.loads(json.loads(done.stdout.strip()))
        self.assertEqual(set(used_paths(kept, schema)), declared)

    def test_only_azs_rejects_unknown_fields(self):
        contract = example_contract()
        contract["firewallIp"] = "10.0.0.4"
        self.assertFalse(self.azs_accepts(contract))
        done = self.with_values(self.module, self.module_values(contract), "plan", "-input=false")
        self.assertEqual(done.returncode, 0, done.stderr)
