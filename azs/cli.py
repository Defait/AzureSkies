"""The `azs` command line.

Exit code 0: done. 1: the configuration, plan or run is wrong. 2: bad usage.
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from azs import __version__, engine, new_tenant
from azs.documents import Issue
from azs.guard import check_plan
from azs.render import render
from azs.runs import plan_runs
from azs.tenant import load


def _parser():
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", help="print the result as JSON")
    tenant = argparse.ArgumentParser(add_help=False, parents=[output])
    tenant.add_argument("tenant", nargs="?", default=".", type=Path, help="tenant repository (default: here)")
    running = argparse.ArgumentParser(add_help=False, parents=[tenant])
    running.add_argument("--run", required=True, metavar="ID", help="a run ID from `azs runs`")
    running.add_argument("--engine", choices=("terraform", "tofu"), default="terraform")
    running.add_argument(
        "--allow", action="append", default=[], metavar="ADDRESS", help="permit destroying this; repeatable"
    )

    parser = argparse.ArgumentParser(prog="azs", description="Check, render and run AzureSkies tenant configuration.")
    parser.add_argument("--version", action="version", version=f"azs {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("validate", parents=[tenant], help="check every configuration file")
    commands.add_parser("runs", parents=[tenant], help="list what has to be applied, in order")
    commands.add_parser("blueprints", parents=[tenant], help="list what a landing zone can hold, with settings")
    rendering = commands.add_parser("render", parents=[tenant], help="write each run's variable and state files")
    rendering.add_argument("--out", type=Path, help="output folder (default: <tenant>/build)")
    rendering.add_argument("--run", action="append", metavar="ID", help="only this run; repeatable")

    planning = commands.add_parser("plan", parents=[running], help="plan one run and check what it destroys")
    planning.add_argument("--offline", action="store_true", help="plan from nothing, without signing in to Azure")
    commands.add_parser("apply", parents=[running], help="plan, check and apply one run")

    guarding = commands.add_parser("check-plan", parents=[output], help="check the JSON of a saved plan")
    guarding.add_argument("file", type=Path, help="output of `terraform show -json <plan file>`")
    guarding.add_argument("--allow", action="append", default=[], metavar="ADDRESS")

    creating = commands.add_parser("init", parents=[output], help="create a new tenant repository")
    creating.add_argument("directory", type=Path)
    creating.add_argument("--mode", choices=new_tenant.MODES, default="spoke-only")
    creating.add_argument("--name", required=True, help="short tenant name")
    creating.add_argument("--tenant-id", default=new_tenant.UNKNOWN)
    creating.add_argument("--region", required=True, help="first Azure region, such as swedencentral")
    creating.add_argument("--framework-repository", metavar="OWNER/NAME", help="used by the workflows")
    return parser


def main(argv=None):
    options = _parser().parse_args(argv)
    handler = {
        "validate": _validate,
        "runs": _runs,
        "blueprints": _blueprints,
        "render": _render,
        "plan": _plan,
        "apply": _apply,
        "check-plan": _check_plan,
        "init": _init,
    }[options.command]
    try:
        return handler(options)
    except (engine.RunError, ValueError, OSError) as error:
        if options.json:
            print(json.dumps({"ok": False, "error": str(error)}, indent=2))
        else:
            print(f"ERROR   {error}", file=sys.stderr)
        return 1


def _report(options, tenant, extra=None, lines=()):
    """Print a tenant's issues and a command's result. Return the exit code."""
    if options.json:
        result = {
            "ok": tenant.ok,
            "errors": [asdict(issue) for issue in tenant.errors],
            "warnings": [asdict(issue) for issue in tenant.warnings],
            **(extra or {}),
        }
        print(json.dumps(result, indent=2))
    else:
        for issue in tenant.warnings:
            print(f"WARNING {issue}")
        for issue in tenant.errors:
            print(f"ERROR   {issue}")
        for line in lines:
            print(line)
        if not tenant.ok:
            print(f"{len(tenant.errors)} error(s).")
    return 0 if tenant.ok else 1


def _validate(options):
    tenant = load(options.tenant)
    summary = f"OK: {len(tenant.landing_zones)} landing zone(s) are valid."
    return _report(options, tenant, lines=[summary] if tenant.ok else [])


def _state_of(run):
    if run.blocked:
        return f"blocked: {run.blocked}"
    if not run.implemented:
        return "skeleton"
    return "manual" if run.manual else "ready"


def _runs(options):
    tenant = load(options.tenant)
    runs = plan_runs(tenant) if tenant.ok else []
    width = max((len(run.id) for run in runs), default=0)
    lines = [f"{run.id.ljust(width)}  {_state_of(run)}" for run in runs]
    return _report(options, tenant, {"runs": [asdict(run) for run in runs]}, lines)


def _blueprints(options):
    tenant = load(options.tenant)
    found = [
        {
            "name": blueprint.name,
            "from": "this repository" if blueprint.local else "framework",
            "implemented": blueprint.implemented,
            "settings": {name: "required" if needed else "optional" for name, needed in blueprint.settings.items()},
            "requires": blueprint.requires,
            "upstream": blueprint.upstream,
        }
        for blueprint in sorted(tenant.blueprints.values(), key=lambda b: b.name)
    ]
    width = max((len(item["name"]) for item in found), default=0)
    lines = []
    for item in found:
        state = "ready" if item["implemented"] else "skeleton"
        settings = ", ".join(name + ("*" if kind == "required" else "") for name, kind in item["settings"].items())
        lines.append(f"{item['name'].ljust(width)}  {state.ljust(8)}  {item['from'].ljust(15)}  {settings or '-'}")
    if any("required" in item["settings"].values() for item in found):
        lines.append("* has no default, so the landing zone file must set it")
    return _report(options, tenant, {"blueprints": found}, lines)


def _render(options):
    tenant = load(options.tenant)
    files, skipped = [], []
    if tenant.ok:
        runs = plan_runs(tenant)
        for run_id in sorted(set(options.run or []) - {run.id for run in runs}):
            tenant.errors.append(Issue("", "", f"there is no run {run_id!r}"))
    if tenant.ok:
        files = render(tenant, options.out or options.tenant / "build", only=options.run)
        for run in runs:
            if options.run and run.id not in options.run:
                continue
            if run.stack or run.blocked:
                reason = run.blocked or "upstream stack not implemented yet"
                skipped.append({"run": run.id, "reason": reason})

    lines = [f"wrote   {path.as_posix()}" for path in files]
    lines += [f"skipped {item['run']}: {item['reason']}" for item in skipped]
    extra = {"files": [path.as_posix() for path in files], "skipped": skipped}
    return _report(options, tenant, extra, lines)


def _verdict(options, verdict, plan_file=None):
    if options.json:
        result = {"ok": verdict.ok, **asdict(verdict)}
        if plan_file:
            result["plan_file"] = plan_file.as_posix()
        print(json.dumps(result, indent=2))
    else:
        print(", ".join(f"{count} to {action}" for action, count in verdict.counts.items()))
        for address in verdict.allowed:
            print(f"allowed to destroy {address}")
        for address in verdict.blocked:
            print(f"BLOCKED would destroy protected {address}")
        if plan_file:
            print(f"plan    {plan_file.as_posix()}")
    return 0 if verdict.ok else 1


def _plan(options):
    binary = engine.find_engine(options.engine)
    verdict, plan_file, output = engine.plan(
        options.tenant, options.run, binary, offline=options.offline, allow=options.allow
    )
    if not options.json:
        print(output)
    return _verdict(options, verdict, plan_file)


def _apply(options):
    binary = engine.find_engine(options.engine)
    output = engine.apply(options.tenant, options.run, binary, allow=options.allow)
    print(json.dumps({"ok": True}) if options.json else output)
    return 0


def _check_plan(options):
    plan = json.loads(options.file.read_text(encoding="utf-8-sig"))
    return _verdict(options, check_plan(plan, allow=options.allow))


def _init(options):
    files = new_tenant.create(
        options.directory,
        options.mode,
        options.name,
        options.tenant_id,
        options.region,
        options.framework_repository,
    )
    tenant = load(options.directory)
    if options.json:
        todo = [asdict(issue) for issue in tenant.errors]
        print(json.dumps({"ok": True, "files": [f.as_posix() for f in files], "todo": todo}, indent=2))
    else:
        print(f"Created {len(files)} files in {options.directory.as_posix()}.")
        if tenant.errors:
            print("Still to fill in (`azs validate` repeats this):")
            for issue in tenant.errors:
                print(f"  {issue}")
    return 0
