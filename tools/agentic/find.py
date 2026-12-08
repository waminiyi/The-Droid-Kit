#!/usr/bin/env python3
"""Locate Kotlin declarations without reading files: the fallback when no code graph (CodeGraph MCP) is available.

  ./ag find LoginViewModel            classes, interfaces, objects, functions, properties named like that
  ./ag find Login --kind class        only class-like declarations (class|interface|object|enum|typealias)
  ./ag find 'on.*Click' --kind fun    regex allowed; --kind fun|val|class|any
  ./ag find DsButton --max 5

One line per hit: `path:line: declaration`. Read the file by line range afterwards, never whole.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT  # noqa: E402

SKIP = {"build", ".git", ".gradle", ".idea", "node_modules", "tests"}
MODIFIERS = r"(?:(?:public|private|internal|protected|data|sealed|enum|abstract|open|final|override|suspend|inline|" \
            r"value|annotation|const|lateinit|tailrec|operator|infix|expect|actual|external|fun)\s+)*"
KINDS = {
    "class": r"(?:class|interface|object|typealias)",
    "fun": r"fun",
    "val": r"(?:val|var)",
    "any": r"(?:class|interface|object|typealias|fun|val|var)",
}


def declaration_pattern(query: str, kind: str) -> re.Pattern:
    keyword = KINDS[kind]
    receiver = r"(?:<[^()]*?>\s*)?(?:[\w.<>?]+\.)?" if kind in ("fun", "val", "any") else ""
    return re.compile(rf"^\s*(?:@\w+(?:\([^)]*\))?\s+)*{MODIFIERS}{keyword}\s+{receiver}(\w*(?:{query})\w*)", re.I)


def find(query: str, kind: str = "any", root: Path | None = None, limit: int = 20) -> list[str]:
    base = root or ROOT
    pattern = declaration_pattern(query, kind)
    hits = []
    for path in sorted(base.rglob("*.kt")):
        relative = path.relative_to(base)
        if SKIP.intersection(relative.parts):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if pattern.match(line):
                hits.append(f"{relative.as_posix()}:{number}: {line.strip()[:110]}")
    exact = [h for h in hits if re.search(rf"\b{re.escape(query)}\b", h.split(": ", 1)[1])]  # whole-word hits first
    ordered = exact + [h for h in hits if h not in exact]
    return ordered[:limit] if limit else ordered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("query")
    parser.add_argument("--kind", choices=sorted(KINDS), default="any")
    parser.add_argument("--max", type=int, default=20)
    args = parser.parse_args()
    try:
        hits = find(args.query, args.kind, limit=args.max)
    except re.error as error:
        print(f"invalid pattern: {error}")
        return 2
    print("\n".join(hits) if hits else f"no declaration matching '{args.query}' ({args.kind})")
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
