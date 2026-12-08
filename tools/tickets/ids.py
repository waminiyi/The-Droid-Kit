"""Collision-free ticket numbers and the lock shared by every worktree of a clone.

Why: the next id used to be "highest ticket folder in this working tree + 1". Two branches, two worktrees or two people
creating a ticket at the same time all got the same number, discovered only at merge time.

Allocation looks at every place a number can already live:
  1. this working tree and every other git worktree of the clone (uncommitted tickets included),
  2. tickets/ of every local and remote branch,
  3. the remote's claims: refs/ag/ids/<ID>, one tiny ref per allocated id.

Then it claims the new id on the remote with `git push --force-with-lease=<ref>:` (an empty expectation means "only if the
ref does not exist"), which git executes atomically on the server. Whoever loses the race gets a rejection and tries the
next number. Everyone else sees the claim on their next creation, even before any ticket file is pushed.

`tickets.claim_remote` in .agents/config.yml: off | best-effort (default: warn and continue locally when the remote is
unreachable) | required (refuse to create a ticket without a successful claim).
"""
from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
from common import ROOT, config  # noqa: E402

CLAIM_NAMESPACE = "refs/ag/ids"
MODES = ("off", "best-effort", "required")
NUMBER = re.compile(r"^(?:.*/)?([FB])-0*(\d+)(?:-|$)")
NETWORK_TIMEOUT = 15


class IdError(Exception):
    """Raised when an id cannot be allocated (surfaced to the user by the store)."""


# ------------------------------------------------------------------ settings and git

def settings() -> dict:
    return config().get("tickets") or {}


def claim_mode() -> str:
    mode = settings().get("claim_remote", "best-effort")
    if mode not in MODES:
        raise IdError(f"tickets.claim_remote must be one of {list(MODES)}, got '{mode}'")
    return mode


def remote_name() -> str:
    return settings().get("remote", "origin")


def tickets_rel() -> str:
    return settings().get("dir", "tickets")


def run_git(*args: str, cwd: Path | None = None, timeout: int = 30, input_text: str | None = None,
            env: dict[str, str] | None = None) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout,
                              input=input_text, env={**os.environ, **(env or {})})
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _lines(result: subprocess.CompletedProcess | None) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.strip()] if result is not None and result.returncode == 0 else []


# ------------------------------------------------------------------ the lock shared by all worktrees

def lock_path(root: Path | None = None) -> Path:
    """The lock lives in git's common directory: every worktree of the clone contends for the same file."""
    base = root or ROOT
    result = run_git("rev-parse", "--git-common-dir", cwd=base)
    out = _lines(result)
    if out:
        common = Path(out[0])
        return (common if common.is_absolute() else base / common).resolve() / "ag-tickets.lock"
    return base / tickets_rel() / ".lock"  # not a git checkout


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def lock_is_stale(path: Path, max_age: float = 300.0) -> bool:
    """A lock is stale when its owner is gone, or (unknown owner) when it is very old."""
    try:
        text = path.read_text(encoding="utf-8").strip()
        age = time.time() - path.stat().st_mtime
    except FileNotFoundError:
        return False
    if text.isdigit():
        return not pid_alive(int(text))
    return age > max_age


# ------------------------------------------------------------------ numbers already in use

def numbers_in(names: list[str], prefix: str) -> set[int]:
    found = set()
    for name in names:
        match = NUMBER.match(name.strip())
        if match and match.group(1) == prefix:
            found.add(int(match.group(2)))
    return found


def working_tree_numbers(prefix: str, root: Path | None = None) -> set[int]:
    directory = (root or ROOT) / tickets_rel()
    return numbers_in([p.name for p in directory.iterdir() if p.is_dir()], prefix) if directory.is_dir() else set()


def worktree_numbers(prefix: str) -> set[int]:
    found: set[int] = set()
    for line in _lines(run_git("worktree", "list", "--porcelain")):
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree ").strip())
            if path.resolve() != ROOT.resolve():
                found |= working_tree_numbers(prefix, path)
    return found


def branch_numbers(prefix: str) -> set[int]:
    """Numbers present in tickets/ of any local or remote branch (bounded: `tickets.scan_refs_max`)."""
    limit = int(settings().get("scan_refs_max", 200))
    refs = _lines(run_git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes"))[:limit]
    found: set[int] = set()
    for ref in refs:
        if ref.endswith("/HEAD"):
            continue
        found |= numbers_in(_lines(run_git("ls-tree", "--name-only", ref, f"{tickets_rel()}/")), prefix)
    return found


def remote_claims(prefix: str) -> set[int] | None:
    """Numbers claimed on the remote, or None when it cannot be reached."""
    result = run_git("ls-remote", "--refs", remote_name(), f"{CLAIM_NAMESPACE}/*", timeout=NETWORK_TIMEOUT)
    if result is None or result.returncode != 0:
        return None
    return numbers_in([l.split("\t")[-1].rsplit("/", 1)[-1] for l in result.stdout.splitlines()], prefix)


def has_remote() -> bool:
    return remote_name() in _lines(run_git("remote"))


# ------------------------------------------------------------------ claiming

def _identity_env() -> dict[str, str]:
    """commit-tree needs an author; fall back to a neutral one when git has none configured."""
    if _lines(run_git("config", "user.email")):
        return {}
    return {"GIT_AUTHOR_NAME": "ag", "GIT_AUTHOR_EMAIL": "ag@localhost",
            "GIT_COMMITTER_NAME": "ag", "GIT_COMMITTER_EMAIL": "ag@localhost"}


def claim(ticket_id: str, slug: str) -> tuple[str, str]:
    """Create refs/ag/ids/<ID> on the remote if nobody has: ("claimed" | "taken" | "error", detail).

    The ref points to a parentless commit on the empty tree whose message carries a random nonce: two claimants never
    push the same object (git would answer "up to date" to the second one and both would think they own the id), and
    no unpushed work is ever published.
    """
    ref = f"{CLAIM_NAMESPACE}/{ticket_id}"
    tree = run_git("mktree", input_text="")
    if tree is None or tree.returncode != 0:
        return "error", "cannot create the claim object"
    message = f"claim {ticket_id} {slug} {secrets.token_hex(4)}"
    commit = run_git("commit-tree", tree.stdout.strip(), "-m", message, env=_identity_env())
    if commit is None or commit.returncode != 0:
        return "error", "cannot create the claim commit: " + ((commit.stderr if commit else "").strip()[:100])
    sha = commit.stdout.strip()
    push = run_git("push", "--porcelain", remote_name(), f"--force-with-lease={ref}:", f"{sha}:{ref}",
                   timeout=NETWORK_TIMEOUT)
    if push is None:
        return "error", "push timed out"
    output = push.stdout + push.stderr
    if push.returncode == 0:
        return "claimed", ""
    if "[rejected]" in output or "stale info" in output or "already exists" in output:
        return "taken", ""
    last = [l for l in output.splitlines() if l.strip()]
    return "error", (last[-1].strip()[:120] if last else "push failed")


def allocate(prefix: str, slug: str) -> tuple[str, str]:
    """Next free id (e.g. "F-005") and a short note for the ticket log about how it was obtained."""
    mode = claim_mode()
    remote_exists = has_remote()
    if mode == "required" and not remote_exists:
        raise IdError(f"tickets.claim_remote is 'required' but git remote '{remote_name()}' does not exist")
    use_remote = mode != "off" and remote_exists
    note = "" if mode == "off" else ("" if use_remote else "id not claimed: no git remote")
    known = working_tree_numbers(prefix) | worktree_numbers(prefix) | branch_numbers(prefix)
    lost: set[int] = set()
    for _ in range(50):
        remote = remote_claims(prefix) if use_remote else None
        if use_remote and remote is None:
            if mode == "required":
                raise IdError(f"cannot reach '{remote_name()}' to claim the id (tickets.claim_remote: required)")
            use_remote, note = False, f"id not claimed: '{remote_name()}' unreachable"
        ticket_id = f"{prefix}-{max(known | (remote or set()) | lost, default=0) + 1:03d}"
        if not use_remote:
            return ticket_id, note
        status, detail = claim(ticket_id, slug)
        if status == "claimed":
            return ticket_id, f"id claimed on {remote_name()}"
        if status == "taken":
            lost.add(int(ticket_id.split("-")[1]))
            continue
        if mode == "required":
            raise IdError(f"could not claim {ticket_id} on '{remote_name()}': {detail}")
        return ticket_id, f"id not claimed: {detail}"
    raise IdError("could not allocate a ticket id after 50 attempts")


def list_claims(fetch: bool = True) -> list[dict[str, str]]:
    """Claims known on the remote: id, slug, author, date (needs a fetch of the claim refs, a few bytes each)."""
    if fetch and has_remote():
        run_git("fetch", "--quiet", remote_name(), f"{CLAIM_NAMESPACE}/*:{CLAIM_NAMESPACE}/*", timeout=NETWORK_TIMEOUT)
    fmt = "%(refname:strip=3)|%(subject)|%(authorname)|%(authordate:short)"
    claims = []
    for line in _lines(run_git("for-each-ref", f"--format={fmt}", CLAIM_NAMESPACE)):
        ticket_id, subject, author, date = (line.split("|") + ["", "", ""])[:4]
        parts = subject.split()
        claims.append({"id": ticket_id, "slug": parts[2] if len(parts) > 2 else "", "author": author, "date": date})
    return claims
