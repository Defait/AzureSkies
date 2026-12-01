#!/usr/bin/env python3
"""Format, validate and test every module, layer and blueprint, then test azs. Needs no Azure access.

    python scripts/check.py                  # Terraform
    python scripts/check.py --engine tofu    # OpenTofu
"""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# examples/ holds blueprints kept in a tenant repository.
CODE_DIRS = ("modules", "layers", "blueprints", "examples")
NOT_SOURCE = ("tests", "build")  # build/ is what `azs render` and `azs plan` write
PIN_FILES = {"terraform": ".terraform-version", "tofu": ".opentofu-version"}
MINIMUM = (1, 13, 0)  # keep in step with required_version


def module_dirs():
    found = set()
    for name in CODE_DIRS:
        for file in (ROOT / name).rglob("*.tf"):
            relative = file.relative_to(ROOT)
            if not any(part.startswith(".terraform") or part in NOT_SOURCE for part in relative.parts):
                found.add(file.parent)
    return sorted(found)


def engine_version(binary):
    out = subprocess.run([binary, "version", "-json"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["terraform_version"]


def run(binary, args, cwd, env=None):
    print(f"\n$ {Path(binary).stem} {' '.join(args)}   [{cwd.relative_to(ROOT).as_posix()}]", flush=True)
    return subprocess.run([binary, *args], cwd=cwd, env=env).returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=PIN_FILES, default="terraform")
    parser.add_argument("--binary", help="path to the engine, if it is not on PATH")
    options = parser.parse_args()

    if not all(importlib.util.find_spec(name) for name in ("jsonschema", "yaml")):
        sys.exit("Python packages are missing. Run: python -m pip install -r requirements.txt")

    # Absolute, because each command runs inside the folder it checks.
    binary = str(Path(options.binary).resolve()) if options.binary else shutil.which(options.engine)
    if not binary:
        sys.exit(f"{options.engine} not found on PATH. Install it or pass --binary.")

    version = engine_version(binary)
    pinned = (ROOT / PIN_FILES[options.engine]).read_text().strip()
    if tuple(int(n) for n in version.split("-")[0].split(".")) < MINIMUM:
        sys.exit(f"{options.engine} {version} is too old. Install {pinned}.")
    if version != pinned:
        print(f"Note: running {options.engine} {version}; CI uses {pinned}.")

    modules = module_dirs()
    if not modules:
        sys.exit("No modules found, so nothing was checked.")

    failures = []
    for name in CODE_DIRS:
        directory = ROOT / name
        if directory.is_dir() and not run(binary, ["fmt", "-check", "-diff", "-recursive"], directory):
            failures.append(f"{name}: fmt")

    for module in modules:
        label = module.relative_to(ROOT).as_posix()
        # One data directory per engine, so switching engines does not reuse downloads.
        env = {**os.environ, "TF_DATA_DIR": str(module / f".terraform-{options.engine}")}
        steps = [["init", "-backend=false", "-input=false"], ["validate"]]
        if (module / "tests").is_dir():
            steps.append(["test"])
        for step in steps:
            if not run(binary, step, module, env):
                failures.append(f"{label}: {step[0]}")
                break

    print("\n$ python -m unittest discover -s tests", flush=True)
    env = {**os.environ, "AZS_ENGINE_BIN": binary, "PYTHONDONTWRITEBYTECODE": "1"}
    if subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, env=env).returncode:
        failures.append("tests: python")

    print()
    if failures:
        print("FAILED:", *failures, sep="\n  ")
        return 1
    print(f"OK: {len(modules)} module(s) and the Python tests passed on {options.engine} {version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
