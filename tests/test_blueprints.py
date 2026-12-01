"""Blueprints, workloads and the inputs azs gives a folder of Terraform."""

import shutil
import tempfile
import unittest
from pathlib import Path

from azs.inputs import PROVIDED, declared_variables
from azs.layers import load_layers
from azs.render import offer, variables
from azs.runs import plan_runs
from azs.tenant import load
from support import FULL_EXAMPLE, GATEWAY, PROD, ROOT, TenantCase, write_blueprint
from test_validate import set_value

LAYER = (
    "apiVersion: azureskies/v1\nkind: Layer\nname: {name}\ndescription: test\n"
    "implemented: false\nscope: {scope}\nneeds: {needs}\npublishes: []\n"
)


class DeclaredVariables(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "variables.tf").write_text(text, encoding="utf-8")
            return declared_variables(directory)

    def test_a_variable_without_a_default_is_needed(self):
        found = self.read(
            'variable "sku" {\n  type = string\n}\n\n'
            'variable "size" {\n  type    = number\n  default = 1\n}\n\n'
            'output "sku" {\n  value = var.sku\n}\n'
        )
        self.assertEqual(found, {"sku": True, "size": False})

    def test_nested_blocks_and_types_do_not_end_a_variable(self):
        found = self.read(
            'variable "zone" {\n  type = object({\n    name = string\n  })\n\n'
            "  validation {\n    condition     = var.zone.name != \"\"\n    error_message = \"x\"\n  }\n\n"
            "  default = null\n}\n"
        )
        self.assertEqual(found, {"zone": False})

    def test_a_default_belongs_to_its_own_variable_only(self):
        found = self.read('variable "a" {\n  type = string\n}\nvariable "b" {\n  default = "x"\n}\n')
        self.assertEqual(found, {"a": True, "b": False})

    def test_every_tf_file_is_read_and_other_files_are_not(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("one.tf", "two.tf", "notes.md"):
                (Path(directory) / name).write_text(f'variable "{name[:3]}" {{}}\n', encoding="utf-8")
            self.assertEqual(sorted(declared_variables(directory)), ["one", "two"])


class BlueprintFolders(TenantCase):
    def test_a_folder_without_a_manifest_is_refused(self):
        (self.root / "blueprints" / "orphan").mkdir()
        (self.root / "blueprints" / "orphan" / "main.tf").write_text("", encoding="utf-8")
        self.assert_error("blueprints/orphan", "", "has no blueprint.yaml")

    def test_name_must_match_the_folder(self):
        folder = write_blueprint(self.root, "queue")
        manifest = (folder / "blueprint.yaml").read_text(encoding="utf-8")
        (folder / "blueprint.yaml").write_text(manifest.replace("name: queue", "name: other"), encoding="utf-8")
        self.assert_error("blueprints/queue/blueprint.yaml", "name", "folder name")

    def test_it_needs_something_to_deploy(self):
        write_blueprint(self.root, "empty", terraform="", backend="")
        self.assert_error("blueprints/empty/blueprint.yaml", "", "nothing to deploy")

    def test_it_cannot_have_terraform_and_an_upstream_source(self):
        upstream = (
            "upstream:\n  source: https://github.com/example/stacks\n"
            f"  ref: {'a' * 40}\n  version: v1\n  stacks: [one]\n"
        )
        write_blueprint(self.root, "both", upstream)
        self.assert_error("blueprints/both/blueprint.yaml", "upstream", "would never run")
        shutil.rmtree(self.root / "blueprints" / "both")
        write_blueprint(self.root, "theirs", upstream, terraform="", backend="")
        self.assert_valid()

    def test_its_state_must_not_stay_on_one_machine(self):
        write_blueprint(self.root, "local-state", backend="")
        self.assert_error("blueprints/local-state/blueprint.yaml", "", "backend.tf")

    def test_it_cannot_take_the_name_of_a_framework_blueprint(self):
        write_blueprint(self.root, "storage")
        self.assert_error("blueprints/storage/blueprint.yaml", "name", "framework already has")
        self.assertIn("replication", load(self.root).blueprints["storage"].settings)

    def test_a_broken_blueprint_is_reported_once(self):
        write_blueprint(self.root, "queue", backend="")
        self.edit(PROD, set_value("workloads", value=[{"blueprint": "queue"}]))
        self.assertEqual([error.file for error in load(self.root).errors], ["blueprints/queue/blueprint.yaml"])

    def test_one_added_to_the_tenant_can_be_used_at_once(self):
        write_blueprint(self.root, "queue", terraform='variable "partitions" {\n  type = number\n}\n')
        self.edit(PROD, lambda zone: zone["workloads"].append({"blueprint": "queue", "settings": {"partitions": 4}}))
        tenant = load(self.root)
        self.assertEqual([str(e) for e in tenant.errors], [])
        run = next(run for run in plan_runs(tenant) if run.id == "workload/orders-prod/queue")
        self.assertEqual(run.needs, ("workload/orders-prod/orders-api",))
        self.assertEqual(variables(tenant, run), {"partitions": 4})


class Settings(TenantCase):
    def test_unknown_setting(self):
        self.edit(PROD, lambda zone: zone["workloads"][0]["settings"].update(colour="blue"))
        self.assert_error(
            PROD, "workloads[0].settings.colour", "Blueprint 'storage' takes: replication, containers"
        )

    def test_a_setting_without_a_default_must_be_given(self):
        self.edit(PROD, lambda zone: zone["workloads"][1].pop("settings"))
        self.assert_error(PROD, "workloads[1].settings", "blueprint 'orders-api' needs: plan_sku")

    def test_an_input_azs_provides_is_not_a_setting(self):
        self.edit(PROD, lambda zone: zone["workloads"][0]["settings"].update(tags={"a": "b"}))
        self.assert_error(PROD, "workloads[0].settings.tags", "unknown setting")

    def test_a_blueprint_used_twice_needs_names(self):
        self.edit(PROD, lambda zone: zone["workloads"].append({"blueprint": "storage"}))
        self.assert_error(PROD, "workloads[2].name", "'storage' is already used")
        self.edit(PROD, lambda zone: zone["workloads"][2].update(name="archive"))
        tenant = load(self.root)
        self.assertEqual([str(e) for e in tenant.errors], [])
        archive = next(run for run in plan_runs(tenant) if run.id == "workload/orders-prod/archive")
        self.assertEqual(variables(tenant, archive)["workload"], {"name": "archive", "blueprint": "storage"})
        self.assertNotIn("replication", variables(tenant, archive))  # left to the blueprint's default

    def test_field_names_are_checked_by_the_schema(self):
        self.edit(PROD, lambda zone: zone["workloads"][0].update(setings={}))
        self.assert_error(PROD, "workloads[0].setings", "unknown field")


class UpstreamSettings(TenantCase):
    example = FULL_EXAMPLE

    def test_an_upstream_blueprint_takes_no_settings_yet(self):
        self.edit(GATEWAY, lambda zone: zone["workloads"][0].update(settings={"sku": "Premium"}))
        self.assert_error(GATEWAY, "workloads[0].settings.sku", "takes no settings")


class Layers(TenantCase):
    """Layers are found by their scope, so one that is added runs without a change to azs."""

    def framework_layers(self, name, scope, needs, terraform):
        layers = self.tmp / "layers"
        shutil.copytree(ROOT / "layers", layers, ignore=shutil.ignore_patterns(".terraform*"))
        (layers / name).mkdir()
        (layers / name / "layer.yaml").write_text(LAYER.format(name=name, scope=scope, needs=needs), encoding="utf-8")
        (layers / name / "variables.tf").write_text(terraform, encoding="utf-8")
        return layers

    def test_a_second_layer_for_landing_zones_runs_for_each_of_them(self):
        layers = self.framework_layers(
            "zone-monitoring", "landing-zone", "[landing-zone]", 'variable "landing_zone" {\n  type = any\n}\n'
        )
        tenant = load(self.root, layers_dir=layers)
        self.assertEqual([str(e) for e in tenant.errors], [])
        runs = {run.id: run for run in plan_runs(tenant)}
        self.assertEqual(runs["zone-monitoring/orders-dev"].needs, ("landing-zone/orders-dev",))
        self.assertEqual(runs["workload/orders-prod/storage"].needs, ("zone-monitoring/orders-prod",))
        values = variables(tenant, runs["zone-monitoring/orders-prod"])
        self.assertEqual(list(values), ["landing_zone"])
        self.assertEqual(values["landing_zone"]["name"], "orders-prod")

    def test_a_variable_azs_cannot_fill_is_refused(self):
        layers = self.framework_layers("extra", "tenant", "[]", 'variable "colour" {\n  type = string\n}\n')
        self.assert_error("layers/extra", "colour", "azs has no value", layers_dir=layers)

    def test_a_layer_gets_config_only_when_it_reads_a_file(self):
        layers = self.framework_layers("extra", "tenant", "[]", 'variable "config" {\n  type = any\n}\n')
        self.assert_error("layers/extra", "config", "tenant, tags, state", layers_dir=layers)


class Offered(unittest.TestCase):
    def test_every_kind_of_run_is_offered_exactly_what_is_documented(self):
        tenant = load(FULL_EXAMPLE)
        offered = {}
        for run in plan_runs(tenant):
            scope = "workload" if run.blueprint else tenant.layers[run.layer].scope
            if not run.stack:
                offered.setdefault(scope, set()).update(offer(tenant, run))
        workload = next(run for run in plan_runs(load(ROOT / "examples" / "spoke-only")) if run.blueprint)
        offered["workload"] = set(offer(load(ROOT / "examples" / "spoke-only"), workload))
        self.assertEqual(offered, {scope: set(names) for scope, names in PROVIDED.items()})


if __name__ == "__main__":
    unittest.main()
