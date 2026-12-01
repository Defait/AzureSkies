"""The blueprint registry: each blueprints/<name>/ folder is one type of workload.

Blueprints come from the framework and from the tenant repository's own
blueprints/ folder. A blueprint holds its Terraform, or names an upstream
repository that does.
"""

from dataclasses import dataclass
from pathlib import Path

from azs.documents import Issue, read
from azs.inputs import PROVIDED, declared_variables, has_terraform

MANIFEST = "blueprint.yaml"


@dataclass(frozen=True)
class Blueprint:
    name: str
    folder: Path
    local: bool  # kept in the tenant repository rather than the framework
    implemented: bool
    requires: dict
    upstream: dict | None  # source, ref, version and stacks, when the Terraform is not in the folder
    variables: dict  # name -> True if it has no default

    @property
    def settings(self):
        """The variables a landing zone file sets: every one azs does not provide itself."""
        return {name: needed for name, needed in self.variables.items() if name not in PROVIDED["workload"]}


def load_blueprints(framework_dir, tenant_dir=None):
    """Return ({name: Blueprint}, issues, names of blueprints that have errors)."""
    blueprints, issues, broken = {}, [], set()
    for directory, local in ((framework_dir, False), (tenant_dir, True)):
        if not directory or not Path(directory).is_dir():
            continue
        for folder in sorted(p for p in Path(directory).iterdir() if p.is_dir()):
            label = f"blueprints/{folder.name}/{MANIFEST}"
            if folder.name in blueprints or folder.name in broken:
                issues.append(Issue(label, "name", "the framework already has a blueprint of this name"))
                continue
            blueprint, problems = _load(folder, label, local)
            issues += problems
            if blueprint and not problems:
                blueprints[folder.name] = blueprint
            else:
                broken.add(folder.name)
    return blueprints, issues, broken


def _load(folder, label, local):
    if not (folder / MANIFEST).is_file():
        # Refuse rather than skip, so that a folder of Terraform is never silently left out.
        return None, [Issue(f"blueprints/{folder.name}", "", f"has no {MANIFEST}")]
    document, issues = read(folder / MANIFEST, label, "blueprint")
    if not document:
        return None, issues
    if document["name"] != folder.name:
        return None, [Issue(label, "name", "does not match the folder name")]

    upstream, own = document.get("upstream"), has_terraform(folder)
    if upstream and own:
        issues.append(Issue(label, "upstream", "the folder also holds Terraform, which would never run"))
    elif not upstream and not own:
        issues.append(Issue(label, "", "has nothing to deploy: add Terraform files or an upstream source"))
    elif own and not (folder / "backend.tf").is_file():
        message = 'needs a backend.tf holding `terraform { backend "azurerm" {} }`, or its state stays on one machine'
        issues.append(Issue(label, "", message))

    blueprint = Blueprint(
        name=document["name"],
        folder=folder,
        local=local,
        implemented=document["implemented"],
        requires=document.get("requires", {}),
        upstream=upstream,
        variables=declared_variables(folder),
    )
    return blueprint, issues
