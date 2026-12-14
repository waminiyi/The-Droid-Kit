"""droidkit: create a new Android Compose project from The Droid Kit template.

  droidkit new MyApp --name "My App" --package com.acme.myapp
  droidkit new MyApp                     # asks for the missing values (in a terminal)
  droidkit new MyApp --tool claude --tool cursor --no-check

Steps: copy the template's tracked files into an empty folder, rename the package, theme and app name,
`git init`, `./scripts/bootstrap.sh <tools>`, then `./ag check full` (CI parity, several minutes).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__
from .scaffold import (
    DEFAULT_TEMPLATE, Identity, ScaffoldError, check_destination, default_name, default_package, find_android_sdk, scaffold,
    validate_name, validate_package, write_local_properties,
)

TOOLS = ("claude", "cursor", "copilot", "gemini")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="droidkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"droidkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="create a project in a new (or empty) folder")
    new.add_argument("dir", help="folder to create")
    new.add_argument("--name", help='app name, e.g. "My App" (default: from the folder name)')
    new.add_argument("--package", help="package / applicationId, e.g. com.acme.myapp")
    new.add_argument("--tool", action="append", choices=TOOLS, help="agent tool to set up (repeatable, default: claude)")
    new.add_argument("--template", default=DEFAULT_TEMPLATE, help="git URL or local folder of the kit (default: GitHub)")
    new.add_argument("--ref", help="branch or tag of the template")
    new.add_argument("--no-bootstrap", action="store_true", help="skip scripts/bootstrap.sh (and the check)")
    new.add_argument("--no-check", action="store_true", help="skip ./ag check full")
    new.add_argument("--yes", "-y", action="store_true", help="do not ask for confirmation")
    return parser


def _interactive() -> bool:
    return sys.stdin.isatty()


def _ask(label: str, default: str, validate) -> str:
    while True:
        answer = input(f"{label} [{default}]: ").strip() or default
        problem = validate(answer)
        if not problem:
            return answer
        print(f"  {problem}")


def resolve_identity(args: argparse.Namespace, dest: Path) -> Identity:
    """Flags first; missing values are asked in a terminal, an error otherwise."""
    name, package = args.name, args.package
    missing = [flag for flag, value in (("--name", name), ("--package", package)) if not value]
    if missing and not _interactive():
        raise ScaffoldError(f"missing {', '.join(missing)} (no terminal to ask in)")
    if not name:
        name = _ask("App name", default_name(dest), validate_name)
    if not package:
        package = _ask("Package", default_package(name), validate_package)
    for problem in (validate_name(name), validate_package(package)):
        if problem:
            raise ScaffoldError(problem)
    return Identity(name=name, package=package)


def _step(title: str) -> None:
    print(f"\n==> {title}", flush=True)


def _run(command: list[str], cwd: Path) -> int:
    return subprocess.run(command, cwd=cwd).returncode


def new(args: argparse.Namespace) -> int:
    if not shutil.which("git"):
        raise ScaffoldError("git is required")
    dest = Path(args.dir).expanduser().resolve()
    check_destination(dest)
    identity = resolve_identity(args, dest)
    tools = args.tool or ["claude"]

    print(f"Project : {dest}\nApp name: {identity.name}\nPackage : {identity.package}\n"
          f"Theme   : Theme.{identity.pascal}\nTools   : {', '.join(tools)}\nTemplate: {args.template}"
          + (f" @ {args.ref}" if args.ref else ""))
    if not args.yes and _interactive() and input("Create it? [Y/n] ").strip().lower() not in ("", "y", "yes"):
        print("Cancelled.")
        return 1

    _step("Copy and rename")
    report = scaffold(args.template, args.ref, dest, identity)
    print(f"{len(report['files'])} files copied, {len(report['changed'])} renamed, {len(report['moved'])} package folders moved")
    if report["leftovers"]:
        print("warning: the template's identity is still mentioned here (check by hand):")
        for line in report["leftovers"]:
            print(f"  {line}")

    _step("git init")
    if _run(["git", "init", "--quiet", "-b", "main"], dest) != 0:
        raise ScaffoldError("git init failed")

    _step("Android SDK (local.properties)")
    sdk = find_android_sdk()
    if write_local_properties(dest, sdk):
        print(f"sdk.dir = {sdk}")
    else:
        print("warning: no Android SDK found (ANDROID_HOME, ANDROID_SDK_ROOT or the default folder): Gradle will fail.\n"
              "  Install it with Android Studio, or write sdk.dir=<path> in local.properties.")

    if args.no_bootstrap:
        print("\nskipped: bootstrap and check (--no-bootstrap). Run ./scripts/bootstrap.sh in the project.")
    else:
        _step(f"./scripts/bootstrap.sh {' '.join(tools)}")
        if _run(["./scripts/bootstrap.sh", *tools], dest) != 0:
            print(f"\nbootstrap failed: fix what it reports, then run ./scripts/bootstrap.sh in {dest}", file=sys.stderr)
            return 1
        if args.no_check:
            print("\nskipped: ./ag check full (--no-check)")
        else:
            _step("./ag check full (all modules, may take several minutes)")
            if _run(["./ag", "check", "full"], dest) != 0:
                print(f"\ncheck failed: see the findings above and {dest}/build/agentic/last-run.log", file=sys.stderr)
                return 1

    print(f"\nDone: {dest}\nNext:\n  cd {dest}\n  git remote add origin <url>   # before the first ticket (ids are claimed on the remote)\n"
          "  git add -A && git commit -m \"chore: create project from The Droid Kit\"\n  then /sdd-specify in your agent")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return new(args)
    except ScaffoldError as error:
        print(f"droidkit: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
