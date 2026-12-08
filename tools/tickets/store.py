"""Ticket store. One folder per ticket: tickets/F-012-slug/ticket.yml (+ spec/plan/bug/idea/review .md).

Vocabulary
  Ticket    = what we deliver: a feature (F-012) or a bug (B-007). Owns spec, plan, review.
  Sub-task (task) = how we implement it, derived from the plan: F-012.3. Executed by an agent in one session.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
from common import ROOT, changed_files, config, dump_yaml, rel, slugify  # noqa: E402
sys.path.insert(0, str(Path(__file__).parent))
import ids  # noqa: E402

import yaml  # noqa: E402

TICKET_TYPES = {"feature": "F", "bug": "B"}
TICKET_STATUSES = ["idea", "spec", "plan", "dev", "review", "done", "rejected"]
MANUAL_STATUSES = ["idea", "spec", "plan", "done", "rejected"]  # dev/review are computed from sub-tasks
TASK_STATUSES = ["todo", "in_progress", "blocked", "review", "done"]
PRIORITIES = ["P0", "P1", "P2", "P3"]
SIZES = ["S", "M", "L"]
TIERS = ["small", "medium", "large"]
TICKET_FIELDS = ["id", "type", "title", "slug", "status", "priority", "labels", "assignee", "created", "updated", "subtasks", "log"]
TASK_FIELDS = ["id", "title", "status", "size", "tier", "depends_on", "parallel", "files", "ds", "spec",
               "acceptance", "notes", "assignee", "log"]
LIST_FIELDS = {"labels", "depends_on", "files", "ds", "spec", "acceptance"}
TEMPLATES = ROOT / ".agents" / "templates"
ID_RE = re.compile(r"^([FB])-?0*(\d+)(?:\.(\d+))?$", re.I)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class TicketError(Exception):
    """User-facing error."""


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="minutes")


def tickets_dir() -> Path:
    return ROOT / (config().get("tickets", {}) or {}).get("dir", "tickets")


def log_line(message: str) -> str:
    return f"{now()} [{os.environ.get('AGENT_NAME', 'agent')}] {message}"


# ------------------------------------------------------------------ ids

def parse_id(raw: str) -> tuple[str, int, int | None]:
    match = ID_RE.match(raw.strip())
    if not match:
        raise TicketError(f"invalid id '{raw}' (expected F-012, B-007 or F-012.3)")
    return match.group(1).upper(), int(match.group(2)), int(match.group(3)) if match.group(3) else None


def ticket_id(prefix: str, number: int) -> str:
    return f"{prefix}-{number:03d}"


def normalize(raw: str) -> str:
    prefix, number, sub = parse_id(raw)
    base = ticket_id(prefix, number)
    return f"{base}.{sub}" if sub is not None else base


# ------------------------------------------------------------------ model

class Ticket:
    def __init__(self, data: dict[str, Any], folder: Path):
        self.data = data
        self.folder = folder

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def slug(self) -> str:
        return self.data.get("slug") or self.folder.name[len(self.id) + 1:]

    @property
    def tasks(self) -> list[dict[str, Any]]:
        return self.data.setdefault("subtasks", [])

    @property
    def main_doc(self) -> Path:
        return self.folder / ("bug.md" if self.data.get("type") == "bug" else "spec.md")

    def task(self, task_id: str) -> dict[str, Any]:
        wanted = normalize(task_id)
        for task in self.tasks:
            if task["id"] == wanted:
                return task
        raise TicketError(f"unknown sub-task {wanted}")

    def status(self) -> str:
        stored = self.data.get("status", "idea")
        if stored in ("done", "rejected"):
            return stored
        if self.tasks:
            states = [t.get("status", "todo") for t in self.tasks]
            if all(s == "done" for s in states):
                return "review"
            if any(s != "todo" for s in states):
                return "dev"
            return "plan"
        return stored

    def progress(self) -> tuple[int, int]:
        return sum(1 for t in self.tasks if t.get("status") == "done"), len(self.tasks)

    def ordered(self) -> dict[str, Any]:
        data = {k: self.data[k] for k in TICKET_FIELDS if self.data.get(k) not in (None, [], "")}
        data["subtasks"] = [
            {k: t[k] for k in TASK_FIELDS if t.get(k) not in (None, [], "")} for t in self.tasks
        ]
        if not data["subtasks"]:
            data.pop("subtasks")
        if "log" in data:  # keep log last
            data["log"] = data.pop("log")
        return data

    def save(self) -> None:
        self.data["updated"] = now()
        (self.folder / "ticket.yml").write_text(dump_yaml(self.ordered()), encoding="utf-8")


def load_all() -> list[Ticket]:
    directory = tickets_dir()
    tickets = []
    for path in sorted(directory.glob("*/ticket.yml")) if directory.exists() else []:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if "id" in data:
            tickets.append(Ticket(data, path.parent))
    return tickets


def get(raw_id: str) -> Ticket:
    """Find a ticket by id (F-012, f12, F-012.3 → its ticket) or by slug (login-crash, slug=login-crash)."""
    raw_id = raw_id.strip().removeprefix("slug=")
    if not ID_RE.match(raw_id):
        slug = slugify(raw_id)
        found = [t for t in load_all() if t.slug == slug]
        if len(found) > 1:
            raise TicketError(f"slug '{slug}' is ambiguous: {', '.join(t.id for t in found)} — use the id")
        if not found:
            raise TicketError(f"unknown ticket '{raw_id}' (not an id like F-012, and no ticket has slug '{slug}')")
        return found[0]
    prefix, number, _ = parse_id(raw_id)
    wanted = ticket_id(prefix, number)
    for ticket in load_all():
        if ticket.id == wanted:
            return ticket
    raise TicketError(f"unknown ticket {wanted}")


def _check_slug_free(slug: str, exclude: str | None = None) -> None:
    if not SLUG_RE.match(slug):
        raise TicketError(f"invalid slug '{slug}' (lowercase kebab-case: login-crash)")
    owner = next((t for t in load_all() if t.slug == slug and t.id != exclude), None)
    if owner:
        raise TicketError(f"slug '{slug}' is already used by {owner.id}: pick another one (e.g. {slug}-2)")


# ------------------------------------------------------------------ locking

@contextmanager
def locked() -> Iterator[None]:
    """Lock around read-modify-write, shared by every worktree of the clone (several agents may run in parallel).

    The lock file holds the owner's pid: it is stolen only when that process is gone (or the file is very old).
    """
    tickets_dir().mkdir(parents=True, exist_ok=True)
    lock = ids.lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + float((config().get("tickets") or {}).get("lock_timeout", 20))
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            if ids.lock_is_stale(lock):
                lock.unlink(missing_ok=True)
            elif time.time() > deadline:
                raise TicketError(f"tickets are locked by another process ({lock})")
            time.sleep(0.1)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


@contextmanager
def mutate(raw_id: str) -> Iterator[Ticket]:
    with locked():
        ticket = get(raw_id)
        yield ticket
        _check_ticket(ticket)
        ticket.save()


# ------------------------------------------------------------------ validation of values

def _check_choice(key: str, value: Any, allowed: list[str]) -> None:
    if value is not None and value not in allowed:
        raise TicketError(f"{key} must be one of {allowed}, got '{value}'")


def _check_ticket(ticket: Ticket) -> None:
    _check_choice("status", ticket.data.get("status"), TICKET_STATUSES)
    _check_choice("priority", ticket.data.get("priority"), PRIORITIES)
    for task in ticket.tasks:
        _check_choice(f"{task['id']}.status", task.get("status"), TASK_STATUSES)
        _check_choice(f"{task['id']}.size", task.get("size"), SIZES)
        _check_choice(f"{task['id']}.tier", task.get("tier"), TIERS)


def _coerce(key: str, value: Any) -> Any:
    if key in LIST_FIELDS and isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    if key == "parallel" and isinstance(value, str):
        return value.lower() in ("1", "true", "yes")
    return value


def _resolve_deps(ticket: Ticket, deps: list[str]) -> list[str]:
    """`2` -> F-012.2 (same ticket); full ids kept."""
    return [f"{ticket.id}.{d}" if str(d).isdigit() else normalize(str(d)) for d in deps]


# ------------------------------------------------------------------ gates (see gates.py)

def _enforce(problems: list[str], force: bool, target: dict[str, Any], what: str) -> None:
    """Refuse when a step prerequisite is missing; with force, proceed and keep a trace in the log."""
    if not problems:
        return
    if not force:
        raise TicketError(f"{what} blocked:\n  " + "\n  ".join(problems) + "\n  (--force to override, logged)")
    target.setdefault("log", []).append(log_line(f"FORCED {what}: " + " | ".join(problems)))


def _gates():
    import gates  # local import: gates depends on this module
    return gates


# ------------------------------------------------------------------ tickets

def create_ticket(kind: str, title: str, priority: str = "P2", labels: list[str] | None = None,
                  docs: list[str] | None = None, slug: str | None = None, description: str = "") -> Ticket:
    if kind not in TICKET_TYPES:
        raise TicketError(f"type must be one of {list(TICKET_TYPES)}")
    title, description = title.strip(), description.strip()
    if not title:
        raise TicketError("a ticket needs a title")
    _check_choice("priority", priority, PRIORITIES)
    prefix = TICKET_TYPES[kind]
    with locked():
        slug = slugify(slug or title)
        _check_slug_free(slug)
        try:
            tid, note = ids.allocate(prefix, slug)
        except ids.IdError as error:
            raise TicketError(str(error)) from None
        folder = tickets_dir() / f"{tid}-{slug}"
        folder.mkdir(parents=True)
        if kind == "bug":
            docs = ["bug"]  # bug flow: bug.md holds assessment, fix and verification
            status = "spec"
        else:
            docs = docs or ["spec"]
            status = "idea" if docs == ["idea"] else "spec"
        for doc in docs:
            text = (TEMPLATES / f"{doc}.md").read_text(encoding="utf-8")
            text = text.replace("<ID>", tid).replace("<title>", title).replace("<slug>", slug)
            if description:
                text = _with_description(text, description)
            (folder / f"{doc}.md").write_text(text, encoding="utf-8")
        ticket = Ticket({
            "id": tid, "type": kind, "title": title, "slug": slug, "status": status, "priority": priority,
            "labels": labels or [], "created": now(), "log": [log_line("created" + (f" ({note})" if note else ""))],
        }, folder)
        ticket.save()
    return ticket


def _with_description(text: str, description: str) -> str:
    """Put the submitter's text in the new document: in the template's report placeholder when it has one (bug.md),
    else right under the first heading. The body wording is free, so nothing here is read by a gate."""
    report = re.search(r"^<the report text[^\n]*>$", text, re.M)
    if report:
        return text[:report.start()] + description + text[report.end():]
    heading = re.search(r"^# [^\n]*\n", text, re.M)
    at = heading.end() if heading else len(text)
    return f"{text[:at]}\n{description}\n{text[at:]}"


def update_ticket(raw_id: str, log: str | None = None, force: bool = False, **fields: Any) -> Ticket:
    for key in fields:
        if key in ("title", "slug"):
            raise TicketError("use ./ag ticket rename <ID> \"new title\" [--slug x]: it keeps title, slug and folder in sync")
        if key not in ("status", "priority", "labels", "assignee"):
            raise TicketError(f"ticket field '{key}' cannot be set (status, priority, labels, assignee)")
    if "status" in fields:
        _check_choice("status", fields["status"], MANUAL_STATUSES)
    with mutate(raw_id) as ticket:
        status = fields.get("status")
        if status == "done":
            _enforce(_gates().check("done", ticket.id), force, ticket.data, f"{ticket.id} done")
        elif status == "plan":
            _enforce(_gates()._plan_ready(ticket) if ticket.data["type"] == "feature" else _gates()._assessed(ticket),
                     force, ticket.data, f"{ticket.id} status=plan")
        elif status == "spec" and not ticket.main_doc.is_file():
            _enforce([f"{ticket.main_doc.name} missing"], force, ticket.data, f"{ticket.id} status=spec")
        for key, value in fields.items():
            ticket.data[key] = _coerce(key, value)
        changes = ", ".join(f"{k}={v}" for k, v in fields.items())
        ticket.data.setdefault("log", []).append(log_line("; ".join(x for x in (changes, log) if x)))
    return ticket


def rename_ticket(raw_id: str, title: str | None = None, slug: str | None = None) -> Ticket:
    """Change title and/or slug; the folder is renamed to <ID>-<slug>."""
    if not title and not slug:
        raise TicketError("give a new title and/or --slug")
    with locked():
        ticket = get(raw_id)
        new_slug = slugify(slug) if slug else slugify(title) if title else ticket.slug
        _check_slug_free(new_slug, exclude=ticket.id)
        old = (ticket.data["title"], ticket.slug)
        target = ticket.folder.with_name(f"{ticket.id}-{new_slug}")
        if target != ticket.folder:
            ticket.folder.rename(target)
            ticket.folder = target
        ticket.data["title"] = title or ticket.data["title"]
        ticket.data["slug"] = new_slug
        ticket.data.setdefault("log", []).append(
            log_line(f"renamed: '{old[0]}' ({old[1]}) -> '{ticket.data['title']}' ({new_slug})"))
        ticket.save()
    return ticket


def delete_ticket(raw_id: str, force: bool = False) -> str:
    with locked():
        ticket = get(raw_id)
        started = [t["id"] for t in ticket.tasks if t.get("status") != "todo"]
        if started and not force:
            raise TicketError(f"sub-tasks already started ({', '.join(started)}): use reject, or --force")
        dependents = [
            t["id"] for other in load_all() if other.id != ticket.id
            for t in other.tasks if any(d.startswith(ticket.id + ".") for d in t.get("depends_on", []))
        ]
        if dependents and not force:
            raise TicketError(f"other tickets depend on it: {', '.join(dependents)}")
        shutil.rmtree(ticket.folder)
    return ticket.id


# ------------------------------------------------------------------ sub-tasks

def add_task(raw_ticket: str, title: str, force: bool = False, **fields: Any) -> str:
    with mutate(raw_ticket) as ticket:
        gates = _gates()
        step = "tasks" if ticket.data["type"] == "feature" else "bug-fix"
        files = _coerce("files", fields.get("files")) or []
        _enforce(gates.check(step, ticket.id) + gates.scope_problems(ticket, files), force, ticket.data,
                 f"add sub-task to {ticket.id}")
        number = max((parse_id(t["id"])[2] for t in ticket.tasks), default=0) + 1
        task = {"id": f"{ticket.id}.{number}", "title": title, "status": "todo"}
        for key, value in fields.items():
            if value not in (None, [], ""):
                task[key] = _coerce(key, value)
        if task.get("depends_on"):
            task["depends_on"] = _resolve_deps(ticket, task["depends_on"])
        task["log"] = [log_line("created")]
        ticket.tasks.append(task)
    return task["id"]


def update_task(task_id: str, log: str | None = None, force: bool = False, **fields: Any) -> tuple[Ticket, dict]:
    with mutate(task_id) as ticket:
        task = ticket.task(task_id)
        for key, value in fields.items():
            if key not in TASK_FIELDS or key in ("id", "log"):
                raise TicketError(f"sub-task field '{key}' cannot be set")
            task[key] = _coerce(key, value)
        if "depends_on" in fields:
            task["depends_on"] = _resolve_deps(ticket, task["depends_on"])
        gates = _gates()
        if fields.get("status") == "in_progress":
            _enforce(gates.check("implement", task["id"]), force, task, f"start {task['id']}")
        if "files" in fields:
            _enforce(gates.scope_problems(ticket, task.get("files", [])), force, task, f"files of {task['id']}")
        if fields.get("status") == "done":
            _enforce(ds_trace_problems(task), force, task, f"{task['id']} done (design-system traceability)")
        changes = ", ".join(f"{k}={v}" for k, v in fields.items() if k != "notes")
        task.setdefault("log", []).append(log_line("; ".join(x for x in (changes, log) if x) or "updated"))
    return ticket, task


def delete_task(task_id: str) -> str:
    with mutate(task_id) as ticket:
        task = ticket.task(task_id)
        users = [t["id"] for t in ticket.tasks if task["id"] in t.get("depends_on", [])]
        if users:
            raise TicketError(f"{', '.join(users)} depend on {task['id']}")
        ticket.tasks.remove(task)
        ticket.data.setdefault("log", []).append(log_line(f"deleted sub-task {task['id']}: {task['title']}"))
    return task["id"]


def all_tasks() -> dict[str, tuple[Ticket, dict]]:
    return {t["id"]: (ticket, t) for ticket in load_all() for t in ticket.tasks}


def deps_done(task: dict, index: dict[str, tuple[Ticket, dict]]) -> bool:
    return all(d in index and index[d][1].get("status") == "done" for d in task.get("depends_on", []))


def next_task(raw_ticket: str | None = None) -> tuple[Ticket, dict] | None:
    index = all_tasks()
    wanted = get(raw_ticket).id if raw_ticket else None
    ready = [
        (ticket, task) for ticket, task in index.values()
        if task.get("status") == "todo" and deps_done(task, index)
        and ticket.status() not in ("done", "rejected") and (wanted is None or ticket.id == wanted)
    ]

    def key(item: tuple[Ticket, dict]) -> tuple:
        ticket, task = item
        priority = ticket.data.get("priority", "P2")
        return (PRIORITIES.index(priority) if priority in PRIORITIES else 9, ticket.id, parse_id(task["id"])[2])

    return min(ready, key=key, default=None)


# ------------------------------------------------------------------ design-system traceability

def _glob_regex(pattern: str) -> re.Pattern:
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(f"^{out}$")


def is_ui_file(path: str) -> bool:
    settings = config().get("design_system") or {}
    include = [_glob_regex(p) for p in settings.get("ui_files", [])]
    exclude = [_glob_regex(p) for p in settings.get("ui_exclude", [])]
    return any(r.match(path) for r in include) and not any(r.match(path) for r in exclude)


def catalog_components() -> set[str] | None:
    settings = config().get("design_system") or {}
    path = ROOT / settings.get("out_json", "")
    if not settings or not path.is_file():
        return None
    import json
    return {c["name"] for c in json.loads(path.read_text(encoding="utf-8"))["components"]}


def ds_trace_problems(task: dict, changed: set[str] | None = None) -> list[str]:
    """A sub-task touching UI files must declare its Ds components, which must exist and be used."""
    settings = config().get("design_system") or {}
    if not settings.get("enforce_trace"):
        return []
    ui = [f for f in task.get("files", []) if is_ui_file(f) and (changed is None or f in changed)]
    if not ui:
        return []
    declared = task.get("ds", [])
    tid = task["id"]
    if not declared:
        return [f"{tid}: touches UI ({', '.join(ui)}) but declares no Ds component — "
                f"query ds_search, then ./ag task set {tid} ds=DsButton,DsText"]
    problems = []
    known = catalog_components() or set()
    for name in declared:
        if name not in known:
            problems.append(f"{tid}: {name} is not in the design-system catalog (ds_search, or add it to :design-system)")
            continue
        sources = [(ROOT / f).read_text(encoding="utf-8") for f in ui if (ROOT / f).is_file()]
        if not any(re.search(rf"\b{re.escape(name)}\s*\(", s) for s in sources):
            problems.append(f"{tid}: {name} is declared but not used in {', '.join(ui)}")
    return problems


def trace_changed() -> list[str]:
    changed = set(changed_files())
    problems = []
    for ticket, task in all_tasks().values():
        if task.get("status") in ("in_progress", "review", "done"):
            problems += ds_trace_problems(task, changed)
    return problems


# ------------------------------------------------------------------ validation

def validate() -> list[str]:
    problems: list[str] = []
    tickets = load_all()
    index = all_tasks()
    components = catalog_components()
    seen: set[str] = set()
    slugs: dict[str, str] = {}
    for ticket in tickets:
        where = rel(ticket.folder / "ticket.yml")
        if ticket.id in seen:
            problems.append(f"{where}: duplicate id {ticket.id}")
        seen.add(ticket.id)
        slug = ticket.data.get("slug")
        if not slug:
            problems.append(f"{where}: missing slug (./ag ticket rename {ticket.id} --slug <slug>)")
        elif not SLUG_RE.match(slug):
            problems.append(f"{where}: invalid slug '{slug}' (lowercase kebab-case)")
        elif ticket.folder.name != f"{ticket.id}-{slug}":
            problems.append(f"{where}: folder must be named {ticket.id}-{slug}")
        elif slug in slugs:
            problems.append(f"{where}: slug '{slug}' also used by {slugs[slug]}")
        if slug:
            slugs.setdefault(slug, ticket.id)
        try:
            _check_ticket(ticket)
        except TicketError as error:
            problems.append(f"{where}: {error}")
        for task in ticket.tasks:
            if not task["id"].startswith(ticket.id + "."):
                problems.append(f"{where}: sub-task {task['id']} does not belong to {ticket.id}")
            for dep in task.get("depends_on", []):
                if dep not in index:
                    problems.append(f"{where}: {task['id']} depends on unknown {dep}")
            for ref in task.get("spec", []):
                path, anchor = resolve_ref(ticket, ref)
                if not path.exists():
                    problems.append(f"{where}: {task['id']} spec file not found {rel(path)}")
                elif anchor and extract_section(path, anchor) is None:
                    problems.append(f"{where}: {task['id']} anchor '{anchor}' not found in {rel(path)}")
            if components is not None:
                for name in task.get("ds", []):
                    if name not in components:
                        problems.append(f"{where}: {task['id']} unknown Ds component {name}")
    problems += _cycles(index)
    return problems


def _cycles(index: dict[str, tuple[Ticket, dict]]) -> list[str]:
    state: dict[str, int] = {}
    found: list[str] = []

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        for dep in index[node][1].get("depends_on", []):
            if dep not in index:
                continue
            if state.get(dep) == 1:
                found.append("dependency cycle: " + " -> ".join(stack[stack.index(dep):] + [dep]))
            elif state.get(dep) is None:
                visit(dep, stack + [dep])
        state[node] = 2

    for node in index:
        if state.get(node) is None:
            visit(node, [node])
    return found


# ------------------------------------------------------------------ context for agents

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+")


def resolve_ref(ticket: Ticket, ref: str) -> tuple[Path, str]:
    """FR-002 -> main doc; plan.md#Contrats -> ticket file; path/with/slash.md#x -> repo file."""
    ref = str(ref)
    if "#" in ref or ref.endswith(".md"):
        path, _, anchor = ref.partition("#")
        base = ROOT if "/" in path else ticket.folder
        return base / path, anchor
    return ticket.main_doc, ref


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def extract_section(path: Path, anchor: str) -> str | None:
    """Heading (slug or containing the id) -> until next heading of same level; list item -> item + continuation."""
    lines = path.read_text(encoding="utf-8").splitlines()
    token = re.compile(rf"(?<![\w-]){re.escape(anchor)}(?![\w-])", re.I)
    for index, line in enumerate(lines):
        heading = HEADING.match(line)
        if heading and (_slug(heading.group(2)) == _slug(anchor) or token.search(heading.group(2))):
            level, end = len(heading.group(1)), index + 1
            while end < len(lines):
                other = HEADING.match(lines[end])
                if other and len(other.group(1)) <= level:
                    break
                end += 1
            return "\n".join(lines[index:end]).strip()
        if not heading and token.search(line):
            item = LIST_ITEM.match(line)
            indent, end = (len(item.group(1)) if item else -1), index + 1
            while end < len(lines):
                nxt = lines[end]
                if not nxt.strip() or HEADING.match(nxt):
                    break
                nxt_item = LIST_ITEM.match(nxt)
                if item and nxt_item and len(nxt_item.group(1)) <= indent:
                    break
                if item and not nxt_item and (len(nxt) - len(nxt.lstrip())) <= indent:
                    break
                end += 1
            return "\n".join(lines[index:end]).strip()
    return None


def task_context(task_id: str) -> str:
    """Compact brief: the sub-task, its spec excerpts, files, Ds components, deps."""
    ticket = get(task_id)
    task = ticket.task(task_id)
    index = all_tasks()
    out = [f"# {task['id']} — {task['title']}",
           f"ticket: {ticket.id} {ticket.data['title']} ({ticket.data['type']}, {ticket.status()}) — {rel(ticket.folder)}/"]
    meta = [f"{k}: {task[k]}" for k in ("status", "size", "tier") if task.get(k)]
    out.append(" · ".join(meta))
    if task.get("depends_on"):
        out.append("depends on: " + ", ".join(
            f"{d} ({index[d][1].get('status') if d in index else 'missing'})" for d in task["depends_on"]))
    if task.get("notes"):
        out += ["", "## Notes", str(task["notes"]).strip()]
    if task.get("acceptance"):
        out += ["", "## Acceptance criteria"] + [f"- [ ] {a}" for a in task["acceptance"]]
    if task.get("files"):
        out += ["", "## Files"]
        for name in task["files"]:
            target = ROOT / name
            size = f"{sum(1 for _ in target.open(encoding='utf-8', errors='ignore'))} lines" if target.is_file() else "new"
            out.append(f"- {name} ({size}){'  [UI]' if is_ui_file(name) else ''}")
    if task.get("ds") or any(is_ui_file(f) for f in task.get("files", [])):
        out += ["", "## Design system (mandatory)"]
        if task.get("ds"):
            out.append("Call MCP `ds_component` for each before coding: " + ", ".join(task["ds"]))
        else:
            out.append("UI files but no Ds component declared: call `ds_search`, then `./ag task set "
                       f"{task['id']} ds=<Components>`.")
    if task.get("spec"):
        out += ["", "## Spec excerpts"]
        for ref in task["spec"]:
            path, anchor = resolve_ref(ticket, ref)
            out.append(f"<!-- {rel(path)}#{anchor} -->" if anchor else f"<!-- {rel(path)} -->")
            if not path.exists():
                out.append("(file not found)")
            elif anchor:
                out.append(extract_section(path, anchor) or f"(anchor not found — open {rel(path)})")
            else:
                text = path.read_text(encoding="utf-8").strip()
                lines = text.count("\n") + 1
                out.append(text if lines <= 80 else f"({lines} lines — read only the needed sections)")
    recent = task.get("log", [])[-3:]
    if recent:
        out += ["", "## Recent log"] + [f"- {entry}" for entry in recent]
    return "\n".join(out) + "\n"


def ticket_line(ticket: Ticket) -> str:
    done, total = ticket.progress()
    progress = f" [{done}/{total}]" if total else ""
    labels = f"  #{' #'.join(ticket.data['labels'])}" if ticket.data.get("labels") else ""
    return f"{ticket.id} {ticket.status():<8} {ticket.data.get('priority', '--')}  {ticket.data['title']}{progress}{labels}"


def task_line(task: dict, index: dict[str, tuple[Ticket, dict]]) -> str:
    waiting = [d for d in task.get("depends_on", []) if d not in index or index[d][1].get("status") != "done"]
    extra = f"  ⏳{','.join(waiting)}" if waiting else ""
    return f"  {task['id']:<9} {task.get('status', 'todo'):<11} {task.get('size', '-')}  {task['title']}{extra}"


# ------------------------------------------------------------------ export and audit

def export_data(include_closed: bool = True) -> list[dict[str, Any]]:
    """Stable, tool-neutral view of every ticket with its sub-tasks (feed it to an issue tracker importer)."""
    out = []
    for ticket in load_all():
        if not include_closed and ticket.status() in ("done", "rejected"):
            continue
        done, total = ticket.progress()
        out.append({
            "id": ticket.id, "type": ticket.data.get("type"), "title": ticket.data.get("title"), "slug": ticket.slug,
            "status": ticket.status(), "priority": ticket.data.get("priority"), "labels": ticket.data.get("labels", []),
            "assignee": ticket.data.get("assignee"), "created": ticket.data.get("created"), "updated": ticket.data.get("updated"),
            "folder": rel(ticket.folder), "docs": sorted(p.name for p in ticket.folder.glob("*.md")),
            "progress": {"done": done, "total": total},
            "subtasks": [{k: task.get(k) for k in ("id", "title", "status", "size", "files", "ds", "spec", "depends_on",
                                                    "acceptance", "assignee") if task.get(k) not in (None, [], "")}
                         for task in ticket.tasks],
        })
    return out


def forced_entries() -> list[dict[str, str]]:
    """Every bypassed gate recorded in ticket logs: owner id, timestamp, agent, reason."""
    pattern = re.compile(r"^(?P<when>\S+) \[(?P<who>[^\]]*)\] FORCED (?P<what>.*)$")
    entries = []
    for ticket in load_all():
        for owner, lines in [(ticket.id, ticket.data.get("log", []) or [])] + [(t["id"], t.get("log", []) or []) for t in ticket.tasks]:
            for line in lines:
                match = pattern.match(str(line))
                if match:
                    entries.append({"id": owner, "ticket": ticket.id, "when": match["when"], "agent": match["who"],
                                    "what": match["what"]})
    return entries
