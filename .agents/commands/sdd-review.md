---
description: "Review a ticket's changes against spec, constitution and design system"
argument-hint: "[F-012 | F-012.3 | git range]"
tier: large
---
Review: $ARGUMENTS (ticket ID, sub-task ID or git range; resolve the ticket before running its gate). Include the ticket's committed sub-task changes, not just uncommitted work.

**Gate first:** `./ag gate review <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

1. Scope the diff: `git diff --stat <range>`, then `git diff <range> -- <file>` file by file (never the whole diff at once if > 400 lines).
2. Load expectations: `spec.md` (or `bug.md`) + `plan.md` + `./ag ticket show <ID>`; for one sub-task, `./ag task show <ID> --context`.
3. Run `./ag check verify` and include its summary.
4. Look for, in this order:
   - correctness bugs, race conditions, lifecycle leaks, unhandled error paths, missing UI states;
   - requirements not implemented or not tested; tests that don't assert the behavior;
   - constitution violations (C-n); design-system misuse that detekt cannot see (wrong component for the need, `ds_component` usage rules ignored); new dependency without ADR;
   - readability: naming, duplication, dead code.
5. Don't report what detekt/lint already report. Don't praise.
6. Write `review.md` in the ticket folder from `.agents/templates/review.md` (inline reply for a single sub-task). Each finding: file:line, rule, concrete fix.
7. Set `verdict` in the review front matter: `approve` only with zero BLOCKER/MAJOR (then the human closes with `./ag ticket done <ID>`), else `changes-requested`: one sub-task per BLOCKER/MAJOR: `./ag task add <ID> "Fix: …" --files … --accept …`.
