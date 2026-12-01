import re
import tempfile
import unittest
from pathlib import Path

import yaml

from azs import __version__, new_tenant
from azs.tenant import load

GUID = "00000000-0000-0000-0000-0000000000{:02x}"
# What a person would fill in, by field name.
ANSWERS = {
    "tenantId": GUID.format(0),
    "subscriptionId": GUID.format(0xAA),
    "storageAccount": "stnorthwindstate",
    "corp": "/providers/Microsoft.Management/managementGroups/corp",
    "parentManagementGroupId": "/providers/Microsoft.Management/managementGroups/root",
    "hubVnetId": "/subscriptions/s/resourceGroups/r/providers/Microsoft.Network/virtualNetworks/v",
    "egressNextHopIp": "10.0.0.4",
    "resourceGroupId": "/subscriptions/s/resourceGroups/r",
    "logAnalyticsWorkspaceId": "/subscriptions/s/resourceGroups/r/providers/Microsoft.OperationalInsights/workspaces/w",
    "addressSpace": "10.0.0.0/16",
}


class NewTenant(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "tenant"

    def create(self, mode, tenant_id=new_tenant.UNKNOWN):
        return new_tenant.create(self.root, mode, "northwind", tenant_id, "swedencentral", "acme/AzureSkies")

    def fill_in(self):
        for path in self.root.rglob("*.yaml"):
            lines = path.read_text(encoding="utf-8").split("\n")
            for index, line in enumerate(lines):
                if new_tenant.UNKNOWN in line:
                    key = line.split(":")[0].strip()
                    answer = ANSWERS.get(key, "10.0.0.0/16")  # the bare list item is a reserved range
                    lines[index] = line.replace(new_tenant.UNKNOWN, answer)
            path.write_text("\n".join(lines), encoding="utf-8")

    def check_mode(self, mode):
        files = self.create(mode)
        for path in files:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?<!\$)\{\{\w+\}\}", path.name)
            if path.suffix in (".yaml", ".yml"):
                yaml.safe_load(path.read_text(encoding="utf-8"))

        unfilled = load(self.root).errors
        self.assertTrue(unfilled)
        self.assertEqual([str(e) for e in unfilled if new_tenant.UNKNOWN not in e.message], [])

        self.fill_in()
        tenant = load(self.root)
        self.assertEqual([str(e) for e in tenant.errors], [])
        return tenant

    def test_spoke_only(self):
        tenant = self.check_mode("spoke-only")
        self.assertFalse(tenant.platform)
        self.assertFalse(tenant.contract["permissions"]["canWriteToHub"])

    def test_full(self):
        tenant = self.check_mode("full")
        self.assertEqual(len(tenant.platform), 3)
        self.assertIsNone(tenant.contract)

    def test_workflows_are_pinned_to_this_version(self):
        self.create("spoke-only")
        for name, workflow in (("plan.yml", "tenant-plan.yml"), ("apply.yml", "tenant-apply.yml")):
            text = (self.root / ".github" / "workflows" / name).read_text(encoding="utf-8")
            job = next(iter(yaml.safe_load(text)["jobs"].values()))
            self.assertEqual(job["uses"], f"acme/AzureSkies/.github/workflows/{workflow}@v{__version__}")
            self.assertEqual(job["with"]["framework-ref"], f"v{__version__}")

    def test_skills_have_a_name_and_a_description(self):
        self.create("spoke-only")
        skills = list((self.root / ".claude" / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 6)
        for path in skills:
            front = yaml.safe_load(re.split(r"^---$", path.read_text(encoding="utf-8"), flags=re.M)[1])
            self.assertEqual(front["name"], path.parent.name)
            self.assertTrue(front["description"])

    def test_a_folder_with_content_is_left_alone(self):
        self.root.mkdir()
        (self.root / "notes.txt").write_text("keep me", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.create("spoke-only")
        self.assertEqual([p.name for p in self.root.iterdir()], ["notes.txt"])

    def test_a_fresh_git_folder_is_fine(self):
        (self.root / ".git").mkdir(parents=True)
        self.assertTrue(self.create("full"))
