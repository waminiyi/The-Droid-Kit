#!/usr/bin/env python3
"""Flag the non-null assertion operator (`!!`) in Kotlin sources.

detekt's UnsafeCallOnNullableType needs type resolution, which the plain `detekt` task does not have
(and detekt 1.23 creates no type-resolution tasks on recent AGP versions), so it never fires there.
This syntactic check closes the gap for constitution rule C-3. Output: one `file:line [NoBangBang] ...`
per occurrence; exit code 1 if any.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {"build", ".git", ".gradle", ".idea", "agentic-steps-v2"}
# Comments and string literals are blanked (keeping newlines) so that `!!` inside them is ignored.
NOISE = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*[\s\S]*?\*/')


def blank(match: re.Match) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def main() -> int:
    hits = []
    for path in sorted(ROOT.rglob("*.kt")):
        rel = path.relative_to(ROOT)
        if SKIP_DIRS.intersection(rel.parts):
            continue
        code = NOISE.sub(blank, path.read_text(encoding="utf-8"))
        for number, line in enumerate(code.splitlines(), 1):
            if "!!" in line:
                hits.append(f"{rel}:{number} [NoBangBang] `!!` is forbidden (C-3): handle null explicitly")
    print("\n".join(hits))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
