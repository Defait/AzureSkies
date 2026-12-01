"""A scratch copy of the example tenant that a test can break."""

import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from azs.tenant import load

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "spoke-only"
FULL_EXAMPLE = ROOT / "examples" / "full"

TENANT = "tenant.yaml"
CONTRACT = "contracts/platform.yaml"
PROD = "landing-zones/orders-prod.yaml"
DEV = "landing-zones/orders-dev.yaml"
GATEWAY = "landing-zones/ai-gateway-prod.yaml"
AGENTS = "landing-zones/agents-orders-prod.yaml"
ACCESS = "ai/access-contracts/orders-assistant.yaml"

BACKEND = 'terraform {\n  backend "azurerm" {}\n}\n'
TAGS_ONLY = 'variable "tags" {\n  type    = map(string)\n  default = {}\n}\n'


def write_blueprint(directory, name, manifest="", terraform=TAGS_ONLY, backend=BACKEND):
    """Write blueprints/<name>/ under `directory`. Empty `terraform` or `backend` leaves that file out."""
    folder = Path(directory) / "blueprints" / name
    folder.mkdir(parents=True, exist_ok=True)
    head = f"apiVersion: azureskies/v1\nkind: Blueprint\nname: {name}\ndescription: test\nimplemented: false\n"
    (folder / "blueprint.yaml").write_text(head + manifest, encoding="utf-8")
    for file, text in (("main.tf", terraform), ("backend.tf", backend)):
        if text:
            (folder / file).write_text(text, encoding="utf-8")
    return folder


class TenantCase(unittest.TestCase):
    example = EXAMPLE

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.root = self.tmp / "tenant"
        shutil.copytree(self.example, self.root, ignore=shutil.ignore_patterns("build"))

    def edit(self, label, change):
        path = self.root / label
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    def write(self, label, text, encoding="utf-8"):
        path = self.root / label
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)

    def assert_error(self, file, field, text="", **options):
        errors = load(self.root, **options).errors
        found = any(e.file == file and e.field == field and text in e.message for e in errors)
        self.assertTrue(found, f"expected {file}: {field}: ...{text}...\ngot {[str(e) for e in errors]}")

    def assert_valid(self, **options):
        self.assertEqual([str(e) for e in load(self.root, **options).errors], [])
