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


def git(*args: str, root: Path | None = None) -> list[str]:
    result = subprocess.run(["git", *args], cwd=root or ROOT, capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.strip()] if result.returncode == 0 else []


BASE_CANDIDATES = ("origin/main", "main", "origin/master", "master")


def last_green_file(root: Path | None = None) -> Path:
    return (root or ROOT) / "build" / "agentic" / "last-green"


def resolve_base(root: Path | None = None) -> tuple[str | None, str]:
    """Commit to diff against, and why. `None` means "unknown": callers must then check everything.

    1. AG_BASE (CI sets it to the PR base / previous push tip).
    2. merge-base with main, when HEAD has diverged from it (feature branch, or main ahead of origin/main).
    3. On the base tip itself, the last commit that went green (`build/agentic/last-green`, written by
       `./ag check verify|full`). Without it, committed-but-unverified work would look like "no change".
    """
    override = os.environ.get("AG_BASE")
    if override:
        return override, "AG_BASE"
    head = git("rev-parse", "HEAD", root=root)
    if not head:
        return None, "no git history"
    for candidate in BASE_CANDIDATES:
        merge_base = git("merge-base", "HEAD", candidate, root=root)
        if merge_base and merge_base[0] != head[0]:
            return merge_base[0], f"merge-base {candidate}"
    marker = last_green_file(root)
    if marker.is_file():
        green = marker.read_text(encoding="utf-8").strip()
        if green and subprocess.run(["git", "merge-base", "--is-ancestor", green, "HEAD"],
                                    cwd=root or ROOT, capture_output=True).returncode == 0:
            return green, "last green run"
    return None, "no known base"


def change_scope(root: Path | None = None) -> list[str] | None:
    """Files changed since the base (committed, staged, unstaged, untracked), or None when the base is unknown."""
    base, _ = resolve_base(root)
    if base is None:
        return None
    files = set(git("diff", "--name-only", base, root=root))
    files |= set(git("ls-files", "--others", "--exclude-standard", root=root))
    return sorted(files)


def changed_files(root: Path | None = None) -> list[str]:
    """Like `change_scope`, but an unknown base yields every tracked and untracked file (safe superset)."""
    files = change_scope(root)
    if files is not None:
        return files
    return sorted(set(git("ls-files", root=root)) | set(git("ls-files", "--others", "--exclude-standard", root=root)))


def mark_green(root: Path | None = None) -> None:
    """Remember HEAD as verified. Uncommitted edits on top of it are re-checked later: the base stays this commit."""
    head = git("rev-parse", "HEAD", root=root)
    if head:
        marker = last_green_file(root)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(head[0] + "\n", encoding="utf-8")
