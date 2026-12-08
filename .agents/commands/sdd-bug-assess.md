---
description: "Assess a bug report (read-only): confirm it, reproduce it, find the cause, scope the fix"
argument-hint: "\"<bug report>\" [slug=login-crash] | <B-007>"
tier: large
---
Assess this bug: $ARGUMENTS

READ-ONLY on source code: you only write the ticket's `bug.md`. Never edit, create or delete source files here.

1. Ticket: an existing id or slug → `./ag ticket show <ID>`. Otherwise create it, passing the slug if one was given (`slug=x`): `./ag ticket new bug "<short title>" --slug <x> [--priority P0|P1]`. If the slug is taken, ask the human for another (suggest `<slug>-2`).
2. Copy the report verbatim into `## Rapport`, then fill `## Symptôme`.
3. `## Reproduction`: re-runnable steps (a test, a command, or precise manual steps) with expected vs actual. Ask the human only for what you cannot infer.
4. `## Analyse`: from the symptom (screen, message, stack trace), follow the code graph (callers/references) toward the cause; read line ranges only. List suspected code paths as `file:line`, the root cause, and the hypotheses you rejected.
5. `## Périmètre du correctif`: the files the fix may touch, one per line in backticks. Keep it minimal: `/sdd-bug-fix` and `./ag task add` refuse files outside it.
6. `## Plan de correction`: regression test (lowest possible layer), minimal change, other occurrences of the same pattern, regression risks.
7. Set `- Verdict :` to `bug confirmé`, `pas un bug` (explain; the human may `./ag ticket reject`), or `infos manquantes` (list the questions).
8. Check: `./ag gate bug-fix <ID>`. Reply with: id and slug, verdict, root cause (1–2 lines), fix scope, and next step `/sdd-bug-fix <ID>` for the human to review first.
