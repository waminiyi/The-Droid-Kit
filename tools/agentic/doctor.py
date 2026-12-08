#!/usr/bin/env python3
"""Environment checks and git hook setup for the agentic kit.

  ./ag doctor            one line per check: ok / WARN / FAIL (exit 1 on FAIL). Run it first on a fresh clone.
  ./ag hooks install     point git at the versioned hooks (tools/hooks): the pre-commit guard
  ./ag hooks status
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, config, git  # noqa: E402

HOOKS_DIR = "tools/hooks"
OK, WARN, FAIL = "ok  ", "WARN", "FAIL"


def run(*cmd: str) -> tuple[int, str]:
    try:
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return 127, ""
    return result.returncode, (result.stdout + result.stderr).strip()


def hooks_installed() -> bool:
    return (git("config", "--get", "core.hooksPath") or [""])[0] == HOOKS_DIR


def install_hooks() -> str:
    for hook in (ROOT / HOOKS_DIR).iterdir():
        hook.chmod(hook.stat().st_mode | 0o111)
    code, out = run("git", "config", "core.hooksPath", HOOKS_DIR)
    if code != 0:
        raise SystemExit(f"could not set core.hooksPath: {out}")
    return f"git hooks enabled ({HOOKS_DIR}): pre-commit runs `./ag guard --staged`"


# ------------------------------------------------------------------ checks

def check_python() -> tuple[str, str]:
    if sys.version_info < (3, 10):
        return FAIL, f"python {sys.version.split()[0]}: 3.10+ required"
    return OK, f"python {sys.version.split()[0]}, PyYAML available"


def check_uv() -> tuple[str, str]:
    return (OK, "uv found (MCP server and ./ag fall back to it)") if shutil.which("uv") else (
        WARN, "uv not found: the design-system MCP server needs it unless PyYAML is installed system-wide")


def check_java() -> tuple[str, str]:
    code, out = run("java", "-version")
    match = re.search(r'version "(\d+)', out)
    if code != 0 or not match:
        return FAIL, "java not found (JDK 17+ needed to run Gradle)"
    return (OK if int(match.group(1)) >= 17 else FAIL), f"java {match.group(1)}" + ("" if int(match.group(1)) >= 17 else " (17+ needed)")


def check_gradle_wrapper() -> tuple[str, str]:
    return (OK, "gradle wrapper present") if (ROOT / "gradlew").is_file() else (FAIL, "gradlew missing")


def check_hooks() -> tuple[str, str]:
    return (OK, "pre-commit guard enabled") if hooks_installed() else (
        WARN, "git hooks not enabled: run ./ag hooks install (CI still runs the guard)")


def check_generated() -> tuple[str, str]:
    import init_tools
    tools = init_tools.detect_tools()
    if not tools and (ROOT / ".mcp.json").exists():
        tools = ["claude"]
    if not tools:
        return WARN, "no agent tool configured: run ./ag init <claude|cursor|copilot|gemini>"
    problems = init_tools.drift(tools)
    if problems:
        return WARN, f"{problems[0]} (+{len(problems) - 1} more): run ./ag init {' '.join(tools)}" if len(problems) > 1 else \
            f"{problems[0]}: run ./ag init {' '.join(tools)}"
    return OK, f"commands and MCP config up to date for {', '.join(tools)}"


def check_catalog() -> tuple[str, str]:
    code, out = run(sys.executable, str(ROOT / "tools/design_system/extract.py"), "--check")
    return (OK, "design-system catalog up to date") if code == 0 else (
        FAIL, "design-system catalog stale or undocumented API: run ./ag ds  " + out.splitlines()[0][:80] if out else "run ./ag ds")


def check_tickets() -> tuple[str, str]:
    code, out = run(sys.executable, str(ROOT / "tools/tickets/tickets.py"), "ticket", "validate")
    return (OK, "tickets valid") if code == 0 else (FAIL, "tickets invalid: " + out.splitlines()[0][:100])


def check_codegraph() -> tuple[str, str]:
    if (ROOT / ".codegraph").is_dir():
        return OK, "CodeGraph index present"
    if shutil.which("codegraph"):
        return WARN, "CodeGraph installed but not indexed: codegraph init -i"
    return WARN, "CodeGraph not installed: agents fall back to ./ag find and rg (works, but more tokens). See docs/agentic"


def check_remote() -> tuple[str, str]:
    if not git("remote"):
        return WARN, "no git remote: CI and the PR-base comparison of the guard are unavailable"
    if not git("rev-parse", "--verify", "--quiet", "origin/main"):
        return WARN, "origin/main not fetched: git fetch origin (the changed-files base falls back to the last green run)"
    return OK, "origin/main available"


def check_project_memory() -> tuple[str, str]:
    path = ROOT / ".agents/memory/project.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    prose = re.sub(r"`[^`\n]*`", "", text)  # `<Screen>ViewModel` in a code span is a naming pattern, not a placeholder
    placeholders = re.findall(r"<[A-Za-z][^<>\n]{0,40}>", prose)
    if not text:
        return FAIL, ".agents/memory/project.md missing"
    return (OK, "project.md filled in") if not placeholders else (
        WARN, f"project.md still has {len(placeholders)} placeholder(s), e.g. {placeholders[0]}: agents read it as fact")


def check_baselines() -> tuple[str, str]:
    total = 0
    for path in ROOT.rglob("*baseline.xml"):
        if "build" in path.parts:
            continue
        total += len(re.findall(r"<ID>|<issue\b", path.read_text(encoding="utf-8")))
    return (OK, "no baselined findings") if total == 0 else (WARN, f"{total} baselined finding(s): migrate them, never add")


def check_ci() -> tuple[str, str]:
    workflows = list((ROOT / ".github/workflows").glob("*.y*ml"))
    return (OK, f"{len(workflows)} CI workflow(s)") if workflows else (WARN, "no CI workflow: nothing enforces the harness server-side")


def check_codeowners() -> tuple[str, str]:
    path = ROOT / ".github/CODEOWNERS"
    active = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")] if path.is_file() else []
    return (OK, "CODEOWNERS protects the rules") if active else (
        WARN, ".github/CODEOWNERS has no active rule: an agent can rewrite the guard and merge it. Fill in an owner")


def check_budget() -> tuple[str, str]:
    import budget
    measured, rules = budget.measure(), budget.limits()
    total = sum(f["tokens"] for f in measured["always_on"].values())
    found = budget.problems(measured, rules)
    return (OK, f"always-on context ~{total} tokens (budget {rules['always_on_tokens']})") if not found else (WARN, found[0])


def check_docs() -> tuple[str, str]:
    import doccheck
    found = doccheck.run()
    return (OK, "docs agree with the tooling") if not found else (WARN, f"{found[0]} (+{len(found) - 1} more): ./ag docs --check")


CHECKS = [check_python, check_uv, check_java, check_gradle_wrapper, check_hooks, check_generated, check_catalog,
          check_tickets, check_budget, check_docs, check_project_memory, check_baselines, check_codegraph, check_remote, check_ci, check_codeowners]


def doctor(as_json: bool) -> int:
    results = []
    for check in CHECKS:
        try:
            level, message = check()
        except Exception as error:  # noqa: BLE001 - a broken check must not hide the others
            level, message = FAIL, f"{check.__name__} crashed: {error}"
        results.append((level.strip(), check.__name__.removeprefix("check_"), message))
    if as_json:
        print(json.dumps([{"level": l, "check": c, "message": m} for l, c, m in results], indent=1))
    else:
        for level, name, message in results:
            print(f"{level:<4} {name:<15} {message}")
        fails = sum(1 for r in results if r[0] == "FAIL")
        warns = sum(1 for r in results if r[0] == "WARN")
        print(f"doctor: {fails} failure(s), {warns} warning(s)")
    return 1 if any(r[0] == "FAIL" for r in results) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("doctor")
    d.add_argument("--json", action="store_true")
    h = sub.add_parser("hooks")
    h.add_argument("action", choices=["install", "status"])
    args = parser.parse_args()
    if args.command == "doctor":
        return doctor(args.json)
    if args.action == "install":
        print(install_hooks())
    else:
        print("enabled" if hooks_installed() else "not enabled (./ag hooks install)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
