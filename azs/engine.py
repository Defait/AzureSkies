"""Running Terraform or OpenTofu for one run."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from azs.documents import FRAMEWORK_ROOT
from azs.guard import check_plan, load_protected
from azs.render import BACKEND_FILE, VARIABLES_FILE, render
from azs.runs import plan_runs
from azs.tenant import load


class RunError(Exception):
    """The run cannot be done, or the engine failed. The message is for the user."""


def find_engine(name="terraform"):
    binary = os.environ.get("AZS_ENGINE_BIN") or shutil.which(name)
    if not binary:
        raise RunError(f"{name} not found. Install it, or set AZS_ENGINE_BIN to its path.")
    return str(Path(binary).resolve())


def plan(tenant_dir, run_id, engine, offline=False, allow=(), framework=FRAMEWORK_ROOT):
    """Plan one run and judge the result. Returns (verdict, plan file, engine output).

    `offline` plans against empty state without signing in to Azure, which
    shows what the run would create from nothing.
    """
    tenant_dir, framework = Path(tenant_dir).resolve(), Path(framework)
    tenant = load(tenant_dir, blueprints_dir=framework / "blueprints", layers_dir=framework / "layers")
    if not tenant.ok:
        raise RunError("the configuration has errors. Run `azs validate`.")
    run = _find(tenant, run_id)
    source = _terraform_dir(tenant, run, framework)
    if run.manual and not offline:
        raise RunError(f"{run_id} is run by hand with local state. Only --offline is supported here.")

    build = tenant_dir / "build"
    render(tenant, build, only={run_id})
    folder = build / run_id
    environment = {k: v for k, v in os.environ.items() if k != "TF_DATA_DIR"}

    if offline:
        # A tenant's own blueprint cannot reach the framework's modules, so they are not copied for it.
        modules = None if run.blueprint and tenant.blueprints[run.blueprint].local else framework / "modules"
        layer_dir = _copy_without_backend(source, modules, folder / "work")
        init = ["init", "-input=false", "-backend=false"]
    else:
        layer_dir = source
        environment["TF_DATA_DIR"] = str(folder / ".terraform")
        init = ["init", "-input=false", "-reconfigure", f"-backend-config={folder / BACKEND_FILE}"]

    plan_file = folder / "plan.bin"
    _call(engine, init, layer_dir, environment)
    output = _call(
        engine,
        ["plan", "-input=false", f"-var-file={folder / VARIABLES_FILE}", f"-out={plan_file}"],
        layer_dir,
        environment,
    )
    shown = _call(engine, ["show", "-json", str(plan_file)], layer_dir, environment)
    protected = load_protected(framework / "policy" / "protected-resources.yaml")
    return check_plan(json.loads(shown), protected=protected, allow=allow), plan_file, output


def apply(tenant_dir, run_id, engine, allow=(), framework=FRAMEWORK_ROOT):
    """Plan, judge and apply one run. Refuses a run that creates nothing yet."""
    tenant_dir, framework = Path(tenant_dir).resolve(), Path(framework)
    tenant = load(tenant_dir, blueprints_dir=framework / "blueprints", layers_dir=framework / "layers")
    if not tenant.ok:
        raise RunError("the configuration has errors. Run `azs validate`.")
    run = _find(tenant, run_id)
    if not run.implemented:
        raise RunError(f"{run_id} is a skeleton that creates nothing yet, so it is never applied.")
    if run.manual:
        raise RunError(f"{run_id} is run by hand.")

    verdict, plan_file, _ = plan(tenant_dir, run_id, engine, allow=allow, framework=framework)
    if not verdict.ok:
        raise RunError("the plan destroys protected resources: " + ", ".join(verdict.blocked))
    environment = {**os.environ, "TF_DATA_DIR": str(plan_file.parent / ".terraform")}
    return _call(
        engine, ["apply", "-input=false", str(plan_file)], _terraform_dir(tenant, run, framework), environment
    )


def _find(tenant, run_id):
    runs = {run.id: run for run in plan_runs(tenant)}
    if run_id not in runs:
        raise RunError(f"there is no run {run_id!r}. See `azs runs`.")
    run = runs[run_id]
    if run.stack:
        raise RunError(f"{run_id} is an upstream stack that is not implemented yet.")
    if run.blocked:
        raise RunError(f"{run_id} cannot run yet: {run.blocked}.")
    return run


def _terraform_dir(tenant, run, framework):
    """The folder of Terraform a run applies: a framework layer, or a blueprint wherever it is kept."""
    return framework / "layers" / run.layer if run.layer else tenant.blueprints[run.blueprint].folder


def _copy_without_backend(source, modules, work):
    """Copy a Terraform folder, and the shared modules two levels up from it, to where it can be changed."""
    shutil.rmtree(work, ignore_errors=True)
    ignore = shutil.ignore_patterns(".terraform", ".terraform-*", "backend.tf")
    copy = work / source.parent.name / source.name
    shutil.copytree(source, copy, ignore=ignore)
    if modules and modules.is_dir():
        shutil.copytree(modules, work / "modules", ignore=ignore)
    return copy


def _call(engine, arguments, cwd, environment):
    done = subprocess.run(
        [engine, arguments[0], "-no-color", *arguments[1:]],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode:
        raise RunError(f"{Path(engine).stem} {arguments[0]} failed:\n{done.stderr or done.stdout}")
    return done.stdout
