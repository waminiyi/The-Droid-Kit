# tickets/

One folder per **ticket** (what we deliver): `F-012-<slug>/` for a feature, `B-007-<slug>/` for a bug.
The slug (lowercase kebab-case, unique) comes from the title or `--slug login-crash`; commands accept the id or the slug.
Change title/slug with `./ag ticket rename F-012 "New title" [--slug x]` (renames the folder).
Its **sub-tasks** (how we implement it, derived from the plan) live in its `ticket.yml`: `F-012.1`, `F-012.2`…
Edit through `./ag ticket …` / `./ag task …` (they validate values, keep the log and lock against parallel agents).
Boards: `./ag board` (terminal) · `./ag ticket serve` (web, http://127.0.0.1:8765). The web board has a **+ New ticket** form (type, priority, title, description, optional "assess first"): it runs the same code as `./ag ticket new`, so ids are scanned and claimed the same way. It listens on localhost only and accepts writes only from its own page. CLI equivalent: `./ag ticket new bug "title" --description "report"`.

```
F-012-connexion-par-email/        B-007-crash-panier-vide/
├── ticket.yml                    ├── ticket.yml
├── idea.md      legacy only      └── bug.md   assessment, fix scope, fix, verification
│                                              (/sdd-bug-assess → /sdd-bug-fix → /sdd-bug-test)
├── spec.md      /sdd-specify (including clarification)
├── plan.md      /sdd-plan (including sub-tasks)
└── review.md    /sdd-review
```

```yaml
id: F-012
type: feature                 # feature | bug
title: Connexion par email
slug: connexion-par-email      # = folder suffix, unique
status: plan                  # idea | spec | plan | done | rejected (set) — dev | review (computed from sub-tasks)
priority: P1                  # P0..P3
labels: [auth]
assignee: alice
created: 2026-12-07T10:00+01:00
updated: …
subtasks:
  - id: F-012.2
    title: Login screen
    status: todo              # todo | in_progress | blocked | review | done
    size: M                   # S | M | L
    tier: medium              # model needed: small | medium | large
    depends_on: [F-012.1]
    parallel: false
    files: [feature/login/src/main/kotlin/…/ui/LoginScreen.kt]
    ds: [DsTextField, DsButton]   # mandatory for UI files, checked against the catalog and the code
    spec: [FR-002, US1]           # ids in spec.md/bug.md, or plan.md#section
    acceptance: [invalid email shows the error state]
    notes: …
    assignee: claude          # set by `task start` from $AGENT_NAME
    log: [2026-12-07T10:00+01:00 [claude] created]
log: [2026-12-07T10:00+01:00 [alice] created]
```

Gates read front matter keys of the ticket documents (see docs/agentic/README.md), not headings. `./ag gate <step> <ID>` checks the prerequisites of a step; `task add/start`, `ticket set status` and `ticket done` enforce them (`--force` bypasses and is logged).

Lifecycle commands: `ticket set F-012 key=value` · `ticket reject F-012 "reason"` · `ticket done F-012` · `ticket delete F-012 [--force]` (refused once work started: prefer reject) · `task set|delete F-012.3`.
