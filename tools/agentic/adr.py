#!/usr/bin/env python3
"""Project-wide architecture decisions (new library, module, pattern).

  ./ag adr new "Use Koin for DI"   -> .agents/memory/decisions/ADR-0003-use-koin-for-di.md
  ./ag adr list

Decisions that only concern one ticket go in the "Decisions" section of its plan.md instead.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, rel, slugify  # noqa: E402

DECISIONS = ROOT / ".agents" / "memory" / "decisions"
TEMPLATE = ROOT / ".agents" / "templates" / "adr.md"


def main() -> int:
    parser = argparse.ArgumentParser(prog="ag adr", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new")
    new.add_argument("title")
    sub.add_parser("list")
    args = parser.parse_args()

    existing = sorted(DECISIONS.glob("ADR-*.md")) if DECISIONS.exists() else []
    if args.cmd == "list":
        for path in existing:
            status = re.search(r"^- Status: (.+)$", path.read_text(encoding="utf-8"), re.M)
            label = status.group(1).split("<!--")[0].strip() if status else "?"
            print(f"{path.stem}  ({label})")
        return 0

    numbers = [int(m.group(1)) for p in existing if (m := re.match(r"ADR-(\d+)", p.name))]
    number = f"{max(numbers, default=0) + 1:04d}"
    DECISIONS.mkdir(parents=True, exist_ok=True)
    path = DECISIONS / f"ADR-{number}-{slugify(args.title)}.md"
    text = TEMPLATE.read_text(encoding="utf-8").replace("<NNNN>", number).replace("<titre>", args.title)
    path.write_text(text.replace("YYYY-MM-DD", date.today().isoformat()), encoding="utf-8")
    print(rel(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
