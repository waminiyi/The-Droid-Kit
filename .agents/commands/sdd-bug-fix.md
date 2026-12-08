---
description: "Fix an assessed bug, test first, within the assessed scope"
argument-hint: "<B-007 | slug=login-crash>"
tier: medium
claude_model: sonnet
---
Fix bug: $ARGUMENTS

1. `./ag gate bug-fix <ID>`. If BLOCKED, stop and report what is missing (usually: run `/sdd-bug-assess`).
2. Read the ticket's `bug.md` (Reproduction, Analyse, Périmètre du correctif, Plan de correction). It is your whole brief.
3. Create 1–3 sub-tasks, files strictly from the scope: `./ag task add <ID> "Regression test + fix" --files <scope files> --spec analyse --accept "test X fails before the fix and passes after"` (+ `--ds` for UI files); one more per other occurrence if the plan lists any.
4. For each sub-task: `./ag task start <ID>.n`, write the failing test first and confirm with `./ag check verify` that it fails for the right reason, then fix the root cause with the smallest change. No opportunistic refactor (log it as a new ticket instead).
5. Stay within the scope. If new evidence requires another file: stop, add it to `## Périmètre du correctif` with the reason, tell the human, then `./ag task set <ID>.n files=…`.
6. `./ag check verify` green, then `./ag task done <ID>.n`.
7. Fill `## Correctif` (change, test name, scope extensions). Reply with the change summary and next step `/sdd-bug-test <ID>`.
