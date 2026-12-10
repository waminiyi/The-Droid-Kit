#!/usr/bin/env python3
"""Anti-bypass guard: checks that cannot be satisfied by an agent that skips the CLI. Runs in the pre-commit hook and in CI.

  ./ag guard                 compare the working tree with the base (merge-base / AG_BASE / last green)
  ./ag guard --staged        pre-commit: compare the index with HEAD
  ./ag guard --ci            like the default, but an unknown base is an error

Checks
  baselines   detekt / lint baselines never gain entries (constitution C-6)
  forced      no new `FORCED` entry in a ticket log (a bypassed gate) without a human approval
  tickets     a status change without the log line the CLI always writes = hand-edited ticket.yml;
              a ticket moved to `done` must still pass its `done` gate; `ticket validate` stays clean

Approvals live in `.agents/approvals.yml` (protect it with CODEOWNERS: a human decides, not the agent):
  baseline_growth: [{path: app/detekt-baseline.xml, reason: ...}]
  forced: [{id: F-012.3, reason: ...}]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tickets"))
from common import ROOT, git, resolve_base  # noqa: E402

import yaml  # noqa: E402

BASELINE_NAMES = ("detekt-baseline.xml", "lint-baseline.xml")
APPROVALS = ".agents/approvals.yml"


# ------------------------------------------------------------------ reading content at a ref

def show(ref: str | None, path: str, root: Path) -> str | None:
    """Content of `path` at a commit (`ref`), in the index (`ref` == ":"), or in the working tree (`ref` is None)."""
    if ref is None:
        file = root / path
        return file.read_text(encoding="utf-8") if file.is_file() else None
    spec = f":{path}" if ref == ":" else f"{ref}:{path}"
    result = subprocess.run(["git", "show", spec], cwd=root, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def tracked_and_new(root: Path, staged: bool) -> list[str]:
    files = set(git("ls-files", root=root))
    if staged:
        files |= set(git("diff", "--cached", "--name-only", root=root))
    else:
        files |= set(git("ls-files", "--others", "--exclude-standard", root=root))
    return sorted(files)


def approvals(root: Path) -> dict[str, Any]:
    path = root / APPROVALS
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}


# ------------------------------------------------------------------ baselines

def baseline_entries(name: str, text: str | None) -> Counter:
    """Multiset of baseline entries; detekt: <ID> text, lint: (issue id, message, file)."""
    entries: Counter = Counter()
    if not text or not text.strip():
        return entries
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return Counter({("unparseable baseline",): 1})
    if name.endswith("detekt-baseline.xml"):
        for node in root.iter("ID"):
            entries[(node.text or "").strip()] += 1
    else:
        for issue in root.iter("issue"):
            location = issue.find("location")
            entries[(issue.get("id", ""), issue.get("message", ""),
                     location.get("file", "") if location is not None else "")] += 1
    return entries


def check_baselines(root: Path, base: str, new_ref: str | None) -> tuple[list[str], list[str]]:
    allowed = {entry.get("path") for entry in approvals(root).get("baseline_growth", []) or []}
    problems, notes = [], []
    for path in tracked_and_new(root, staged=new_ref == ":"):
        if not path.endswith(BASELINE_NAMES):
            continue
        old = baseline_entries(path, show(base, path, root))
        new = baseline_entries(path, show(new_ref, path, root))
        added = new - old
        if not added:
            continue
        if path in allowed:
            notes.append(f"{path}: +{sum(added.values())} baseline entries (approved in {APPROVALS})")
            continue
        sample = "; ".join((" ".join(k) if isinstance(k, tuple) else k)[:90] for k in list(added)[:2])
        problems.append(f"[baselines] {path}: +{sum(added.values())} entries (C-6: baselines never grow) — fix the finding"
                        f" instead of baselining it, e.g. {sample}")
    return problems, notes


# ------------------------------------------------------------------ tickets

def ticket_files(root: Path, base: str, staged: bool) -> list[str]:
    changed = set(git("diff", "--name-only", *(["--cached"] if staged else []), base, root=root))
    if not staged:
        changed |= set(git("ls-files", "--others", "--exclude-standard", root=root))
    return sorted(f for f in changed if f.startswith("tickets/") and f.endswith("/ticket.yml"))


def _load(text: str | None) -> dict[str, Any] | None:
    return (yaml.safe_load(text) or {}) if text else None


def _forced(data: dict[str, Any] | None) -> Counter:
    lines: Counter = Counter()
    if not data:
        return lines
    for line in data.get("log", []) or []:
        if " FORCED " in f" {line}":
            lines[(data.get("id"), line)] += 1
    for task in data.get("subtasks", []) or []:
        for line in task.get("log", []) or []:
            if " FORCED " in f" {line}":
                lines[(task.get("id"), line)] += 1
    return lines


def _unlogged_status(owner: Any, new: dict[str, Any], old: dict[str, Any] | None) -> list[str]:
    """The CLI logs `status=<new>` on every transition; a status without that new log entry was typed by hand."""
    status = new.get("status", "todo")
    fresh = list((Counter(new.get("log", []) or []) - Counter((old or {}).get("log", []) or [])).elements())
    if any(f"status={status}" in line for line in fresh):
        return []
    return [f"[tickets] {owner}: status {(old or {}).get('status', '-')} -> {status} has no `status={status}` log entry"
            f" (ticket.yml hand-edited? use ./ag ticket set / done, ./ag task start / done)"]


def check_tickets(root: Path, base: str, new_ref: str | None) -> list[str]:
    problems: list[str] = []
    forced_ok = {str(entry.get("id")) for entry in approvals(root).get("forced", []) or []}
    for path in ticket_files(root, base, staged=new_ref == ":"):
        old = _load(show(base, path, root))
        new = _load(show(new_ref, path, root))
        if new is None:
            continue
        tid = new.get("id", path)

        for (owner, line), _ in (_forced(new) - _forced(old)).items():
            if str(owner) not in forced_ok and tid not in forced_ok:
                problems.append(f"[forced] {owner}: a gate was bypassed with --force ({line[:110]}) — needs a human approval"
                                f" in {APPROVALS} (forced: [{{id: {owner}, reason: ...}}])")

        if old is None:
            if not any("created" in str(line) for line in new.get("log", []) or []):
                problems.append(f"[tickets] {tid}: new ticket without a `created` log entry (ticket.yml hand-written? use ./ag ticket new)")
        elif old.get("status") != new.get("status"):
            problems += _unlogged_status(tid, new, old)

        old_tasks = {t.get("id"): t for t in (old or {}).get("subtasks", []) or []}
        for task in new.get("subtasks", []) or []:
            if task.get("status", "todo") != (old_tasks.get(task.get("id")) or {}).get("status", "todo"):
                problems += _unlogged_status(task.get("id"), task, old_tasks.get(task.get("id")))

        if new.get("status") == "done" and (old or {}).get("status") != "done":
            import gates  # noqa: PLC0415 - heavy import, only when a ticket is closed
            from store import TicketError  # noqa: PLC0415
            try:
                missing = gates.check("done", tid)
            except TicketError as error:
                missing = [str(error)]
            for item in missing:
                problems.append(f"[tickets] {tid} is done but its `done` gate fails: {item}")
    return problems


def check_validate(root: Path) -> list[str]:
    if not (root / "tickets").is_dir():
        return []
    import store  # noqa: PLC0415
    return [f"[tickets-validate] {p}" for p in store.validate()]


# ------------------------------------------------------------------ main

def run(root: Path, staged: bool, ci: bool) -> tuple[list[str], list[str]]:
    base, reason = resolve_base(root)
    new_ref = ":" if staged else None
    if staged:
        base, reason = "HEAD", "HEAD"
        if not git("rev-parse", "--verify", "--quiet", "HEAD", root=root):
            # The first commit of a repository (e.g. a project created by droidkit) is the starting point of every baseline.
            return [], ["guard: first commit — nothing to compare with yet"]
    if base is None:
        if ci:
            return ["[guard] no base commit to compare with (set AG_BASE, fetch full history)"], []
        return [], ["guard: no known base commit — baseline and ticket comparisons skipped (CI compares against the PR base)"]
    problems, notes = check_baselines(root, base, new_ref)
    problems += check_tickets(root, base, new_ref)
    if root == ROOT:
        problems += check_validate(root)
    notes.insert(0, f"guard: compared with {reason}")
    return problems, notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staged", action="store_true", help="pre-commit: compare the index with HEAD")
    parser.add_argument("--ci", action="store_true", help="an unknown base commit is an error")
    args = parser.parse_args()
    problems, notes = run(ROOT, args.staged, args.ci)
    for note in notes:
        print(note)
    for problem in problems:
        print(f"  {problem}")
    print(f"guard: {'FAIL' if problems else 'PASS'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
