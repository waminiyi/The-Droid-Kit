#!/usr/bin/env python3
"""Keep the written rules and the tooling in agreement (single source of truth).

  ./ag docs --check

AGENTS.md, CLAUDE.md, the constitution, the docs and the slash commands all talk about the same commands, files and
thresholds. Copies drift, so the facts live in ONE place (the code, `.agents/config.yml`, `config/detekt/detekt.yml`) and
the prose is checked against it:

  ag-command   every `./ag <cmd>` (and `./ag ticket|task <sub>`) quoted in the docs exists
  profile      every `./ag check <profile>` names a profile of .agents/config.yml
  slash        every `/sdd-<name>` quoted has a source in .agents/commands/
  path         every repo path quoted in backticks exists (generated/local files are allow-listed)
  duplicate    no long line is repeated verbatim across the always-on documents (say it once, link to it)
  threshold    thresholds owned by detekt.yml are not restated in the constitution or AGENTS.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, config  # noqa: E402

import yaml  # noqa: E402

DOC_GLOBS = ["AGENTS.md", "CLAUDE.md", "Readme.md", "tickets/README.md", "docs/agentic/*.md", ".agents/memory/*.md",
             ".agents/commands/*.md", ".agents/templates/*.md"]
# Documents every session may load: a sentence written in two of them is a drift waiting to happen.
ALWAYS_ON = ["AGENTS.md", "CLAUDE.md", ".agents/memory/constitution.md", ".agents/memory/project.md",
             "docs/agentic/README.md", "Readme.md", "tickets/README.md"]
PATH_ROOTS = (".agents/", "tools/", "config/", "docs/", "tickets/", "design-system/", "detekt-rules/", "build-logic/",
              "scripts/", ".github/", "app/", "gradle/")
LOCAL_OR_GENERATED = (".claude/", ".cursor/", ".vscode/", ".gemini/", ".mcp.json", "build/", ".codegraph/",
                      "tickets/.lock", ".github/prompts/", "tickets/F-", "tickets/B-", "tickets/<")
MIN_DUPLICATE_LENGTH = 70


def doc_files() -> list[Path]:
    files: list[Path] = []
    for pattern in DOC_GLOBS:
        files += sorted(ROOT.glob(pattern))
    return [f for f in files if "example-ticket" not in f.parts]


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def ag_commands() -> set[str]:
    """Command words of the `ag` wrapper: `ticket|tickets|tasks)` style case labels."""
    text = (ROOT / "ag").read_text(encoding="utf-8")
    words: set[str] = set()
    for label in re.findall(r"^\s{2}([a-z][a-z|\-]*)\)", text, re.M):
        words.update(label.split("|"))
    return words


def ticket_subcommands() -> set[str]:
    text = (ROOT / "tools" / "tickets" / "tickets.py").read_text(encoding="utf-8")
    names = set(re.findall(r'add_parser\("([a-z\-]+)"', text))
    # loops such as: for name, status in (("start", "in_progress"), ("review", "review")):
    names |= {first or second for first, second in
              re.findall(r'\(\("([a-z\-]+)",\s*"|\),\s*\("([a-z\-]+)",\s*"', text)}
    return names


def check_commands(path: Path, text: str, known: set[str], subs: set[str]) -> list[str]:
    problems = []
    for match in re.finditer(r"\./ag\s+([a-z][\w\-]*)(?:\s+([a-z][\w\-]*))?", text):
        command, sub = match.group(1), match.group(2)
        if command not in known:
            problems.append(f"{rel(path)}: `./ag {command}` is not a command of ./ag")
        elif command in ("ticket", "tickets", "task") and sub and sub not in subs and not re.match(r"^(f|b)-?\d", sub, re.I):
            # `./ag ticket F-012 ...` is not valid either, but words like "list" must exist
            problems.append(f"{rel(path)}: `./ag {command} {sub}` is not a known sub-command")
    return problems


def check_profiles(path: Path, text: str, profiles: set[str]) -> list[str]:
    problems = []
    for match in re.finditer(r"\./ag\s+(?:check|c)\s+([a-z|]+)", text):
        for name in match.group(1).split("|"):
            if name and name not in profiles:
                problems.append(f"{rel(path)}: `./ag check {name}` is not a profile of .agents/config.yml ({', '.join(sorted(profiles))})")
    return problems


def check_slash(path: Path, text: str, commands: set[str]) -> list[str]:
    return [f"{rel(path)}: `/{name}` has no source in .agents/commands/"
            for name in sorted(set(re.findall(r"(?<![\w/.])/(sdd-[a-z\-]+)", text))) if name not in commands]


def check_paths(path: Path, text: str) -> list[str]:
    problems = []
    for token in sorted(set(re.findall(r"`([^`\n]+)`", text))):
        token = token.strip().rstrip("/").split(":", 1)[0] if re.match(r"^[\w.\-/]+(:\d+)?$", token.strip()) else token.strip()
        if not token.startswith(PATH_ROOTS) or re.search(r"[<>*{}\s…$|]", token) or "/" not in token:
            continue
        if (token + "/").startswith(LOCAL_OR_GENERATED) or token.startswith(LOCAL_OR_GENERATED):
            continue
        if not (ROOT / token).exists():
            problems.append(f"{rel(path)}: `{token}` does not exist")
    return problems


def normalized_lines(path: Path) -> dict[str, int]:
    lines = {}
    in_code = False
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.strip().startswith("```"):
            in_code = not in_code
            continue
        line = re.sub(r"\s+", " ", raw.strip().lstrip("-*>| ").rstrip("| ")).lower()
        if not in_code and len(line) >= MIN_DUPLICATE_LENGTH:
            lines.setdefault(line, number)
    return lines


def check_duplicates() -> list[str]:
    seen: dict[str, tuple[str, int]] = {}
    problems = []
    for name in ALWAYS_ON:
        path = ROOT / name
        if not path.is_file():
            continue
        for line, number in normalized_lines(path).items():
            if line in seen and seen[line][0] != name:
                problems.append(f"{name}:{number} repeats {seen[line][0]}:{seen[line][1]} verbatim — keep it in one place: \"{line[:60]}…\"")
            seen.setdefault(line, (name, number))
    return problems


def detekt_thresholds() -> set[int]:
    path = ROOT / "config" / "detekt" / "detekt.yml"
    if not path.is_file():
        return set()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    found: set[int] = set()

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, int) and not isinstance(value, bool) and re.search(r"(?i)threshold|maxlinelength", key):
                    found.add(value)
                walk(value)
    walk(data)
    return {n for n in found if n >= 5}


def check_thresholds(numbers: set[int]) -> list[str]:
    problems = []
    unit = r"(?:lines?|methods?|functions?|params?|parameters?|characters?|chars?)"
    for name in (".agents/memory/constitution.md", "AGENTS.md"):
        path = ROOT / name
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in re.finditer(rf"\b(\d+)\s+{unit}\b", line):
                if int(match.group(1)) in numbers:
                    problems.append(f"{name}:{number} restates a detekt threshold ({match.group(0)}): it is owned by config/detekt/detekt.yml")
    return problems


def run() -> list[str]:
    known, subs = ag_commands(), ticket_subcommands()
    profiles = set((config().get("harness") or {}).get("profiles", {}))
    commands = {p.stem for p in (ROOT / ".agents" / "commands").glob("*.md")}
    problems: list[str] = []
    for path in doc_files():
        text = path.read_text(encoding="utf-8")
        problems += check_commands(path, text, known, subs)
        problems += check_profiles(path, text, profiles)
        problems += check_slash(path, text, commands)
        problems += check_paths(path, text)
    problems += check_duplicates()
    problems += check_thresholds(detekt_thresholds())
    return problems


def main() -> int:
    problems = run()
    for problem in problems:
        print(f"  {problem}")
    print("docs: " + (f"{len(problems)} problem(s)" if problems else "consistent with the tooling"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
