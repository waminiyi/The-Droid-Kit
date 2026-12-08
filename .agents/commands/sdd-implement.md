---
description: "Implement one sub-task with tests, harness-verified"
argument-hint: "[F-012.3 | F-012]"
tier: medium
claude_model: sonnet
---
Implement: $ARGUMENTS (a sub-task id; a ticket id = its next ready sub-task; empty = `./ag task next`).

ONE sub-task, then stop and report (the human decides whether to continue):

**Gate first:** `./ag gate implement <sub-task ID>` (`./ag task start` enforces it too). If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

1. `./ag task show <ID> --context` (or `./ag task next --ticket <ticket> --context`): this is your whole brief. `./ag task start <ID>`.
2. Read only the listed files (line ranges when large) and what the code graph says they directly depend on.
3. UI files (if the design system is set up): call MCP `ds_component` for every component listed in `ds` before writing code; `ds_search` if you need another one, then add it: `./ag task set <ID> ds=…`. Never guess parameters, never inline a missing component.
4. Write the tests first when behavior is specified (ViewModel, use case).
5. Implement the minimum that meets the acceptance criteria. Follow the constitution; mirror neighboring code.
6. `./ag check verify`. Fix findings. Max 3 attempts on the same issue, then `./ag task block <ID> "<why>"` and stop.
7. Touched files outside the list? Say so and `./ag task log <ID> "extra files: …"`.
8. `./ag task done <ID>` (it re-checks design-system traceability) only when checks are green and every criterion is met.
9. Reply in ≤ 8 lines: files changed, tests added, harness result, follow-ups, next sub-task or `/sdd-review <ticket>`.
