# Worked example: a ticket from `spec` to `done`

`F-001-example-login-form/` is a complete feature ticket produced with the real CLI (`./ag`), so it passes every gate:
`spec.md` → `plan.md` → two sub-tasks (one touching UI, declaring `ds=DsTextField,DsButton`) → `review.md` (APPROVE) → `done`.

It lives here, **not** in `tickets/`, so it never shows on your board or counts in `./ag ticket validate`.
`tools/tests/test_tickets.py` copies it into a scratch repo and checks that it still validates, so it cannot rot.

## Try it

```bash
cp -R docs/agentic/example-ticket/F-001-example-login-form tickets/   # your own F-001 may clash: rename first
./ag ticket show F-001
./ag gate done F-001      # OK: all sub-tasks done + review APPROVE
```

## The sequence it follows

```text
./ag ticket new feature "Email login form" --slug example-login-form
(/sdd-specify)  spec.md with FR-001…           → ./ag gate plan F-001
(/sdd-plan)     plan.md: approach, impacted modules
(/sdd-tasks)    ./ag task add F-001 "…" --files … --spec FR-001 [--ds DsButton] [--deps 1] --accept "…"
(/sdd-implement) ./ag task start F-001.1 … ./ag check verify … ./ag task done F-001.1
(/sdd-review)   review.md with `- Verdict : APPROVE`
./ag ticket done F-001
```

Specs, plans and reviews are written in French by convention (see `AGENTS.md`); code and commit messages in English.
