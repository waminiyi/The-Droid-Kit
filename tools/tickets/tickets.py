#!/usr/bin/env python3
"""Tickets (F-012 feature, B-007 bug) and their sub-tasks (F-012.3), stored in tickets/<ID>-<slug>/ticket.yml.

Tickets   ./ag ticket new feature|bug "title" [--slug login-crash] [--priority P1] [--labels a,b] [--doc idea]
          ./ag ticket list [--all] [--status dev] [--type bug] [--label x]
          ./ag ticket show F-012|login-crash · set F-012 priority=P1 · rename F-012 "title" [--slug x]
          ./ag ticket done F-012 · reject F-012 "reason"
          ./ag ticket delete F-012 [--force] · board · serve [--port 8765] · validate
          ./ag ticket claims            ids claimed on the remote (refs/ag/ids/*), also unpushed tickets
          ./ag ticket export [--format json|md] [--open]   hand tickets to an issue tracker importer
          ./ag ticket audit [--strict]  every --force ever used, and whether a human approved it
Sub-tasks ./ag task add F-012 "title" --files a.kt,b.kt --spec FR-001,US1 --ds DsButton --accept "…" --deps 1,2
          ./ag task next [--ticket F-012] [--context] · show F-012.3 [--context]
          ./ag task start|done|review|reopen F-012.3 · block F-012.3 "reason" · log F-012.3 "msg"
          ./ag task set F-012.3 key=value … · delete F-012.3 · trace (design-system traceability on changed files)
Gates     ./ag gate <specify|clarify|plan|tasks|analyze|implement|review|bug-fix|bug-test|done> <ID>
          (task add/start, ticket set status and ticket done enforce them; --force bypasses, logged)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import store  # noqa: E402
from store import TicketError  # noqa: E402


def _pairs(pairs: list[str]) -> dict[str, str]:
    fields = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise TicketError(f"expected key=value, got '{pair}'")
        fields[key.strip()] = value.strip()
    return fields


# ------------------------------------------------------------------ tickets

def ticket_new(args) -> int:
    labels = [x.strip() for x in (args.labels or "").split(",") if x.strip()]
    ticket = store.create_ticket(args.type, args.title, args.priority, labels, args.doc, args.slug, args.description)
    files = ", ".join(sorted(p.name for p in ticket.folder.glob("*.md")))
    print(f"{ticket.id} created (slug: {ticket.slug}): {store.rel(ticket.folder)}/  ({files})")
    return 0


def ticket_list(args) -> int:
    tickets = [
        t for t in store.load_all()
        if (args.all or args.status or t.status() not in ("done", "rejected"))
        and (not args.status or t.status() == args.status)
        and (not args.type or t.data.get("type") == args.type)
        and (not args.label or args.label in t.data.get("labels", []))
    ]
    if args.json:
        print(json.dumps([{**t.ordered(), "status": t.status()} for t in tickets], ensure_ascii=False, indent=1))
    else:
        print("\n".join(store.ticket_line(t) for t in tickets) or "(no tickets)")
    return 0


def ticket_show(args) -> int:
    ticket = store.get(args.id)
    index = store.all_tasks()
    print(store.ticket_line(ticket))
    print(f"folder: {store.rel(ticket.folder)}/  docs: {', '.join(sorted(p.name for p in ticket.folder.glob('*.md')))}")
    for task in ticket.tasks:
        print(store.task_line(task, index))
    return 0


def ticket_set(args) -> int:
    ticket = store.update_ticket(args.id, force=args.force, **_pairs(args.pairs))
    print(f"{ticket.id} updated")
    return 0


def ticket_rename(args) -> int:
    ticket = store.rename_ticket(args.id, args.title, args.slug)
    print(f"{ticket.id} -> '{ticket.data['title']}'  {store.rel(ticket.folder)}/")
    return 0


def gate(args) -> int:
    import gates
    problems = gates.check(args.step, args.id)
    ticket = store.get(args.id)
    target = args.id if "." in args.id else ticket.id
    if problems:
        print(f"gate {args.step} {target}: BLOCKED\n  " + "\n  ".join(problems))
        return 1
    print(f"gate {args.step} {target}: OK")
    return 0


def ticket_status(status: str):
    def run(args) -> int:
        ticket = store.update_ticket(args.id, log=getattr(args, "reason", None), force=getattr(args, "force", False),
                                     status=status)
        print(f"{ticket.id} -> {status}")
        return 0
    return run


def ticket_delete(args) -> int:
    print(f"{store.delete_ticket(args.id, args.force)} deleted")
    return 0


def ticket_board(_args) -> int:
    tickets = store.load_all()
    index = store.all_tasks()
    for status in store.TICKET_STATUSES:
        group = [t for t in tickets if t.status() == status]
        if not group:
            continue
        print(f"── {status} ({len(group)})")
        for ticket in group:
            print("  " + store.ticket_line(ticket))
            if status == "dev":
                for task in ticket.tasks:
                    if task.get("status") != "done":
                        print("  " + store.task_line(task, index))
    return 0 if tickets else print("(no tickets)") or 0


def ticket_validate(_args) -> int:
    problems = store.validate()
    if problems:
        print("\n".join(problems))
        return 1
    print(f"tickets: {len(store.load_all())} valid")
    return 0


def ticket_claims(_args) -> int:
    import ids
    claims = ids.list_claims()
    known = {t.id for t in store.load_all()}
    for claim in claims:
        here = "ticket here" if claim["id"] in known else "not in this checkout"
        print(f"{claim['id']}  {claim['slug']:<28} {claim['author']}, {claim['date']}  ({here})")
    print(f"{len(claims)} claim(s) on '{ids.remote_name()}'" if ids.has_remote() else "no git remote: nothing to list")
    return 0


def ticket_export(args) -> int:
    data = store.export_data(include_closed=not args.open)
    if args.format == "json":
        print(json.dumps(data, indent=1, ensure_ascii=False))
        return 0
    print("| id | type | status | priority | title | progress |\n|---|---|---|---|---|---|")
    for t in data:
        print(f"| {t['id']} | {t['type']} | {t['status']} | {t['priority'] or ''} | {t['title']} | "
              f"{t['progress']['done']}/{t['progress']['total']} |")
    return 0


def ticket_audit(args) -> int:
    import yaml
    path = store.ROOT / ".agents" / "approvals.yml"
    approved = {str(e.get("id")) for e in ((yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("forced", []) or [])} \
        if path.is_file() else set()
    entries = store.forced_entries()
    unapproved = 0
    for e in entries:
        ok = e["id"] in approved or e["ticket"] in approved
        unapproved += not ok
        print(f"{'approved  ' if ok else 'UNAPPROVED'} {e['id']:<9} {e['when']} [{e['agent']}] {e['what'][:110]}")
    print(f"audit: {len(entries)} forced action(s), {unapproved} without human approval")
    return 1 if args.strict and unapproved else 0


def ticket_serve(args) -> int:
    from server import serve
    serve(args.port, open_browser=not args.no_open)
    return 0


# ------------------------------------------------------------------ sub-tasks

def task_add(args) -> int:
    task_id = store.add_task(
        args.ticket, args.title, force=args.force, size=args.size, tier=args.tier, depends_on=args.deps,
        parallel=True if args.parallel else None, files=args.files, spec=args.spec, ds=args.ds,
        acceptance=args.accept or [], notes=args.notes,
    )
    print(f"{task_id} added")
    return 0


def task_next(args) -> int:
    found = store.next_task(args.ticket)
    if not found:
        print("no ready sub-task (all done, blocked, or waiting on dependencies)")
        return 1
    _, task = found
    print(store.task_context(task["id"]) if args.context else store.task_line(task, store.all_tasks()).strip())
    return 0


def task_show(args) -> int:
    if args.context:
        print(store.task_context(args.id), end="")
    else:
        ticket = store.get(args.id)
        print(store.dump_yaml({k: v for k, v in ticket.task(args.id).items()}), end="")
    return 0


def task_status(status: str):
    def run(args) -> int:
        fields = {"status": status}
        if status == "in_progress":
            fields["assignee"] = os.environ.get("AGENT_NAME", "agent")
        ticket, task = store.update_task(args.id, log=getattr(args, "reason", None),
                                         force=getattr(args, "force", False), **fields)
        print(f"{task['id']} -> {status}")
        if status == "done":
            found = store.next_task(ticket.id)
            print(f"next: {found[1]['id']} {found[1]['title']}" if found else
                  f"{ticket.id}: no ready sub-task left ({ticket.status()})")
        return 0
    return run


def task_set(args) -> int:
    fields = _pairs(args.pairs)
    if "deps" in fields:
        fields["depends_on"] = fields.pop("deps")
    _, task = store.update_task(args.id, force=args.force, **fields)
    print(f"{task['id']} updated")
    return 0


def task_log(args) -> int:
    store.update_task(args.id, log=args.message)
    print("logged")
    return 0


def task_delete(args) -> int:
    print(f"{store.delete_task(args.id)} deleted")
    return 0


def task_trace(_args) -> int:
    problems = store.trace_changed()
    if problems:
        print("\n".join(problems))
        return 1
    print("ds-trace: ok")
    return 0


# ------------------------------------------------------------------ parser

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ag", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    groups = parser.add_subparsers(dest="group", required=True)

    tk = groups.add_parser("ticket", help="tickets (features and bugs)").add_subparsers(dest="cmd", required=True)
    p = tk.add_parser("new", help="create a ticket and its documents")
    p.add_argument("type", choices=list(store.TICKET_TYPES))
    p.add_argument("title")
    p.add_argument("--priority", default="P2", choices=store.PRIORITIES)
    p.add_argument("--labels", help="comma-separated")
    p.add_argument("--doc", action="append", choices=["idea", "spec"], help="feature only (default: spec)")
    p.add_argument("--slug", help="short kebab-case handle (default: from title), e.g. login-crash")
    p.add_argument("--description", default="", help="text put in the ticket document (the bug report, the idea)")
    p.set_defaults(func=ticket_new)
    p = tk.add_parser("list", help="open tickets (--all for done/rejected)")
    p.add_argument("--all", action="store_true")
    p.add_argument("--status", choices=store.TICKET_STATUSES)
    p.add_argument("--type", choices=list(store.TICKET_TYPES))
    p.add_argument("--label")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=ticket_list)
    p = tk.add_parser("show", help="ticket + its sub-tasks")
    p.add_argument("id")
    p.set_defaults(func=ticket_show)
    p = tk.add_parser("set", help="priority=P1, labels=a,b, assignee=…, status=idea|spec|plan (gated)")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+")
    p.add_argument("--force", action="store_true", help="bypass the step gate (logged)")
    p.set_defaults(func=ticket_set)
    p = tk.add_parser("rename", help="new title and/or slug; renames the folder")
    p.add_argument("id")
    p.add_argument("title", nargs="?")
    p.add_argument("--slug")
    p.set_defaults(func=ticket_rename)
    p = tk.add_parser("done", help="close a ticket (gated: sub-tasks done + review APPROVE / bug verified)")
    p.add_argument("id")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=ticket_status("done"))
    p = tk.add_parser("reject", help="reject a ticket (kept for history)")
    p.add_argument("id")
    p.add_argument("reason")
    p.set_defaults(func=ticket_status("rejected"))
    p = tk.add_parser("delete", help="delete a ticket folder (refused if work started, unless --force)")
    p.add_argument("id")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=ticket_delete)
    tk.add_parser("board", help="terminal board").set_defaults(func=ticket_board)
    tk.add_parser("claims", help="ids claimed on the remote").set_defaults(func=ticket_claims)
    p = tk.add_parser("export", help="all tickets as json or a markdown table")
    p.add_argument("--format", choices=["json", "md"], default="json")
    p.add_argument("--open", action="store_true", help="skip done and rejected tickets")
    p.set_defaults(func=ticket_export)
    p = tk.add_parser("audit", help="list every bypassed gate (--force) and its approval")
    p.add_argument("--strict", action="store_true", help="exit 1 if any is not approved in .agents/approvals.yml")
    p.set_defaults(func=ticket_audit)
    tk.add_parser("validate", help="ids, statuses, deps, cycles, spec anchors, Ds names").set_defaults(func=ticket_validate)
    p = tk.add_parser("serve", help="web board on localhost")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-open", action="store_true")
    p.set_defaults(func=ticket_serve)

    ts = groups.add_parser("task", help="sub-tasks of a ticket").add_subparsers(dest="cmd", required=True)
    p = ts.add_parser("add", help="add a sub-task to a ticket")
    p.add_argument("ticket")
    p.add_argument("title")
    p.add_argument("--size", choices=store.SIZES)
    p.add_argument("--tier", choices=store.TIERS, help="model tier needed")
    p.add_argument("--deps", help="sub-task numbers of the same ticket (1,2) or full ids")
    p.add_argument("--parallel", action="store_true")
    p.add_argument("--files", help="comma-separated paths to create/modify")
    p.add_argument("--spec", help="refs: FR-001,US1 (main doc) or plan.md#contrats")
    p.add_argument("--ds", help="Ds components used (mandatory for UI files)")
    p.add_argument("--accept", action="append", help="acceptance criterion (repeatable)")
    p.add_argument("--notes")
    p.add_argument("--force", action="store_true", help="bypass the step gate / fix scope (logged)")
    p.set_defaults(func=task_add)
    p = ts.add_parser("next", help="highest-priority ready sub-task")
    p.add_argument("--ticket")
    p.add_argument("--context", action="store_true")
    p.set_defaults(func=task_next)
    p = ts.add_parser("show", help="a sub-task (--context = agent brief)")
    p.add_argument("id")
    p.add_argument("--context", action="store_true")
    p.set_defaults(func=task_show)
    for name, status in (("start", "in_progress"), ("review", "review"), ("reopen", "todo")):
        p = ts.add_parser(name, help=f"status {status}" + (" (gated: prerequisites + deps done)" if name == "start" else ""))
        p.add_argument("id")
        p.add_argument("--force", action="store_true")
        p.set_defaults(func=task_status(status))
    p = ts.add_parser("done", help="status done (checks design-system traceability)")
    p.add_argument("id")
    p.add_argument("--force", action="store_true", help="skip the traceability check (logged)")
    p.set_defaults(func=task_status("done"))
    p = ts.add_parser("block", help="status blocked with a reason")
    p.add_argument("id")
    p.add_argument("reason")
    p.set_defaults(func=task_status("blocked"))
    p = ts.add_parser("set", help="key=value (lists comma-separated): title, files, ds, spec, deps…")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=task_set)
    p = ts.add_parser("log", help="append a log line")
    p.add_argument("id")
    p.add_argument("message")
    p.set_defaults(func=task_log)
    p = ts.add_parser("delete", help="delete a sub-task (refused if others depend on it)")
    p.add_argument("id")
    p.set_defaults(func=task_delete)
    ts.add_parser("trace", help="design-system traceability on changed files").set_defaults(func=task_trace)

    import gates
    p = groups.add_parser("gate", help="check the prerequisites of a workflow step")
    p.add_argument("step", choices=list(gates.STEPS))
    p.add_argument("id", help="ticket id or slug (sub-task id for implement)")
    p.set_defaults(func=gate)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except TicketError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
