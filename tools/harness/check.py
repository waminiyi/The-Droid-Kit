#!/usr/bin/env python3
"""Quality harness: run Gradle quality tasks on changed modules and print a compact findings list.

  ./ag check fast|verify|full [--all] [--module :feature:login] [--max 30] [--dry-run]
  fast = detekt + Android Lint · verify = fast + unit tests · full = verify + assemble, all modules

Why: raw Gradle output costs thousands of tokens. This prints one line per finding
(`file:line [rule] message`), parsed from detekt / Android Lint / JUnit reports and compiler errors.
Full log: build/agentic/last-run.log · machine-readable: build/agentic/last-run.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, change_scope, config, mark_green, rel, resolve_base  # noqa: E402
from scope import affected_modules, module_of as _module_of  # noqa: E402

OUT_DIR = ROOT / "build" / "agentic"
GLOBAL_PATHS = ("gradle/", "build-logic/", "config/", "settings.gradle", "build.gradle", "gradle.properties")
JVM_TASK_MAP = {"testDebugUnitTest": "test", "lintDebug": None, "assembleDebug": "assemble"}
PRE_STEPS = {
    "no-bang": ["tools/harness/no_bang.py"],
    "ds-check": ["tools/design_system/extract.py", "--check"],
    "tickets-validate": ["tools/tickets/tickets.py", "ticket", "validate"],
    "ds-trace": ["tools/tickets/tickets.py", "task", "trace"],
    "docs-check": ["tools/agentic/doccheck.py"],
    "budget": ["tools/agentic/budget.py"],
}


@dataclass
class Finding:
    tool: str
    file: str
    line: int
    rule: str
    message: str
    severity: str = "error"

    def render(self) -> str:
        location = f"{self.file}:{self.line}" if self.line else self.file
        return f"{location} [{self.rule}] {self.message}"


# ------------------------------------------------------------------ modules

def module_of(path: str) -> str | None:
    return _module_of(path, ROOT)


def is_android(module: str) -> bool:
    directory = ROOT / module.strip(":").replace(":", "/")
    build = next((p for p in (directory / "build.gradle.kts", directory / "build.gradle") if p.exists()), None)
    text = build.read_text(encoding="utf-8") if build else ""
    return bool(re.search(r"android[.\-_](library|application)|com\.android\.|agentic\.android", text))


def gradle_tasks(tasks: list[str], modules: list[str] | None) -> list[str]:
    if modules is None:
        return tasks
    result = []
    for module in modules:
        android = is_android(module)
        for task in tasks:
            mapped = task if android else JVM_TASK_MAP.get(task, task)
            if mapped:
                result.append(f"{module}:{mapped}")
    return result


# ------------------------------------------------------------------ report parsers

def _recent(pattern: str, since: float) -> list[Path]:
    return [p for p in ROOT.glob(pattern) if p.is_file() and p.stat().st_mtime >= since and "node_modules" not in p.parts]


def _rel_file(name: str) -> str:
    name = re.sub(r"^file:(//)?", "", name)
    return rel(Path(name)) if os.path.isabs(name) else name


def parse_detekt(path: Path) -> list[Finding]:
    findings = []
    for file_node in ET.parse(path).getroot().iter("file"):
        for error in file_node.iter("error"):
            rule = error.get("source", "").replace("detekt.", "")
            findings.append(Finding("detekt", _rel_file(file_node.get("name", "")), int(error.get("line", 0) or 0),
                                    rule, error.get("message", "").strip(), error.get("severity", "warning")))
    return findings


def parse_lint(path: Path) -> tuple[list[Finding], int]:
    findings, warnings = [], 0
    for issue in ET.parse(path).getroot().iter("issue"):
        severity = issue.get("severity", "Warning")
        if severity not in ("Error", "Fatal"):
            warnings += 1
            continue
        location = issue.find("location")
        file_name = _rel_file(location.get("file", "")) if location is not None else "?"
        line = int(location.get("line", 0) or 0) if location is not None else 0
        findings.append(Finding("lint", file_name, line, issue.get("id", "?"), issue.get("message", ""), severity.lower()))
    return findings, warnings


def parse_junit(path: Path) -> list[Finding]:
    findings = []
    for case in ET.parse(path).getroot().iter("testcase"):
        failure = case.find("failure")
        if failure is None:
            failure = case.find("error")
        if failure is None:
            continue
        message = (failure.get("message") or failure.text or "").strip().splitlines()
        trace = failure.text or ""
        frame = re.search(r"at [\w.$]+\(([\w]+\.kt):(\d+)\)", trace)
        location = f"{frame.group(1)}:{frame.group(2)}" if frame else case.get("classname", "")
        findings.append(Finding("test", location, 0, f"{case.get('classname', '').rsplit('.', 1)[-1]}.{case.get('name')}",
                                message[0][:300] if message else "failed"))
    return findings


COMPILER = re.compile(r"^e: (?:file://)?(?P<file>[^:]+\.kts?):(?P<line>\d+):\d+ (?P<msg>.+)$")


def parse_log(log: str) -> list[Finding]:
    findings = []
    for line in log.splitlines():
        match = COMPILER.match(line.strip())
        if match:
            findings.append(Finding("kotlinc", _rel_file(match["file"]), int(match["line"]), "compile", match["msg"]))
    return findings


def build_failure_summary(log: str) -> str:
    match = re.search(r"\* What went wrong:\n(.+?)(?:\n\* Try:|\Z)", log, re.S)
    if not match:
        return ""
    lines = [l for l in match.group(1).strip().splitlines() if l.strip()][:6]
    return "\n".join(lines)


# ------------------------------------------------------------------ main

def profile_pre_steps(profile: dict) -> list[str]:
    """`no-bang` runs in every profile: detekt cannot flag `!!` without type resolution."""
    return ["no-bang", *profile.get("pre", [])]


def run_pre_steps(names: list[str]) -> list[str]:
    failures = []
    for name in names:
        script, *args = PRE_STEPS[name]
        result = subprocess.run([sys.executable, str(ROOT / script), *args], cwd=ROOT, capture_output=True, text=True)
        if result.returncode != 0:
            detail = (result.stdout + result.stderr).strip().splitlines()[:8]
            failures.append(f"[{name}] " + "\n    ".join(detail))
    return failures


def main() -> int:
    settings = config().get("harness", {})
    profiles = settings.get("profiles", {})
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile", choices=sorted(profiles))
    parser.add_argument("--all", action="store_true", help="all modules instead of changed ones")
    parser.add_argument("--module", action="append", help="explicit module(s), e.g. :feature:login")
    parser.add_argument("--max", type=int, default=settings.get("max_findings", 30))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    profile = profiles[args.profile]

    modules: list[str] | None = None
    why = ""
    if args.module:
        modules = args.module
    elif not args.all and profile.get("scope") == "changed":
        files = change_scope()
        if files is None:
            why = "no known base (nothing verified yet): checking every module"
        elif any(f.startswith(GLOBAL_PATHS) for f in files):
            why = "build configuration changed: checking every module"
        else:
            modules = affected_modules(files, ROOT, settings.get("global_modules", []))
            base, base_reason = resolve_base()
            why = f"changes since {base_reason} + dependent modules"
            if modules is None:
                why = "a global module changed: checking every module"
            elif not modules:
                pre = run_pre_steps(profile_pre_steps(profile))
                print("check: no changed Gradle module" + (" — pre-checks failed:\n  " + "\n  ".join(pre) if pre else " (use --all)"))
                return 1 if pre else 0

    tasks = gradle_tasks(profile["tasks"], modules)
    command = [settings.get("gradle", "./gradlew"), *settings.get("gradle_args", []), *tasks]
    if args.dry_run:
        print(" ".join(command))
        return 0

    pre_failures = run_pre_steps(profile_pre_steps(profile))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    start = time.time()
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        log, code = result.stdout + result.stderr, result.returncode
    except FileNotFoundError:
        log, code = f"gradle wrapper not found: {command[0]}", 127
    duration = time.time() - start
    (OUT_DIR / "last-run.log").write_text(log, encoding="utf-8")

    findings: list[Finding] = parse_log(log)
    lint_warnings = 0
    for report in _recent("**/build/reports/detekt/*.xml", start):
        findings += parse_detekt(report)
    for report in _recent("**/build/reports/lint-results*.xml", start):
        found, warnings = parse_lint(report)
        findings += found
        lint_warnings += warnings
    for report in _recent("**/build/test-results/**/TEST-*.xml", start):
        findings += parse_junit(report)

    unique = list({(f.tool, f.file, f.line, f.rule, f.message): f for f in findings}.values())
    ok = code == 0 and not pre_failures
    scope = "all modules" if modules is None else ", ".join(modules)
    print(f"check {args.profile}: {'PASS' if ok else 'FAIL'} ({duration:.0f}s) — {scope}" + (f" [{why}]" if why else ""))
    for failure in pre_failures:
        print(f"  {failure}")
    for finding in unique[:args.max]:
        print(f"  {finding.render()}")
    if len(unique) > args.max:
        print(f"  … +{len(unique) - args.max} more (build/agentic/last-run.json)")
    if lint_warnings:
        print(f"  ({lint_warnings} lint warnings not shown)")
    if code != 0 and not unique:
        print("  " + (build_failure_summary(log) or "gradle failed — see build/agentic/last-run.log").replace("\n", "\n  "))

    if ok and args.profile in settings.get("green_profiles", ["verify", "full"]) and not args.module:
        mark_green()  # next `changed` scope starts from this commit, even if it is on the base branch
    (OUT_DIR / "last-run.json").write_text(json.dumps({
        "profile": args.profile, "ok": ok, "exit_code": code, "duration_s": round(duration),
        "modules": modules, "command": command, "pre_failures": pre_failures,
        "findings": [asdict(f) for f in unique],
    }, indent=1), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
