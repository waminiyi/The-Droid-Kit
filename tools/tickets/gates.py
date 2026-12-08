"""Step gates: what must exist before a workflow step may run.

`./ag gate <step> <ID>` prints OK or the missing prerequisites (exit 1). Every /sdd-* command runs its gate
first, and the CLI enforces the critical ones itself (task add/start, ticket set status, ticket done), so an agent
cannot skip a step even if it ignores its instructions. `--force` bypasses a CLI check and is logged.

Documents are Markdown for the prose and YAML front matter for what the tools read. The gates never depend on a
heading or on the wording of your text, so you are free to rename sections, delete the ones you do not need, or write
in any language. What they read:

  idea.md    verdict: pending | go | go-with-conditions | no-go
  spec.md    requirement lines `- FR-001: ...` (the prefix is configurable) and no `[NEEDS CLARIFICATION]` left
  plan.md    status: draft | approved, and not an untouched template (see `max_unfilled`)
  bug.md     verdict: to-assess | confirmed | not-a-bug | missing-info · fix_scope: [files] · resolution: pending | resolved | not-resolved
  review.md  verdict: pending | approve | changes-requested

The *values* (`approved`, `confirmed`, `resolved`, `approve`, `go`) and the markers can be changed under `gates:` in
.agents/config.yml, e.g. to write `verdict: confirmé`. The key names are fixed.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

import store
from common import split_frontmatter
from store import Ticket, TicketError

PLACEHOLDER = re.compile(r"<[^<>\n]+>")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
CREATION_PLACEHOLDERS = {"<ID>", "<title>", "<slug>"}  # replaced by `ticket new`, never counted as unfilled

DEFAULTS: dict[str, Any] = {
    "values": {"approved": "approved", "confirmed": "confirmed", "resolved": "resolved", "approve": "approve", "go": "go"},
    "needs_clarification": "[NEEDS CLARIFICATION]",
    "requirement_prefix": "FR",
    "max_unfilled": 0.5,  # a plan is "untouched" when more than this share of its template placeholders remain
}


def setting(key: str, sub: str | None = None) -> Any:
    """`gates.<key>[.<sub>]` from .agents/config.yml, else the English default."""
    configured = store.config().get("gates") or {}
    if sub is None:
        return configured.get(key, DEFAULTS[key])
    return (configured.get(key) or {}).get(sub, DEFAULTS[key][sub])


def front_matter(path: Path) -> dict[str, Any]:
    """The YAML front matter of a document ({} if none); a broken one is reported, not guessed."""
    if not path.is_file():
        return {}
    try:
        meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise TicketError(f"{store.rel(path)}: front matter is not valid YAML ({str(error).splitlines()[0]})") from None
    return meta if isinstance(meta, dict) else {}


def body_of(text: str) -> str:
    return split_frontmatter(text)[1] if text.startswith("---") else text


def _is(value: Any, wanted: str) -> bool:
    return str(value if value is not None else "").strip().casefold() == str(wanted).strip().casefold()


def placeholders(text: str) -> list[str]:
    """Template placeholders (`<…>`) still in the prose; code spans and blocks are ignored."""
    return [m for m in PLACEHOLDER.findall(CODE.sub("", body_of(text))) if m not in CREATION_PLACEHOLDERS]


def unfilled(path: Path, template_name: str) -> str | None:
    """A message when the document is still (mostly) its template, else None. Wording-independent: it compares the
    number of placeholders left with the number the template had, so a renamed or translated template works as is."""
    template = store.TEMPLATES / f"{template_name}.md"
    if not path.is_file() or not template.is_file():
        return None
    expected = placeholders(template.read_text(encoding="utf-8"))
    left = placeholders(path.read_text(encoding="utf-8"))
    if expected and len(left) / len(expected) > float(setting("max_unfilled")):
        return f"{path.name} looks unfilled: {len(left)} of {len(expected)} template placeholders remain (e.g. {left[0][:50]})"
    return None


# ------------------------------------------------------------------ checks per step

def _spec_ready(ticket: Ticket) -> list[str]:
    spec = ticket.folder / "spec.md"
    if not spec.is_file():
        return ["spec.md missing → /sdd-specify " + ticket.id]
    prefix = setting("requirement_prefix")
    if not re.search(rf"^[ \t>*_-]*{re.escape(prefix)}-\d+\b[ \t]*:?[ \t]*(?![^\n]*<)\S", spec.read_text(encoding="utf-8"), re.M):
        return [f"spec.md has no requirement line ({prefix}-001 …) → /sdd-specify " + ticket.id]
    return []


def _clarified(ticket: Ticket) -> list[str]:
    spec = ticket.folder / "spec.md"
    lines = spec.read_text(encoding="utf-8").splitlines() if spec.is_file() else []
    marker = setting("needs_clarification")
    count = sum(1 for l in lines if marker in l and not PLACEHOLDER.search(l.replace(marker, "")))
    return [f"spec.md still has {count} {marker} → /sdd-clarify {ticket.id}"] if count else []


def _plan_ready(ticket: Ticket) -> list[str]:
    plan = ticket.folder / "plan.md"
    if not plan.is_file():
        return ["plan.md missing → /sdd-plan " + ticket.id]
    problems = []
    empty = unfilled(plan, "plan")
    if empty:
        problems.append(f"{empty} → /sdd-plan {ticket.id}")
    approved = setting("values", "approved")
    if store.config().get("tickets", {}).get("require_plan_approval") and not _is(front_matter(plan).get("status"), approved):
        problems.append(f"plan.md not approved by a human (set `status: {approved}` in its front matter)")
    return problems


def _assessed(ticket: Ticket) -> list[str]:
    bug = ticket.folder / "bug.md"
    if not bug.is_file():
        return ["bug.md missing → /sdd-bug-assess"]
    meta, problems = front_matter(bug), []
    confirmed = setting("values", "confirmed")
    if not _is(meta.get("verdict"), confirmed):
        problems.append(f"bug.md `verdict` is '{meta.get('verdict') or 'empty'}', expected '{confirmed}' → /sdd-bug-assess {ticket.id}")
    if not _scope(meta):
        problems.append(f"bug.md `fix_scope` lists no file → /sdd-bug-assess {ticket.id}")
    return problems


def _scope(meta: dict[str, Any]) -> list[str]:
    value = meta.get("fix_scope") or []
    return [str(v).strip() for v in ([value] if isinstance(value, str) else value) if str(v).strip()]


def _has_tasks(ticket: Ticket) -> list[str]:
    return [] if ticket.tasks else [f"no sub-task yet → /sdd-tasks {ticket.id}" if ticket.data["type"] == "feature"
                                    else f"no sub-task yet → /sdd-bug-fix {ticket.id}"]


def _all_done(ticket: Ticket) -> list[str]:
    open_tasks = [t["id"] for t in ticket.tasks if t.get("status") != "done"]
    return [f"open sub-tasks: {', '.join(open_tasks)}"] if open_tasks else []


def _reviewed(ticket: Ticket) -> list[str]:
    approve = setting("values", "approve")
    if not _is(front_matter(ticket.folder / "review.md").get("verdict"), approve):
        return [f"review.md must exist with `verdict: {approve}` in its front matter → /sdd-review {ticket.id}"]
    return []


def _verified(ticket: Ticket) -> list[str]:
    resolved = setting("values", "resolved")
    if not _is(front_matter(ticket.folder / "bug.md").get("resolution"), resolved):
        return [f"bug.md must have `resolution: {resolved}` in its front matter → /sdd-bug-test {ticket.id}"]
    return []


def _not_closed(ticket: Ticket) -> list[str]:
    return [f"ticket is {ticket.status()}"] if ticket.status() in ("done", "rejected") else []


def _deps_done(task: dict) -> list[str]:
    index = store.all_tasks()
    waiting = [d for d in task.get("depends_on", []) if d not in index or index[d][1].get("status") != "done"]
    return [f"{task['id']} waits for {', '.join(waiting)}"] if waiting else []


def _idea_go(ticket: Ticket) -> list[str]:
    idea = ticket.folder / "idea.md"
    if not idea.is_file():
        return []
    verdict = str(front_matter(idea).get("verdict") or "").strip()
    go = str(setting("values", "go")).casefold()
    if not verdict.casefold().startswith(go) or verdict.casefold().startswith("no"):
        return [f"idea.md `verdict` is '{verdict or 'empty'}', expected '{go}' (or '{go}-with-conditions') "
                f"→ finish /sdd-idea or ./ag ticket reject {ticket.id}"]
    return []


FEATURE_ONLY = {"specify", "clarify", "plan", "tasks", "analyze", "review"}
BUG_ONLY = {"bug-fix", "bug-test"}

STEPS = {
    # step: (checks on the ticket, description)
    "specify": ([_not_closed, _idea_go], "ticket open; if idea.md exists its verdict is GO"),
    "clarify": ([_not_closed, _spec_ready], "spec.md with requirements"),
    "plan": ([_not_closed, _spec_ready, _clarified], "spec.md complete and clarified"),
    "tasks": ([_not_closed, _spec_ready, _clarified, _plan_ready], "plan.md filled (and approved if required)"),
    "analyze": ([_not_closed, _plan_ready, _has_tasks], "plan + sub-tasks"),
    "implement": ([_not_closed], "feature: plan + sub-tasks · bug: assessment confirmed · sub-task deps done"),
    "review": ([_not_closed, _has_tasks, _all_done], "all sub-tasks done"),
    "bug-fix": ([_not_closed, _assessed], "bug.md assessed: verdict confirmed, fix_scope listed"),
    "bug-test": ([_not_closed, _assessed, _has_tasks, _all_done], "fix sub-tasks done"),
    "done": ([], "feature: sub-tasks done + review verdict approve · bug: sub-tasks done + resolution resolved"),
}


def check(step: str, raw_id: str) -> list[str]:
    if step not in STEPS:
        raise TicketError(f"unknown step '{step}' ({', '.join(STEPS)})")
    ticket = store.get(raw_id)
    kind = ticket.data["type"]
    if step in FEATURE_ONLY and kind != "feature":
        return [f"{step} is for features; {ticket.id} is a bug (use /sdd-bug-assess, /sdd-bug-fix, /sdd-bug-test)"]
    if step in BUG_ONLY and kind != "bug":
        return [f"{step} is for bugs; {ticket.id} is a feature"]
    problems: list[str] = []
    for rule in STEPS[step][0]:
        problems += rule(ticket)
    if step == "implement":
        problems += _plan_ready(ticket) + _has_tasks(ticket) if kind == "feature" else _assessed(ticket) + _has_tasks(ticket)
        if "." in raw_id:
            problems += _deps_done(ticket.task(raw_id))
    if step == "done":
        problems += _all_done(ticket) + (_reviewed(ticket) if kind == "feature" else _verified(ticket))
    return problems


def scope_problems(ticket: Ticket, files: list[str]) -> list[str]:
    """Bug fixes stay within the files listed in the `fix_scope` of bug.md (front matter)."""
    if ticket.data["type"] != "bug" or not files:
        return []
    allowed = set(_scope(front_matter(ticket.folder / "bug.md")))
    outside = [f for f in files if f not in allowed]
    return [f"outside the fix scope of bug.md: {', '.join(outside)} — add them to `fix_scope` "
            f"with the new evidence first"] if outside else []
