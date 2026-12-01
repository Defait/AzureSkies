import io
import json
import subprocess
import sys
from contextlib import redirect_stdout

from azs.cli import main
from support import CONTRACT, EXAMPLE, FULL_EXAMPLE, PROD, ROOT, TenantCase


class CliCase(TenantCase):
    def run_azs(self, *arguments):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([str(a) for a in arguments])
        return code, out.getvalue()

    def render(self, *extra):
        code, out = self.run_azs("render", self.root, "--out", self.tmp / "out", "--json", *extra)
        return code, json.loads(out)

    def break_prod(self):
        text = (self.root / PROD).read_text(encoding="utf-8")
        self.write(PROD, text + "colour: blue\n")

    def written(self, name):
        return (self.tmp / "out" / name).read_text(encoding="utf-8")

    def values(self, run):
        return json.loads(self.written(f"{run}/terraform.tfvars.json"))


class Cli(CliCase):
    def test_validate_json_when_valid(self):
        code, out = self.run_azs("validate", self.root, "--json")
        self.assertEqual((code, json.loads(out)), (0, {"ok": True, "errors": [], "warnings": []}))

    def test_validate_json_when_invalid(self):
        self.break_prod()
        code, out = self.run_azs("validate", self.root, "--json")
        self.assertEqual(code, 1)
        self.assertEqual(
            json.loads(out)["errors"], [{"file": PROD, "field": "colour", "message": "unknown field"}]
        )

    def test_runs_json(self):
        code, out = self.run_azs("runs", self.root, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["runs"][1]["id"], "landing-zone/orders-dev")

    def test_render_writes_each_run(self):
        code, result = self.render()
        self.assertEqual(code, 0)
        names = sorted(path.split("/out/")[1] for path in result["files"])
        self.assertEqual(
            names,
            [
                "bootstrap/terraform.tfvars.json",
                "landing-zone/orders-dev/backend.tfbackend",
                "landing-zone/orders-dev/terraform.tfvars.json",
                "landing-zone/orders-prod/backend.tfbackend",
                "landing-zone/orders-prod/terraform.tfvars.json",
                "workload/orders-prod/orders-api/backend.tfbackend",
                "workload/orders-prod/orders-api/terraform.tfvars.json",
                "workload/orders-prod/storage/backend.tfbackend",
                "workload/orders-prod/storage/terraform.tfvars.json",
            ],
        )
        values = self.values("landing-zone/orders-prod")
        self.assertEqual(
            sorted(values), ["landing_zone", "platform_contract", "required_private_dns_zones", "tags"]
        )
        self.assertEqual(values["tags"], {"ManagedBy": "azureskies", "Workload": "orders"})
        self.assertEqual(values["landing_zone"]["network"], {"addressSpace": "10.20.0.0/24"})
        self.assertEqual(values["platform_contract"]["kind"], "PlatformContract")
        self.assertNotIn("budget", self.values("landing-zone/orders-dev")["landing_zone"])
        self.assertEqual(self.values("bootstrap")["state"]["container"], "tfstate")

    def test_a_workload_gets_the_inputs_it_declares_and_its_settings(self):
        self.render()
        values = self.values("workload/orders-prod/storage")
        self.assertEqual(sorted(values), ["containers", "landing_zone", "replication", "tags", "workload"])
        self.assertEqual(values["workload"], {"name": "storage", "blueprint": "storage"})
        self.assertEqual((values["replication"], values["containers"]), ("GRS", ["invoices", "exports"]))
        self.assertNotIn("workloads", values["landing_zone"])
        self.assertEqual(
            sorted(self.values("workload/orders-prod/orders-api")),
            ["landing_zone", "plan_sku", "platform_contract", "tags"],
        )
        zones = self.values("landing-zone/orders-prod")["required_private_dns_zones"]
        self.assertEqual(zones, ["privatelink.blob.core.windows.net"])

    def test_blueprints_lists_settings_and_where_each_comes_from(self):
        code, out = self.run_azs("blueprints", self.root, "--json")
        found = {item["name"]: item for item in json.loads(out)["blueprints"]}
        self.assertEqual(code, 0)
        self.assertEqual(sorted(found), ["agent-spoke", "ai-gateway", "orders-api", "storage"])
        self.assertEqual(found["orders-api"]["from"], "this repository")
        self.assertEqual(found["orders-api"]["settings"], {"plan_sku": "required", "always_on": "optional"})
        self.assertEqual(found["ai-gateway"]["upstream"]["version"], "v1.0.3")
        _, text = self.run_azs("blueprints", self.root)
        self.assertIn("plan_sku*", text)

    def test_each_run_has_its_own_state_key(self):
        self.render()
        self.assertEqual(
            self.written("landing-zone/orders-prod/backend.tfbackend"),
            'subscription_id      = "00000000-0000-0000-0000-0000000000cc"\n'
            'resource_group_name  = "rg-azureskies-state"\n'
            'storage_account_name = "stcontosotfstate"\n'
            'container_name       = "tfstate"\n'
            'key                  = "landing-zone/orders-prod.tfstate"\n'
            "use_azuread_auth     = true\n",
        )

    def test_render_is_repeatable(self):
        path = self.tmp / "out" / "landing-zone" / "orders-prod" / "terraform.tfvars.json"
        self.render()
        first = path.read_bytes()
        self.render()
        self.assertEqual(path.read_bytes(), first)
        self.assertNotIn(b"\r", first)

    def test_render_defaults_to_the_tenant_build_folder(self):
        self.run_azs("render", self.root)
        self.assertTrue((self.root / "build/landing-zone/orders-dev/terraform.tfvars.json").is_file())

    def test_render_writes_nothing_when_invalid(self):
        self.break_prod()
        code, _ = self.render()
        self.assertEqual(code, 1)
        self.assertFalse((self.tmp / "out").exists())

    def test_render_one_run(self):
        code, result = self.render("--run", "landing-zone/orders-dev")
        self.assertEqual((code, len(result["files"])), (0, 2))

    def test_render_unknown_run(self):
        code, result = self.render("--run", "nope")
        self.assertEqual(code, 1)
        self.assertIn("nope", result["errors"][0]["message"])
        self.assertFalse((self.tmp / "out").exists())

    def test_check_plan_refuses_a_file_that_is_not_a_plan(self):
        self.write("state.json", '{"format_version": "1.0", "values": {}}')
        code, out = self.run_azs("check-plan", self.root / "state.json", "--json")
        self.assertEqual(code, 1)
        self.assertIn("not the JSON of a saved plan", json.loads(out)["error"])

    def test_runs_as_a_module(self):
        done = subprocess.run(
            [sys.executable, "-m", "azs", "validate", str(EXAMPLE)], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("2 landing zone(s)", done.stdout)


class CliFull(CliCase):
    example = FULL_EXAMPLE

    def test_render_says_what_it_skipped(self):
        code, result = self.render()
        self.assertEqual(code, 0)
        skipped = {item["run"]: item["reason"] for item in result["skipped"]}
        self.assertIn("workload/ai-gateway-prod/ai-gateway/identity", skipped)
        self.assertEqual(self.values("platform-connectivity")["config"]["subscriptionId"][-2:], "aa")
        self.assertNotIn("kind", self.values("platform-connectivity")["config"])
        zones = self.values("landing-zone/agents-orders-prod")["required_private_dns_zones"]
        self.assertIn("privatelink.swedencentral.azurecontainerapps.io", zones)

    def test_render_before_the_contract_is_published(self):
        (self.root / CONTRACT).unlink()
        code, result = self.render()
        self.assertEqual(code, 0)
        self.assertTrue((self.tmp / "out/platform-management/terraform.tfvars.json").is_file())
        self.assertFalse((self.tmp / "out/landing-zone").exists())
        reasons = {item["run"]: item["reason"] for item in result["skipped"]}
        self.assertIn("platform contract", reasons["landing-zone/ai-gateway-prod"])
