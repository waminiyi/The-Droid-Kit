---
description: "Write the functional spec of a ticket (what and why, no how)"
argument-hint: "<F-012 | feature description>"
tier: large
---
Write the specification for: $ARGUMENTS

**Gate first (existing ticket only):** `./ag gate specify <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

1. If the argument is an existing ticket (`./ag ticket show <ID>`), work in its folder: copy `.agents/templates/spec.md` to `spec.md` if absent (replace `<ID>` and `<titre>`), then `./ag ticket set <ID> status=spec`. Otherwise create it: `./ag ticket new feature "<short title>"`.
2. Read the Glossary of `.agents/memory/project.md`. Use its terms; add missing domain terms to it.
3. Fill `spec.md`:
   - every requirement gets a stable id (`FR-001`, `NFR-001`, `AC-1.1`); never renumber existing ids (sub-tasks reference them);
   - user stories prioritized (P1 = MVP); each acceptance criterion testable (Given/When/Then);
   - list every UI state (loading, empty, error, content…);
   - no technical choices (classes, libraries, modules): those belong to the plan;
   - mark each unknown `[NEEDS CLARIFICATION] <question>` instead of guessing (max 5, the ones that change scope or UX most).
4. ≤ 2 pages, French.
5. Reply with: ticket id, number of FR/NFR/AC, open questions, next step (`/sdd-clarify <ID>` or `/sdd-plan <ID>`).
