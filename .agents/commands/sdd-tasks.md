---
description: "Break a ticket's plan into small, ordered, verifiable sub-tasks"
argument-hint: "<F-012>"
tier: medium
claude_model: sonnet
---
Create the sub-tasks of ticket $ARGUMENTS from its `plan.md` and `spec.md`.

**Gate first:** `./ag gate tasks <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

Rules for each sub-task:
- small: one coherent change, ≤ ~5 files, doable in one agent session; vertical slices per user story, P1 first;
- order: Ds components → models/contracts → data → domain → ViewModel (+tests) → UI → wiring/navigation;
- tests belong to the sub-task that introduces the code (C-4), never a separate "tests" sub-task at the end;
- `--files`: exact files to create/modify (the agent's reading list later);
- `--spec`: requirement ids covered (`FR-002,US1`; another doc: `plan.md#modele-contrats`);
- `--ds`: **mandatory for any UI file**: the Ds components it will use (checked against the catalog);
- `--accept`: 1–4 verifiable criteria (behavior + "tests X pass");
- `--deps`: numbers of sub-tasks of the same ticket that must be done first; `--parallel` if independent;
- `--size S|M|L` and `--tier small|medium|large` (model needed).

Steps:
1. `./ag ticket show <ID>`: don't duplicate existing sub-tasks.
2. Create each one: `./ag task add <ID> "<imperative title>" ...` (`./ag task add --help` once if unsure).
3. `./ag ticket validate` (deps, cycles, spec anchors, Ds names).
4. Check that every FR/NFR is referenced by at least one sub-task; fix gaps.
5. Reply with `./ag ticket show <ID>` and next step `/sdd-analyze <ID>`.
