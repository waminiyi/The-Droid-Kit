---
status: approved
---
# F-001 — Plan: Simplify the agentic feature workflow

## Approach
Update command sources, ticket diagnostics, harness configuration, tests and
documentation together so no intermediate state exposes broken commands.
The user approved changes across more than ten files. Keep the bug workflow,
existing feature tickets and underlying gates compatible.

## Constitution compliance
| Article | Result | Note |
|---|---|---|
| C-1 | OK | No Android architecture change. |
| C-2 | OK | Retain design-system discovery, traceability and review. |
| C-3 | OK | Keep errors explicit and remove obsolete code. |
| C-4 | OK | Preserve bug test-first and add tooling regression tests. |
| C-5 | OK | No new dependencies, modules or architectural patterns. |
| C-6 | OK | Retain verify, guard and generated-file protections. |
| C-7 | OK | Retain concise artifacts and targeted navigation. |

## Files and contracts
- `.agents/commands/`, `tools/tickets/`, `tools/harness/`, `tools/agentic/`,
  `ag` and `.agents/config.yml`: workflow and harness.
- `tools/tests/`, `cli/src/droidkit/cli.py`, `AGENTS.md`, `README.md`,
  `.agents/memory/project.md`, `tickets/README.md` and `docs/agentic/`:
  coverage, onboarding and documentation.
- Public CLI change: remove `./ag budget`; remove standalone feature commands
  `/sdd-idea`, `/sdd-clarify`, `/sdd-tasks`, `/sdd-analyze`.

## Design system
No UI changes. Keep existing DS lookup and traceability requirements.

## Test strategy
Run tooling self-tests, documentation and generation checks, guard and
`./ag check verify`; exercise compatibility and bug gates in test fixtures.

## Decisions and risks
Use one coordinated sub-task because command sources, gates, docs and tests
must remain mutually consistent at validation and commit time. Do not include
the pre-existing `.gitignore` modification. Preserve existing ticket history,
ID allocation, bug gates and all harness checks except budget.

## Traceability
| Requirement | Covered by |
|---|---|
| FR-001–FR-008, NFR-001–NFR-002 | Coordinated workflow and tooling update. |
