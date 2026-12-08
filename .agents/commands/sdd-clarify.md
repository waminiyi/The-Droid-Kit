---
description: "Resolve the ambiguities of a ticket's spec with the human, one question at a time"
argument-hint: "<F-012>"
tier: large
---
Clarify the spec of ticket $ARGUMENTS (`tickets/<ID>-*/spec.md`).

**Gate first:** `./ag gate clarify <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

1. Read the spec. Collect every `[NEEDS CLARIFICATION]` plus ambiguities you detect in: scope, data rules, error handling, offline, permissions, accessibility, analytics, edge cases (empty lists, long text, rotation, process death).
2. Rank by impact on design and tests. Keep at most 5.
3. Ask them **one at a time**, each with 2–4 concrete options, your recommendation first. Wait for the answer.
4. After each answer, update the spec immediately: replace the marker, add/adjust FR/AC (new ids at the end, never renumber), and append to `## Clarifications`: `- Q: … → R: … (YYYY-MM-DD)`.
5. Set `status: clarified` in the spec front matter. Reply with the changed requirement ids and next step `/sdd-plan <ID>`.
