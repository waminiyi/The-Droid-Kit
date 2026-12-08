#!/usr/bin/env python3
"""Context budget: how many tokens an agent pays before doing any work, and whether it stays within the limits.

  ./ag budget            table + verdict (exit 1 over budget)

Token estimate = characters / 4 (a rule of thumb for English prose and code: good enough to catch growth, not billing).
Limits live in `.agents/config.yml › context_budget`:
  always_on_tokens   AGENTS.md + CLAUDE.md + constitution + project.md, read at the start of every session
  command_tokens     any single /sdd-* command (loaded only when invoked)
  max_lines          per-file line caps (project.md ≤ 150 is also its own header rule)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, config  # noqa: E402

ALWAYS_ON = ["AGENTS.md", "CLAUDE.md", ".agents/memory/constitution.md", ".agents/memory/project.md"]
DEFAULTS = {"always_on_tokens": 4000, "command_tokens": 700,
            "max_lines": {"AGENTS.md": 80, ".agents/memory/project.md": 150, ".agents/memory/constitution.md": 60}}


def tokens(text: str) -> int:
    return round(len(text) / 4)


def limits() -> dict:
    configured = config().get("context_budget") or {}
    merged = {**DEFAULTS, **configured}
    merged["max_lines"] = {**DEFAULTS["max_lines"], **(configured.get("max_lines") or {})}
    return merged


def measure(root: Path | None = None) -> dict:
    base = root or ROOT
    always = {}
    for name in ALWAYS_ON:
        path = base / name
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            always[name] = {"tokens": tokens(text), "lines": len(text.splitlines())}
    commands = {}
    for path in sorted((base / ".agents" / "commands").glob("*.md")):
        commands[path.stem] = tokens(path.read_text(encoding="utf-8"))
    return {"always_on": always, "commands": commands}


def problems(measured: dict, rules: dict) -> list[str]:
    found = []
    total = sum(f["tokens"] for f in measured["always_on"].values())
    if total > rules["always_on_tokens"]:
        found.append(f"always-on context is ~{total} tokens, budget {rules['always_on_tokens']}: trim the biggest file below "
                     "(move detail to a file read on demand)")
    for name, cap in rules["max_lines"].items():
        lines = measured["always_on"].get(name, {}).get("lines", 0)
        if lines > cap:
            found.append(f"{name} has {lines} lines, limit {cap}")
    for name, count in measured["commands"].items():
        if count > rules["command_tokens"]:
            found.append(f"/{name} is ~{count} tokens, limit {rules['command_tokens']}: split it or move detail into the template")
    return found


def main() -> int:
    rules, measured = limits(), measure()
    total = sum(f["tokens"] for f in measured["always_on"].values())
    print(f"always-on context (every session), ~tokens = chars/4:")
    for name, info in sorted(measured["always_on"].items(), key=lambda kv: -kv[1]["tokens"]):
        print(f"  {info['tokens']:>5}  {info['lines']:>3} lines  {name}")
    print(f"  {total:>5}  total, budget {rules['always_on_tokens']}")
    biggest = sorted(measured["commands"].items(), key=lambda kv: -kv[1])[:3]
    print("largest commands (loaded on demand): " + ", ".join(f"/{n} {t}" for n, t in biggest) + f" (limit {rules['command_tokens']})")
    found = problems(measured, rules)
    for item in found:
        print(f"  OVER: {item}")
    print("budget: " + ("OVER" if found else "ok"))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
