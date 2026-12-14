---
description: "Implement and commit each ready sub-task of a feature"
argument-hint: "[F-012.3 | F-012]"
tier: medium
claude_model: sonnet
---
Implement: $ARGUMENTS. An explicit sub-task selects its feature ticket. For an
empty argument, inspect open feature tickets using `./ag ticket list --type
feature` and `./ag ticket show <ID>` before choosing the next ready ticket.

Before selecting or starting any task, inspect `./ag ticket show <ID>` for
`in_progress` tasks. If any exist, stop and ask the human how to recover them;
do not assume ownership or start another task, even if it is ready or explicitly
requested. For an empty argument, perform this check across all open feature
tickets before using `./ag task next`. Preserve unrelated changes and do not
reassign, reset or stage interrupted work without authorization.

Once clear, process the selected ticket's ready sub-tasks in dependency order
until all are done or blocked. Repeat the check before selecting the next task.

For each sub-task:
1. Read `./ag task show <ID> --context` and check `./ag gate implement <ID>`.
   Before editing or staging, inspect the index and worktree: if anything is
   pre-staged, or a required file (including ticket metadata) has pre-existing
   changes, stop and ask. New uncommitted spec/plan/ticket files also require
   an explicit decision before inclusion. Never include unrelated work. If a
   previous run marked a task done but its changes were not committed, stop
   and ask rather than repeat or skip it.
2. `./ag task start <ID>`. Read only the listed files and direct dependencies.
   For UI, call `ds_component` for each declared component and `ds_search` for
   new needs; update the task's `ds` list. Never inline a missing component.
3. Add behavior tests first when appropriate and implement the acceptance
   criteria. If the required scope changes, stop and ask when required by
   `AGENTS.md`; otherwise log extra files and verify they have no pre-existing
   changes before touching them.
4. Run `./ag check verify`. Fix findings; after three failures on the same
   issue, block the task and stop. Mark it done only when all criteria and
   checks pass: `./ag task done <ID>`.
5. Stage only this task's implementation, tests and relevant ticket metadata;
   inspect the staged diff and commit once with subject `<sub-task ID>: <summary>`
   (for example `F-001.2: Fix recovery`), without a `Co-authored-by` trailer
   or bypassing hooks. If staging or commit fails, stop and report. Never
   include changes belonging to another task or user.
6. Select the next ready sub-task of the same ticket. If none are ready but
   some remain, report the blocker; otherwise report `/sdd-review <ticket>`.
