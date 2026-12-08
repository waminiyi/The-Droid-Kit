"""Shared helpers for the agentic tooling. Standard library + PyYAML only."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - environment dependent
    sys.stderr.write("PyYAML is required: pip install pyyaml  (or run through ./ag, which uses uv when available)\n")
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def config() -> dict[str, Any]:
    path = ROOT / ".agents" / "config.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def slugify(text: str, max_len: int = 40) -> str:
    """Lowercase kebab-case, ASCII only, cut at a word boundary: "Connexion par e-mail !" -> "connexion-par-e-mail"."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) > max_len:
        cut = text[:max_len + 1]
        text = cut.rsplit("-", 1)[0] if "-" in cut else text[:max_len]
    return text.strip("-") or "untitled"


FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    match = FRONTMATTER.match(text)
    if not match:
        return {}, text
    return yaml.safe_load(match.group(1)) or {}, match.group(2)


def dump_yaml(data: Any) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120)


def write_if_changed(path: Path, content: str, check: bool, drift: list[str]) -> None:
    """Write `content` unless identical. In check mode, record drift instead of writing."""
    current = path.read_text(encoding="utf-8") if path.exists() else None
    if current == content:
        return
    if check:
        drift.append(rel(path))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def git(*args: str) -> list[str]:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.strip()] if result.returncode == 0 else []


def changed_files() -> list[str]:
    """Files changed vs the merge-base with main (override with AG_BASE), plus untracked files."""
    base = os.environ.get("AG_BASE")
    if not base:
        for candidate in ("origin/main", "main", "origin/master", "master"):
            merge_base = git("merge-base", "HEAD", candidate)
            if merge_base:
                base = merge_base[0]
                break
    files = set(git("diff", "--name-only", base or "HEAD"))
    files |= set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(files)
