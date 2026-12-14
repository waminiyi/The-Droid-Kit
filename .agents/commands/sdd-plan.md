---
description: "Plan a feature and create its traceable sub-tasks"
argument-hint: "<F-012> [technical constraints]"
tier: large
---
Plan: $ARGUMENTS (first token = ticket ID, rest = constraints).

1. Run `./ag gate plan <ID>`; stop if blocked. Read the spec, constitution and
   project memory; use targeted code queries for the simplest solution.
2. For each UI need, query `ds_search`, then `ds_component` for each selected
   component. Plan missing components as separate design-system work.
3. Write the ticket's `plan.md` from `.agents/templates/plan.md`: exact files,
   contracts, decisions, test strategy, FR/NFR coverage and constitution
   compliance by article. List public API changes. Project-wide dependencies,
   modules or patterns require an ADR. Keep the plan within two pages.
4. Run `./ag ticket set <ID> status=plan` and `./ag gate tasks <ID>`. Respect
   configured human approval; if blocked, stop without bypassing the gate.
5. Inspect existing sub-tasks first; reconcile rather than duplicate them.
   Create missing tasks with `./ag task add`: exact files, requirement IDs,
   acceptance criteria, tests, DS components for UI and dependencies. Keep
   tasks small and ordered; use `./ag task add --help` for options.
6. Run `./ag ticket validate`. Check coverage, dependencies, contradictions,
   tests, scope and DS usage against spec, plan and constitution. Resolve
   fixable gaps or report blockers. Report tasks and `/sdd-implement <ID>`.
