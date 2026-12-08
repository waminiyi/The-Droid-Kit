"""Step gates: what must exist before a workflow step may run.

`./ag gate <step> <ID>` prints OK or the missing prerequisites (exit 1). Every /sdd-* command runs its gate
first, and the CLI enforces the critical ones itself (task add/start, ticket set status, ticket done), so an agent
cannot skip a step even if it ignores its instructions. `--force` bypasses a CLI check and is logged.
"""
from __future__ import annotations

import re
from pathlib import Path

import store
from store import Ticket, TicketError

PLACEHOLDER = re.compile(r"<[^<>]+>")
TABLE_SEPARATOR = re.compile(r"^\|[\s|:-]+\|?$")


def _section(path: Path, heading: str) -> list[str]:
    """Lines of `## heading` (case-insensitive prefix match) until the next heading of the same or higher level."""
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^(#{1,6})\s+(.*)$", line)
        if match and match.group(2).strip().lower().startswith(heading.lower()):
            level, body = len(match.group(1)), []
            for nxt in lines[index + 1:]:
                other = re.match(r"^(#{1,6})\s", nxt)
                if other and len(other.group(1)) <= level:
                    break
                body.append(nxt)
            return body
    return []


def _filled(path: Path, heading: str) -> bool:
    """True if the section holds real content: not only template placeholders (<…>), quotes, bare bullets,
    table headers or empty table rows."""
    in_table_body = False
    for raw in _section(path, heading):
        line = raw.strip()
        if line.startswith("|"):
            if TABLE_SEPARATOR.match(line):
                in_table_body = True
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if in_table_body and any(c and not PLACEHOLDER.search(c) for c in cells):
                return True
            continue
        in_table_body = False
        if line in ("", "-", "*") or line.startswith(">") or PLACEHOLDER.search(line):
            continue
        if re.fullmatch(r"[-*]\s*[^:]+:\s*", line):  # "- Fichiers touchés :" with nothing after
            continue
        return True
    return False


def _meta(path: Path, key: str) -> str:
    """Value of a `- Key : value` metadata line (first match), '' if absent."""
    if not path.is_file():
        return ""
    match = re.search(rf"^[-*]?\s*{re.escape(key)}\s*:\s*([^·\n]+)", path.read_text(encoding="utf-8"), re.M | re.I)
    return match.group(1).strip() if match else ""


# ------------------------------------------------------------------ checks per step

def _spec_ready(ticket: Ticket) -> list[str]:
    spec = ticket.folder / "spec.md"
    if not spec.is_file():
        return ["spec.md missing → /sdd-specify " + ticket.id]
    if not re.search(r"^[ \t]*-[ \t]*FR-\d+[ \t]*:[ \t]*(?![^\n]*<)[^\n]*\S", spec.read_text(encoding="utf-8"), re.M):
        return ["spec.md has no functional requirement (FR-001 : …) → /sdd-specify " + ticket.id]
    return []


def _clarified(ticket: Ticket) -> list[str]:
    spec = ticket.folder / "spec.md"
    lines = spec.read_text(encoding="utf-8").splitlines() if spec.is_file() else []
    count = sum(1 for l in lines if "[NEEDS CLARIFICATION]" in l and not PLACEHOLDER.search(l))
    return [f"spec.md still has {count} [NEEDS CLARIFICATION] → /sdd-clarify {ticket.id}"] if count else []


def _plan_ready(ticket: Ticket) -> list[str]:
    plan = ticket.folder / "plan.md"
    if not plan.is_file():
        return ["plan.md missing → /sdd-plan " + ticket.id]
    missing = [h for h in ("Approche", "Impact modules") if not _filled(plan, h)]
    problems = [f"plan.md section '{h}' is empty → /sdd-plan {ticket.id}" for h in missing]
    if store.config().get("tickets", {}).get("require_plan_approval") and "approved" not in _meta(plan, "Statut"):
        problems.append("plan.md not approved by a human (set `- Statut : approved`)")
    return problems


def _assessed(ticket: Ticket) -> list[str]:
    bug = ticket.folder / "bug.md"
    if not bug.is_file():
        return ["bug.md missing → /sdd-bug-assess"]
    problems = []
    verdict = _meta(bug, "Verdict").lower()
    if "confirm" not in verdict:
        problems.append(f"bug.md verdict is '{verdict or 'empty'}', expected 'bug confirmé' → /sdd-bug-assess {ticket.id}")
    for heading in ("Reproduction", "Analyse", "Périmètre du correctif"):
        if not _filled(bug, heading):
            problems.append(f"bug.md section '{heading}' is empty → /sdd-bug-assess {ticket.id}")
    return problems


def _has_tasks(ticket: Ticket) -> list[str]:
    return [] if ticket.tasks else [f"no sub-task yet → /sdd-tasks {ticket.id}" if ticket.data["type"] == "feature"
                                    else f"no sub-task yet → /sdd-bug-fix {ticket.id}"]


def _all_done(ticket: Ticket) -> list[str]:
    open_tasks = [t["id"] for t in ticket.tasks if t.get("status") != "done"]
    return [f"open sub-tasks: {', '.join(open_tasks)}"] if open_tasks else []


def _reviewed(ticket: Ticket) -> list[str]:
    review = ticket.folder / "review.md"
    if not re.search(r"^[-*]?\s*Verdict\s*:\s*APPROVE\s*$", review.read_text(encoding="utf-8") if review.is_file() else "", re.M):
        return [f"review.md must exist with `- Verdict : APPROVE` → /sdd-review {ticket.id}"]
    return []


def _verified(ticket: Ticket) -> list[str]:
    bug = ticket.folder / "bug.md"
    lines = [l.strip() for l in _section(bug, "Vérification") if l.strip() and not PLACEHOLDER.search(l)]
    if not lines or not re.fullmatch(r"[-*]?\s*Verdict\s*:\s*résolu\.?", lines[-1], re.I):
        return [f"bug.md section 'Vérification' must end with `Verdict : résolu` → /sdd-bug-test {ticket.id}"]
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
    verdict = next((l.strip() for l in _section(idea, "Verdict") if l.strip()), "")
    if not verdict.upper().startswith("GO") or "|" in verdict:
        return [f"idea.md verdict is not GO ('{verdict[:40]}') → finish /sdd-idea or ./ag ticket reject {ticket.id}"]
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
    "bug-fix": ([_not_closed, _assessed], "bug.md assessed: verdict confirmed, reproduction, analysis, fix scope"),
    "bug-test": ([_not_closed, _assessed, _has_tasks, _all_done], "fix sub-tasks done"),
    "done": ([], "feature: sub-tasks done + review APPROVE · bug: sub-tasks done + verification résolu"),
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
    """Bug fixes stay within the files listed in bug.md 'Périmètre du correctif'."""
    if ticket.data["type"] != "bug" or not files:
        return []
    allowed: set[str] = set()
    for line in _section(ticket.folder / "bug.md", "Périmètre du correctif"):
        for quoted, bare in re.findall(r"`([^`]+)`|([\w./-]+\.\w+)", line):
            allowed.add(quoted or bare)
    outside = [f for f in files if f not in allowed]
    return [f"outside the fix scope of bug.md: {', '.join(outside)} — add them to 'Périmètre du correctif' "
            f"with the new evidence first"] if outside else []
