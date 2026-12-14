---
verdict: changes-requested
---
# F-001 — Review: Simplify the agentic feature workflow

Scope: `5ce91b4^..5ce91b4`, sub-task F-001.1.

## Findings
| # | Severity | File:line | Finding | Rule | Proposed fix |
|---|---|---|---|---|---|
| 1 | MAJOR | `.agents/commands/sdd-implement.md:7-19` | An interrupted task is left `in_progress`, but `next_task` only returns `todo` tasks (`tools/tickets/store.py:433-439`). The command does not check or resume an in-progress task, so a restart can skip it in favor of another ready task or stop without a recovery path. | FR-004, FR-005 | Define safe resume and ownership checks before selecting another task; cover interruption and unrelated dirty changes in regression tests. |
| 2 | MAJOR | `.agents/commands/sdd-plan.md:12-18` | When plan approval is required, the command writes a draft, hits the approval gate and stops. A later invocation is instructed to write the plan from the draft template again before checking approval, with no resume rule to preserve the human-approved plan. This can reset approval or overwrite a reviewed plan. | FR-003, FR-007 | Resume existing approved plans without rewriting them; require renewed approval for substantive changes and test the full approval/resume sequence. |
| 3 | MAJOR | `.agents/commands/sdd-review.md:6-10` | Review is told to include committed task changes, but a ticket argument supplies no range and neither implementation nor ticket metadata records a base or commit association. Commits are not required to identify their task: `5ce91b4` itself does not. On a shared branch or after merging to main, the reviewer cannot reliably infer the ticket-only changes from the instructions and can miss or include unrelated work. | FR-006 | Record or deterministically derive each task's commits and review scope; fail explicitly if the scope is ambiguous. Test multiple task commits and unrelated commits. |

The new command tests check prompt substrings (`tools/tests/test_init_tools.py:132-142`), not these workflow transitions. Include behavioral regression coverage in the corrective tasks where executable behavior is introduced; prompt checks alone cannot prove agent compliance.

## Requirements coverage
| Requirement | Implemented | Tested |
|---|---|---|
| FR-001, FR-002 | Commands integrate specification and clarification. | Prompt/generation checks; no end-to-end agent execution. |
| FR-003, FR-007 | Planning and legacy gates exist; approval resumption is incomplete. | Gate tests, not the command's approval/resume sequence. |
| FR-004, FR-005 | Per-task implementation and commit instructions exist; interrupted-task recovery is incomplete. | Prompt substring checks, not interrupted execution. |
| FR-006 | Review instructions exist; ticket-specific committed scope is ambiguous. | No multi-commit scope test. |
| FR-008, NFR-001, NFR-002 | Budget removed; other configured checks and generation retained. | Harness, gate, generation and documentation tests. |

## Constitution
| Article | Assessment |
|---|---|
| C-1 | No Android architecture changes. |
| C-2 | DS discovery, traceability and review instructions retained. |
| C-3 | No additional clarity issue identified beyond the findings. |
| C-4 | Bug test-first instructions retained; workflow regression gaps noted above. |
| C-5 | No new dependency, module or architectural pattern. |
| C-6 | Verify, guard and generated-file protections retained. |
| C-7 | No additional cost-discipline issue identified. |

## Harness
`./ag check verify`: passed pre-checks; no changed Gradle module, so Gradle tasks were not run. `./ag selftest`: 177 tests passed.
