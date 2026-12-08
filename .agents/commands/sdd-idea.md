---
description: "Assess an idea (value, cost, risk) before writing a spec"
argument-hint: "<idea in a few sentences>"
tier: large
---
Assess this idea: $ARGUMENTS

Goal: a GO / NO-GO decision in one page, cheaply. Do NOT design the solution.

1. Read `.agents/memory/project.md` (Identity, Module map, Glossary only).
2. Check for overlap: `./ag ticket list --all | rg -i "<keyword>"`. If an existing ticket covers it, say so and stop.
3. If the design system is set up, estimate its impact with MCP `ds_search`: which components fit, which are missing.
4. Probe technical risk with at most 3 targeted code queries (code graph or `rg`). No broad reading.
5. Create the ticket: `./ag ticket new feature "<short title>" --doc idea`, then fill its `idea.md` and set `verdict` in its front matter to `go`, `go-with-conditions` or `no-go`. ≤ 1 page.
6. If NO-GO and the human agrees: `./ag ticket reject <ID> "<reason>"`.
7. Reply with: ticket id, verdict, the 2 biggest risks, the MVP in one sentence, next step (`/sdd-specify <ID>`).
