---
description: "Verify a bug fix against the original reproduction (read-only on source)"
argument-hint: "<B-007 | slug=login-crash>"
tier: medium
claude_model: sonnet
---
Verify the fix of bug: $ARGUMENTS

READ-ONLY on source code: you only write the ticket's `bug.md`.

1. `./ag gate bug-test <ID>`. If BLOCKED, stop and report (fix sub-tasks not done, or assessment incomplete).
2. Re-run the original `## Reproduction` exactly as written. If it is manual (device/emulator), give the human the steps and wait for the result.
3. Run `./ag check verify` and confirm the regression test named in `## Correctif` exists and passes.
4. Check the other occurrences listed in `## Plan de correction` are handled or ticketed.
5. Fill `## Vérification`: what was re-run and the results, ending with `Verdict : résolu` or `Verdict : non résolu`.
6. Résolu: fill `## Leçon` (propose a Pitfalls line for project.md if generalizable), then `./ag ticket done <ID>` (it checks this verdict). Non résolu: add a sub-task describing what still fails and send back to `/sdd-bug-fix <ID>`.
7. Reply: verdict, evidence (1–3 lines), ticket status.
