---
status: draft   # draft | approved  (a human sets approved when tickets.require_plan_approval is on)
---
# <ID> — Plan: <title>

## Approach
<5–10 lines: how the spec is met, keeping it simple>

## Constitution compliance
| Article | OK / deviation | Note |
|---|---|---|
| C-1 Architecture | | |
| C-2 UI & DS | | |
| C-3 Clarity | | |
| C-4 Tests | | |
| C-5 Dependencies | | ADR required? |

## Module impact & files
| Module | File (new/modified) | Role |
|---|---|---|

## Models & contracts
<data classes, repository interfaces, UiState/Event — signatures only>

## Design system
- Components used (checked via `ds_search` / `ds_component`):
- Missing components to create in `:design-system`:

## Test strategy
- Unit: <use cases, ViewModel: nominal cases + errors>
- UI / screenshot: <if relevant>

## Decisions
<choices local to this ticket: option kept, alternatives rejected, reason. A decision that binds the whole project (new library, module or pattern) → `./ag adr new "title"`>
- 

## Risks
- 

## Traceability
| Requirement | Covered by |
|---|---|
| FR-001 | <component / sub-task> |
