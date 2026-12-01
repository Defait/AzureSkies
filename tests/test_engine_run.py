"""`azs plan` and `azs apply` driving a real engine. Nothing here reaches Azure.

Needs Terraform or OpenTofu: set AZS_ENGINE_BIN, or run scripts/check.py.
"""

import os
import shutil
import unittest

from azs.engine import RunError, apply, plan
from support import CONTRACT, FULL_EXAMPLE, PROD, ROOT, TenantCase

ENGINE = os.environ.get("AZS_ENGINE_BIN")
RUN = "landing-zone/orders-prod"


@unittest.skipUnless(ENGINE, "needs AZS_ENGINE_BIN; scripts/check.py sets it")
class OfflinePlans(TenantCase):
    def test_offline_plan_of_a_skeleton_changes_nothing(self):
        verdict, plan_file, _ = plan(self.root, RUN, ENGINE, offline=True)
        self.assertTrue(verdict.ok)
        self.assertEqual(sum(verdict.counts.values()), 0)
        self.assertTrue(plan_file.is_file())

    def test_offline_plan_of_workloads_from_the_framework_and_from_the_tenant(self):
        for run in ("workload/orders-prod/storage", "workload/orders-prod/orders-api"):
            with self.subTest(run):
                verdict, plan_file, output = plan(self.root, run, ENGINE, offline=True)
                self.assertTrue(verdict.ok)
                self.assertTrue(plan_file.is_file())
                self.assertNotIn("undeclared", output)

    def test_the_framework_and_the_tenant_code_are_left_untouched(self):
        def files():
            kept = [*(ROOT / "layers").rglob("*"), *(ROOT / "blueprints").rglob("*")]
            return sorted(p.as_posix() for p in [*kept, *(self.root / "blueprints").rglob("*")])

        before = files()
        for run in ("bootstrap", "workload/orders-prod/storage", "workload/orders-prod/orders-api"):
            plan(self.root, run, ENGINE, offline=True)
        self.assertEqual(files(), before)

    def test_a_skeleton_is_never_applied(self):
        with self.assertRaisesRegex(RunError, "skeleton"):
            apply(self.root, RUN, ENGINE)

    def test_refusals(self):
        with self.assertRaisesRegex(RunError, "no run"):
            plan(self.root, "nope", ENGINE)
        with self.assertRaisesRegex(RunError, "by hand"):
            plan(self.root, "bootstrap", ENGINE)
        self.write(PROD, "colour: blue\n")
        with self.assertRaisesRegex(RunError, "has errors"):
            plan(self.root, RUN, ENGINE, offline=True)


@unittest.skipUnless(ENGINE, "needs AZS_ENGINE_BIN; scripts/check.py sets it")
class BlockedAndUpstream(TenantCase):
    example = FULL_EXAMPLE

    def test_upstream_stacks_and_blocked_runs_are_refused(self):
        with self.assertRaisesRegex(RunError, "upstream stack"):
            plan(self.root, "workload/ai-gateway-prod/ai-gateway/identity", ENGINE, offline=True)
        (self.root / CONTRACT).unlink()
        with self.assertRaisesRegex(RunError, "platform contract"):
            plan(self.root, "landing-zone/ai-gateway-prod", ENGINE, offline=True)


RESOURCE = 'resource "terraform_data" "keep" {\n  input = "%s"\n  triggers_replace = "%s"\n}\n'


@unittest.skipUnless(ENGINE, "needs AZS_ENGINE_BIN; scripts/check.py sets it")
class ApplyAndGuard(TenantCase):
    """A stand-in framework whose layer owns one built-in resource in local state."""

    def setUp(self):
        super().setUp()
        self.framework = self.tmp / "framework"
        for part in ("blueprints", "layers", "modules"):
            shutil.copytree(ROOT / part, self.framework / part, ignore=shutil.ignore_patterns(".terraform*"))
        self.layer = self.framework / "layers" / "landing-zone"
        (self.layer / "backend.tf").unlink()
        manifest = self.layer / "layer.yaml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace("implemented: false", "implemented: true"), encoding="utf-8"
        )
        (self.framework / "policy").mkdir()
        (self.framework / "policy" / "protected-resources.yaml").write_text(
            "terraform: [terraform_data]\narm: []\n", encoding="utf-8"
        )
        self.set_resource(RESOURCE % ("one", "1"))

    def set_resource(self, text):
        (self.layer / "resource.tf").write_text(text, encoding="utf-8")

    def apply(self, **options):
        return apply(self.root, RUN, ENGINE, framework=self.framework, **options)

    def verdict(self):
        return plan(self.root, RUN, ENGINE, framework=self.framework)[0]

    def test_the_guard_stands_between_a_plan_and_azure(self):
        self.apply()
        self.assertEqual(sum(self.verdict().counts.values()), 0)

        self.set_resource(RESOURCE % ("one", "2"))  # forces replacement
        self.assertEqual(self.verdict().blocked, ["terraform_data.keep"])
        with self.assertRaisesRegex(RunError, "destroys protected"):
            self.apply()

        self.set_resource("")  # removes it
        self.assertEqual(self.verdict().counts["delete"], 1)
        with self.assertRaisesRegex(RunError, "destroys protected"):
            self.apply()

        self.apply(allow=["terraform_data.keep"])
        self.assertEqual(sum(self.verdict().counts.values()), 0)


@unittest.skipUnless(ENGINE, "needs AZS_ENGINE_BIN; scripts/check.py sets it")
class ApplyATenantBlueprint(TenantCase):
    """The tenant's own blueprint, made to own one built-in resource in local state."""

    WORKLOAD = "workload/orders-prod/orders-api"

    def setUp(self):
        super().setUp()
        self.folder = self.root / "blueprints" / "orders-api"
        (self.folder / "backend.tf").write_text("# No backend block, so state stays in this folder.\n", encoding="utf-8")
        (self.folder / "resource.tf").write_text(
            'resource "terraform_data" "sku" {\n  input = var.plan_sku\n}\n', encoding="utf-8"
        )

    def implement(self):
        manifest = self.folder / "blueprint.yaml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace("implemented: false", "implemented: true"), encoding="utf-8"
        )

    def test_it_is_refused_until_it_is_implemented(self):
        with self.assertRaisesRegex(RunError, "skeleton"):
            apply(self.root, self.WORKLOAD, ENGINE)

    def test_it_applies_with_its_settings_and_then_has_nothing_to_change(self):
        self.implement()
        apply(self.root, self.WORKLOAD, ENGINE)
        self.assertIn('"P1v3"', (self.folder / "terraform.tfstate").read_text(encoding="utf-8"))
        self.assertEqual(sum(plan(self.root, self.WORKLOAD, ENGINE)[0].counts.values()), 0)

        self.edit(PROD, lambda zone: zone["workloads"][1]["settings"].update(plan_sku="P2v3"))
        self.assertEqual(plan(self.root, self.WORKLOAD, ENGINE)[0].counts["update"], 1)


if __name__ == "__main__":
    unittest.main()
