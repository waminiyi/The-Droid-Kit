---
description: "Read-only consistency check of a ticket (spec, plan, sub-tasks) before implementing"
argument-hint: "<F-012>"
tier: large
---
Analyze ticket $ARGUMENTS. READ-ONLY: do not modify any file.

**Gate first:** `./ag gate analyze <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

Inputs: `spec.md`, `plan.md`, `ticket.yml` of the ticket, `.agents/memory/constitution.md`.

Detect and report:
1. Coverage: FR/NFR/AC without sub-task; sub-tasks referencing no requirement; anchors that don't exist.
2. Inconsistency: terms differing from the Glossary, plan contradicting spec, sub-tasks contradicting plan (files, order).
3. Constitution violations (cite `C-n`): always CRITICAL.
4. Ambiguity left: vague words ("fast", "user-friendly") without measurable criterion.
5. Sub-task quality: too big (> 5 files or several stories), missing acceptance, wrong dependency order, missing tests.
6. Design system (if set up): UI sub-tasks without `ds`, components not in the catalog (`ds_search`), missing components not planned.

Output one table: `| ID | Severity (CRITICAL/HIGH/MEDIUM/LOW) | Location | Finding | Fix |`, then `n/m requirements covered`, then "Ready to implement" or the commands to run first. Max 25 findings, most severe first.
