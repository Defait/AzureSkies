import json
import tempfile
import unittest
from pathlib import Path

from azs.blueprints import load_blueprints
from azs.layers import load_layers
from azs.runs import plan_runs
from azs.tenant import load
from support import CONTRACT, EXAMPLE, FULL_EXAMPLE, ROOT, TenantCase

PLATFORM = ["platform-management", "platform-connectivity", "platform-governance"]


class Registry(unittest.TestCase):
    def setUp(self):
        self.layers, issues = load_layers(ROOT / "layers")
        self.assertEqual([str(i) for i in issues], [])

    def test_every_layer_folder_is_registered(self):
        self.assertEqual(sorted(self.layers), sorted(p.name for p in (ROOT / "layers").iterdir() if p.is_dir()))

    def test_needs_come_first(self):
        order = list(self.layers)
        for layer in self.layers.values():
            for need in layer.needs:
                self.assertLess(order.index(need), order.index(layer.name))

    def test_only_manual_layers_lack_a_backend(self):
        for layer in self.layers.values():
            self.assertEqual((ROOT / "layers" / layer.name / "backend.tf").is_file(), not layer.manual, layer.name)

    def test_a_switchable_layer_has_a_schema_of_its_name(self):
        for layer in self.layers.values():
            if layer.config:
                self.assertTrue((ROOT / "schemas" / f"{layer.name}.schema.json").is_file(), layer.name)

    def test_every_blueprint_folder_is_valid(self):
        blueprints, issues, _ = load_blueprints(ROOT / "blueprints")
        self.assertEqual([str(i) for i in issues], [])
        self.assertEqual(sorted(blueprints), sorted(p.name for p in (ROOT / "blueprints").iterdir() if p.is_dir()))

    def test_circles_and_unknown_needs_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, needs in (("a", "[b]"), ("b", "[a, ghost]")):
                folder = Path(directory) / name
                folder.mkdir()
                (folder / "layer.yaml").write_text(
                    f"apiVersion: azureskies/v1\nkind: Layer\nname: {name}\ndescription: x\n"
                    f"implemented: false\nscope: tenant\nneeds: {needs}\npublishes: []\n",
                    encoding="utf-8",
                )
            _, issues = load_layers(Path(directory))
        messages = " ".join(i.message for i in issues)
        self.assertIn("no layer 'ghost'", messages)
        self.assertIn("circle", messages)


def by_id(path):
    tenant = load(path)
    assert tenant.ok, tenant.errors
    return {run.id: run for run in plan_runs(tenant)}


class Runs(unittest.TestCase):
    def test_spoke_only_has_no_platform_runs(self):
        self.assertEqual(
            list(by_id(EXAMPLE)),
            [
                "bootstrap",
                "landing-zone/orders-dev",
                "landing-zone/orders-prod",
                "workload/orders-prod/storage",
                "workload/orders-prod/orders-api",
            ],
        )

    def test_workloads_follow_their_landing_zone_in_the_order_listed(self):
        runs = by_id(EXAMPLE)
        self.assertEqual(runs["workload/orders-prod/storage"].needs, ("landing-zone/orders-prod",))
        self.assertEqual(runs["workload/orders-prod/orders-api"].needs, ("workload/orders-prod/storage",))
        self.assertEqual(runs["workload/orders-prod/orders-api"].blueprint, "orders-api")

    def test_every_run_follows_what_it_needs(self):
        order = list(by_id(FULL_EXAMPLE))
        for run in by_id(FULL_EXAMPLE).values():
            for need in run.needs:
                self.assertLess(order.index(need), order.index(run.id))

    def test_full_platform_composes_down_to_access(self):
        runs = by_id(FULL_EXAMPLE)
        self.assertEqual(list(runs)[:4], ["bootstrap", *PLATFORM])
        self.assertEqual(list(runs["landing-zone/ai-gateway-prod"].needs), PLATFORM)
        gateway = "workload/ai-gateway-prod/ai-gateway"
        self.assertEqual(runs[f"{gateway}/identity"].needs, ("landing-zone/ai-gateway-prod",))
        self.assertEqual(runs[f"{gateway}/network"].needs, (f"{gateway}/identity",))
        self.assertEqual(
            runs["access-contract/orders-assistant"].needs,
            (f"{gateway}/llm-backend-onboarding", "workload/agents-orders-prod/agent-spoke/infra-terraform"),
        )

    def test_nothing_is_implemented_yet(self):
        self.assertFalse([run.id for run in by_id(FULL_EXAMPLE).values() if run.implemented])


class BlockedRuns(TenantCase):
    example = FULL_EXAMPLE

    def test_without_a_contract_everything_downstream_waits(self):
        (self.root / CONTRACT).unlink()
        runs = by_id(self.root)
        self.assertEqual(runs["platform-governance"].blocked, "")
        self.assertIn("platform contract", runs["landing-zone/ai-gateway-prod"].blocked)
        self.assertIn("platform contract", runs["workload/ai-gateway-prod/ai-gateway/identity"].blocked)
        self.assertIn("waiting for", runs["access-contract/orders-assistant"].blocked)
        json.dumps([run.blocked for run in runs.values()])
