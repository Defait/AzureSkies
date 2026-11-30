"""Creating a tenant repository from templates/tenant."""

from pathlib import Path

from azs import __version__
from azs.documents import FRAMEWORK_ROOT

TEMPLATE = FRAMEWORK_ROOT / "templates" / "tenant"
MODES = ("spoke-only", "full")
# Left where a value is not known yet. It fails validation on purpose, so that
# `azs validate` lists what is still to be filled in.
UNKNOWN = "REPLACE_ME"


def create(directory, mode, name, tenant_id, region, framework_repository=None):
    """Write a new tenant repository into `directory` and return the files written."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    directory = Path(directory)
    if directory.exists() and any(entry.name != ".git" for entry in directory.iterdir()):
        raise ValueError(f"{directory} is not empty")

    values = {
        "name": name,
        "tenantId": tenant_id,
        "region": region,
        "frameworkVersion": __version__,
        "frameworkRepository": framework_repository or "OWNER/AzureSkies",
        "unknown": UNKNOWN,
    }
    written = []
    for source in (TEMPLATE / "common", TEMPLATE / mode):
        for path in sorted(p for p in source.rglob("*") if p.is_file()):
            text = path.read_text(encoding="utf-8")
            for key, value in values.items():
                text = text.replace("{{" + key + "}}", value)
            target = directory / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
            written.append(target)
    return written
