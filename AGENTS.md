# AGENTS.md

Android app, Kotlin + Jetpack Compose, Gradle multi-module.
This file is the entry point for every coding agent. Keep it short: details live in the files it links to and are loaded **only when needed**.

## Always-on rules

- Obey `.agents/memory/constitution.md` (non-negotiable). Read it once per session.
- Project facts, glossary and known pitfalls: `.agents/memory/project.md`.
- Everything is written in English: code, identifiers, KDoc, commit messages, specs, plans, reviews, tickets and comments.
- Never add a dependency, module or architectural pattern without an ADR (`./ag adr new "title"`).
- Never delete or reject a ticket unless the human asks. Never use `--force` unless the human asks.
- Never edit `.agents/approvals.yml`, never `git commit --no-verify`, never add an entry to a `*-baseline.xml`: `./ag guard` (pre-commit + CI) rejects them. Fix the finding instead.
- Never add a `Co-authored-by` trailer to commits.
- Done = `./ag check verify` is green + acceptance criteria met + sub-task status updated.

## Design system: mandatory before any UI code

UI rules are in constitution C-2. Before writing or changing UI code you MUST:
1. call MCP `ds_search` for each UI element you need, then `ds_component` for each component you use (never guess parameters, never browse `design-system/src`). No MCP tools loaded? Same answers from the terminal: `./ag ds search "<need>"`, `./ag ds component <Name>`;
1. declare them on the sub-task: `./ag task set F-012.3 ds=DsButton,DsTextField`;
1. if nothing fits, stop: add a `:design-system` sub-task (or ask), never build the component inline.

`./ag task done` and `./ag check verify` refuse a UI sub-task whose declared components are missing, unknown or unused; detekt rejects Material components, raw colors and dp/sp literals.

## Context budget (cost control)

Read the least possible, in this order:

1. **Code navigation**: code-graph MCP tools if available (`codegraph_explore` first, then `codegraph_search` / `codegraph_callers` / `codegraph_impact`), else `./ag find <Name>` (declarations with file:line), else `rg -n` with a precise pattern. Read files by line range. Never list or read whole directories "to get a feel".
1. **Work brief**: `./ag task show F-012.3 --context` prints the sub-task + only the referenced spec sections + the files to touch.
1. **Builds**: always `./ag check <profile>`. Never run raw `./gradlew` (logs are huge; the harness prints one line per finding).
1. Do not re-read a file you just edited. Do not paste big outputs back into the conversation.

## Tickets and sub-tasks

A **ticket** is what we deliver: feature `F-012` or bug `B-007`, in `tickets/<ID>-<slug>/` (`ticket.yml`, `spec.md` or `bug.md`, `plan.md`, `review.md`). Commands accept the id or the slug (`login-crash`).
A **sub-task** is how we implement it, derived from the plan: `F-012.3`, stored in the ticket's `ticket.yml`. Edit through `./ag`, never by hand.

| Need | Command |
|---|---|
| Next sub-task to do | `./ag task next [--ticket F-012] --context` |
| Start / finish / block | `./ag task start F-012.3` · `./ag task done F-012.3` · `./ag task block F-012.3 "reason"` |
| Log progress | `./ag task log F-012.3 "message"` |
| Add a sub-task | `./ag task add F-012 "title" --files a.kt,b.kt --spec FR-001,US1 --ds DsButton --accept "…" --deps 1` |
| Update | `./ag task set F-012.3 key=value` · `./ag ticket set F-012 priority=P1` |
| New ticket | `./ag ticket new feature "title"` · `./ag ticket new bug "title" --slug login-crash` · rename: `./ag ticket rename F-012 "title"` |
| Step prerequisites | `./ag gate <specify\|clarify\|plan\|tasks\|analyze\|implement\|review\|bug-fix\|bug-test\|done> <ID>` |
| Overview | `./ag ticket list` · `./ag ticket show F-012` · `./ag board` |
| Checks | `./ag check fast` (detekt + lint) · `./ag check verify` (+ unit tests, before "done") · `./ag check full` (CI) |
| Design-system catalog | `./ag ds` after any change in `:design-system` |
| Find code, no code graph | `./ag find <Name> [--kind class\|fun\|val]` |
| Ticket ids, sync, audit | `./ag ticket claims` (ids claimed on the remote) · `./ag ticket export [--format md]` · `./ag ticket audit` |
| Guard / health | `./ag guard` (baselines never grow, no hand-edited gates) · `./ag doctor` · `./ag selftest` (tooling tests) · `./ag bootstrap` (fresh clone) · `./ag docs --check` · `./ag init --check` |

## Workflow (spec-driven)

Feature: `/sdd-specify → /sdd-plan → /sdd-implement → /sdd-review`. Specify analyzes and clarifies before creating a new ticket; plan creates sub-tasks; implement validates and commits each sub-task separately.
Bug: `/sdd-bug-assess "<report>" slug=login-crash` (read-only, fills `bug.md`) → `/sdd-bug-fix <ID>` (test first, only the files of the assessed scope) → `/sdd-bug-test <ID>` (re-runs the original reproduction).

Existing-ticket steps are gated: commands check `./ag gate <step> <ID>` and stop if prerequisites are missing. `./ag task add/start`, `./ag ticket set status=…` and `./ag ticket done` enforce the critical gates.
Memory: `/sdd-remember`. Each command lives in `.agents/commands/`; if your tool has no slash commands and the user writes `/sdd-plan …`, read `.agents/commands/sdd-plan.md` and follow it.

Ticket status: `idea → spec → plan → dev → review → done` (`dev`/`review` are computed from sub-tasks; `rejected` for NO-GO).

## Stop and ask the human when

- a requirement is ambiguous and the answer changes the design,
- a constitution rule would have to be broken,
- a change touches > 10 files or a public API not listed in the plan,
- `./ag check` fails 3 times on the same issue.
