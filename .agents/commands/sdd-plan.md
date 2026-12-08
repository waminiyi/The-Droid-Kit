---
description: "Write the technical plan of a ticket, checked against the constitution"
argument-hint: "<F-012> [technical constraints]"
tier: large
---
Plan ticket $ARGUMENTS (first token = ticket id, rest = constraints).

**Gate first:** `./ag gate plan <ID>`. If BLOCKED, stop: report what is missing and the command that produces it. Never work around a gate.

1. Read: the ticket's `spec.md`, `.agents/memory/constitution.md`, `.agents/memory/project.md`. Nothing else yet.
2. Explore only what the plan needs (code graph → `rg` → line-range reads):
   - the closest existing feature, to copy its structure;
   - the repositories/models to reuse;
   - if the design system is set up: MCP `ds_search` for every UI element of the spec, `ds_component` for the chosen components.
3. Write `plan.md` in the ticket folder from `.agents/templates/plan.md`:
   - the simplest design that satisfies every FR/NFR; no speculative abstraction (C-5);
   - exact files to create/modify; contracts as signatures only;
   - constitution table filled honestly; ticket-local choices in `## Décisions`; a project-wide decision (new lib/module/pattern) needs `./ag adr new "title"`;
   - Design system: components used, and missing components listed as separate `:design-system` work;
   - traceability table: every FR/NFR mapped.
4. ≤ 2 pages. French prose, English identifiers. Then `./ag ticket set <ID> status=plan` (refused while the plan is empty).
5. Reply with: summary (5 lines max), deviations/ADRs, next step `/sdd-tasks <ID>`.
