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

    def test_the_framework_checkout_is_left_untouched(self):
        before = sorted(p.as_posix() for p in (ROOT / "layers").rglob("*"))
        plan(self.root, "bootstrap", ENGINE, offline=True)
        self.assertEqual(sorted(p.as_posix() for p in (ROOT / "layers").rglob("*")), before)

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
            plan(self.root, "workload/ai-gateway-prod/identity", ENGINE, offline=True)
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


if __name__ == "__main__":
    unittest.main()
