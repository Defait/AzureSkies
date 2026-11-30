"""Judging a plan: what it changes, and whether it destroys anything protected."""

from dataclasses import dataclass, field

import yaml

from azs.documents import FRAMEWORK_ROOT

PROTECTED_FILE = FRAMEWORK_ROOT / "policy" / "protected-resources.yaml"


@dataclass
class Verdict:
    counts: dict = field(default_factory=lambda: {"create": 0, "update": 0, "replace": 0, "delete": 0})
    blocked: list = field(default_factory=list)  # addresses of protected resources the plan destroys
    allowed: list = field(default_factory=list)  # the same, but permitted by the caller

    @property
    def ok(self):
        return not self.blocked


def load_protected(path=PROTECTED_FILE):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {"terraform": set(data["terraform"]), "arm": {name.lower() for name in data["arm"]}}


def check_plan(plan, protected=None, allow=()):
    """Judge `plan`, the parsed output of `terraform show -json <plan file>`.

    Raises ValueError for anything else, so that a wrong file can never pass.
    """
    if not isinstance(plan, dict) or "format_version" not in plan or "planned_values" not in plan:
        raise ValueError("this is not the JSON of a saved plan")
    if plan.get("errored"):
        raise ValueError("the plan finished with errors")

    protected = protected or load_protected()
    verdict = Verdict()
    for change in plan.get("resource_changes", []):
        actions = change["change"]["actions"]
        if change.get("mode") == "data" or actions in (["no-op"], ["read"]):
            continue
        destroys = "delete" in actions
        if destroys:
            verdict.counts["replace" if "create" in actions else "delete"] += 1
        elif actions[0] in verdict.counts:
            verdict.counts[actions[0]] += 1

        if destroys and _is_protected(change, protected):
            (verdict.allowed if change["address"] in allow else verdict.blocked).append(change["address"])
    return verdict


def _is_protected(change, protected):
    if change["type"] in protected["terraform"]:
        return True
    if change["type"] == "azapi_resource":
        before = change["change"].get("before") or {}
        return before.get("type", "").split("@")[0].lower() in protected["arm"]
    return False
