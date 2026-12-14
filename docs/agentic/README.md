# Agentic setup: Android / Compose

A spec-driven kit inspired by spec-kit, for an Android Jetpack Compose project, designed to **limit tokens**: every tool hands the agent the minimum it needs.
Everything in this repository is written in English.

This document explains the *why* and the moving parts. It does not repeat the command reference: **`AGENTS.md` owns the day-to-day commands**, `./ag help` lists every command, and `./ag docs --check` fails when a document quotes a command, profile, path or threshold that no longer exists.

## Overview

```
AGENTS.md                     single entry point of every agent (short, links to the rest)
CLAUDE.md                     @AGENTS.md + Claude Code specifics
ag                            the one CLI: ticket, task, check, ds, find, init, guard, doctor, docs...
.agents/
  config.yml                  configuration of all the tooling
  approvals.yml               human-only exceptions to the guard
  memory/                     constitution.md, project.md (facts, glossary, pitfalls), decisions/ (ADRs)
  commands/                   source of the /sdd-* commands (neutral format)
  templates/                  spec, plan, bug, review, adr (plus legacy idea)
  generated/                  design-system.json (./ag ds, served by the MCP server)
tickets/F-012-slug/           ticket.yml (ticket + sub-tasks), spec, plan, review
tickets/B-007-slug/           ticket.yml, bug.md
tools/
  tickets/                    store, ids (collision-free numbers), CLI, web board
  harness/                    check.py (Gradle on changed modules), scope.py, guard.py
  design_system/              Compose extractor: JSON catalog + detekt config
  mcp/design_system_mcp.py    MCP server: ds_search, ds_component, ds_tokens (also usable as ./ag ds search...)
  agentic/                    init_tools.py, doctor.py, doccheck.py, find.py, adr.py, common.py
  hooks/pre-commit            runs the guard before each commit
  tests/                      tests of the tooling itself (./ag selftest), fixtures, golden files
design-system/                annotated Compose module (example: a few components + tokens)
detekt-rules/                 custom detekt rules enforcing the design system (with tests)
build-logic/                  convention plugin `agentic.quality` (detekt, ktlint, Compose rules, lint)
config/detekt/                detekt.yml + design-system.generated.yml (generated)
scripts/bootstrap.sh          one-shot setup of a fresh clone
cli/                          droidkit: creates a new project from this template (not copied into it)
```

Committed: everything above, including `.agents/generated/` and `config/detekt/design-system.generated.yml` (CI checks they are current).
Local, git-ignored: the files `./ag init` writes for your tool (`.claude/commands/`, `.mcp.json`, `.cursor/`, `.github/prompts/`, `.vscode/mcp.json`, `.gemini/`), `build/agentic/` and `.codegraph/`.

## One fact, one owner

Duplicated rules drift. Each fact has one home, and the other documents link to it.

| Fact | Owner | Checked by |
|---|---|---|
| Rules that bind every change | `.agents/memory/constitution.md` | reviews cite it by article |
| Code-size, complexity, formatting thresholds | `config/detekt/detekt.yml` (the constitution does not restate them) | `./ag docs --check` |
| Commands an agent runs | `AGENTS.md` (table), `ag` (the real list) | `./ag docs --check` |
| Quality profiles | `.agents/config.yml` | `./ag docs --check` |
| Design system API | the Kotlin code of `:design-system` | `./ag ds --check` |
| Project facts, glossary, pitfalls | `.agents/memory/project.md` | human review |
| Slash commands | `.agents/commands/` (generated per tool) | `./ag init --check` |
| Ticket state | `tickets/*/ticket.yml`, edited through the CLI | `./ag guard`, `./ag ticket validate` |

## Tickets, sub-tasks, gates

| | Ticket | Sub-task |
|---|---|---|
| What it is | what we deliver: a feature or a bug | how we implement it, derived from the plan |
| Identifier | `F-012` (feature), `B-007` (bug) | `F-012.3` |
| Holds | spec (or bug.md), plan, review | files, covered requirements, Ds components, acceptance criteria |
| Statuses | `idea`, `spec`, `plan`, `dev`, `review`, `done`, `rejected` | `todo`, `in_progress`, `blocked`, `review`, `done` |

`dev` and `review` are computed: the ticket moves to `dev` when a sub-task starts and to `review` when all are done. The `ticket.yml` schema is in `tickets/README.md`. A complete worked example, from spec to done, is in `docs/agentic/example-ticket/`.

Existing-ticket steps check `./ag gate <step> <ID>`; the CLI enforces critical checks too. A new specification is analyzed and clarified before its ticket exists. A `--force` bypass is logged and requires human authorization.

| Step | Prerequisite | Enforced by |
|---|---|---|
| specify | for an existing ticket, if `idea.md` exists: front matter `verdict: go` (or `go-with-conditions`) | `/sdd-specify` |
| plan | `spec.md` with requirement lines (`FR-001 …`) and no `[NEEDS CLARIFICATION]` marker left | `/sdd-plan` |
| sub-tasks | `plan.md` no longer the untouched template (`status: approved` if `tickets.require_plan_approval: true`) | `task add`, `ticket set status=plan` |
| implement | plan and sub-tasks (bug: assessment confirmed), dependencies done | `task start` |
| bug-fix | `bug.md` front matter: `verdict: confirmed` and a non-empty `fix_scope` | `task add` (files limited to the scope) |
| bug-test | fix sub-tasks done | `/sdd-bug-test` |
| done | sub-tasks done, plus review `verdict: approve` (feature) or bug `resolution: resolved` | `ticket done` |

### What the gates read: front matter, not prose

Ticket documents are Markdown for people and a few YAML front matter keys for machines:

```markdown
---
verdict: approve
---
# F-012 — Review: …
```

The gates read **only** those keys (`status` in spec and plan, `verdict` in idea/review/bug, `fix_scope` and `resolution` in bug), plus two cheap content checks: the spec has requirement lines starting with `FR` and no `[NEEDS CLARIFICATION]`, and the plan is not the untouched template. Everything else is yours: rename, reorder or delete sections, add your own, write in any language. The kit ships English templates only and no translations. If your team writes the key values in another language, set them under `gates.values` in `.agents/config.yml`. A malformed front matter block is reported with the file and the YAML error.

### Ticket numbers without collisions

The next number used to be "highest folder in this working tree, plus one", so two branches or two people both created `F-005`. Now (`tools/tickets/ids.py`):

1. the number is the highest seen in this working tree, in every other worktree (uncommitted tickets included), in `tickets/` of every local and remote branch, and in the remote's claims;
2. the id is then **claimed on the remote**: `git push --force-with-lease=refs/ag/ids/F-005:`, which git executes atomically on the server. The loser of a race gets a rejection and takes the next number. Everyone else sees the claim on their next creation, before any ticket file is pushed;
3. one lock, stored in git's common directory, serializes all writers of the clone, whatever worktree they run in; it records its owner's pid and is stolen only from a dead process.

The claim is a tiny parentless commit on the empty tree with a random nonce: it never publishes local work, and two claimants never push the same object. `tickets.claim_remote` is `off`, `best-effort` (default: warn in the ticket log and continue locally when the remote is unreachable) or `required`. `./ag ticket claims` lists claims (including tickets nobody has pushed yet). CI still fails on a duplicate id, as the safety net.

`./ag ticket serve` is a local web board (localhost only) where tickets can also be created with a form; it calls the same creation code as `./ag ticket new`, claim included.

`./ag ticket export` prints every ticket as JSON or markdown for an issue-tracker importer. It is one-way on purpose: the kit does not post to external services. `./ag ticket audit` lists every `--force` ever used and whether a human approved it. Merge conflicts in a `ticket.yml` log are resolved by hand, then `./ag ticket validate`.

## Workflow and commands

| Command | Produces | Suggested model |
|---|---|---|
| `/sdd-specify` | analyze existing behavior, clarify questions, then create ticket and `spec.md` | strong |
| `/sdd-plan` | `plan.md` and traceable sub-tasks, with consistency and coverage checks | strong |
| `/sdd-implement` | ready sub-tasks in order, each verified and committed separately | medium (`sonnet`) |
| `/sdd-review` | `review.md`, fix sub-tasks | strong |
| `/sdd-bug-assess` | read-only: `bug.md` (report, reproduction, cause, fix scope, verdict) | strong |
| `/sdd-bug-fix` | sub-tasks limited to the assessed scope, test first | medium (`sonnet`) |
| `/sdd-bug-test` | read-only: replays the original reproduction, verdict resolved / not resolved | medium (`sonnet`) |
| `/sdd-remember` | compact update of `project.md` (reviewed by you) | small (`haiku`) |

Commands are written once in `.agents/commands/`; each developer generates the ones for their tool with `./ag init <tool>` and re-runs it after editing a command. `./ag init --check` (also part of `./ag doctor`) reports generated files that are missing, stale or left over. A tool without slash commands reads `.agents/commands/<cmd>.md` directly (instruction in `AGENTS.md`).

Implementation stops on pre-staged changes or pre-existing changes in a required file, failed checks or commits, and unresolved blockers. New, uncommitted ticket artifacts also require a human decision before inclusion. It stages only the current sub-task and relevant ticket artifacts, does not bypass hooks, and adds no co-author trailer. Legacy feature tickets, including their `idea.md` decisions, remain valid. The bug workflow remains separate.

### Supported tools

All four tools are generated from the same sources. What is *tested* is the structure of each output (`tools/tests/test_init_tools.py`); only Claude Code is exercised in the real tool by the maintainers. Treat the others as best-effort and report format changes.

| Tool | Commands | MCP config | Argument placeholder |
|---|---|---|---|
| Claude Code | `.claude/commands/*.md` | `.mcp.json` | `$ARGUMENTS` |
| Cursor | `.cursor/commands/*.md` | `.cursor/mcp.json` | plain-text instruction |
| GitHub Copilot (VS Code) | `.github/prompts/*.prompt.md` | `.vscode/mcp.json` | `${input:args}` |
| Gemini CLI | `.gemini/commands/*.toml` | `.gemini/settings.json` | `{{args}}` |

## Design system: mandatory, through MCP

The Compose code of `:design-system` is the only source of truth. Annotations and KDoc carry what an agent needs to know (`@DsComponent(category, replaces)`, `@DsTokens`, `@DsTokenValues`, `@param`, `@usage`, `@avoid`, `@sample`).

`./ag ds` generates `.agents/generated/design-system.json` (served by the `design-system` MCP server and by `./ag ds search|component|tokens` when MCP is not loaded) and `config/detekt/design-system.generated.yml` (every `replaces` becomes a forbidden import outside the module). `./ag ds --check` fails on a stale catalog or an undocumented public composable. The scanner is covered by a golden test over tricky Kotlin (generic functions, lambda defaults, strings with brackets).

Three locks make the agent go through the design system:

| Lock | What it guarantees | Where |
|---|---|---|
| Instructions | query before writing UI, never guess a parameter | `AGENTS.md`, `/sdd-plan`, `/sdd-implement` |
| Traceability | a sub-task touching a UI file declares its components (`ds:`); they must exist in the catalog **and** appear in the code | `./ag task done`, `./ag check verify` (`ds-trace`); UI files are defined by `ui_files` in `config.yml` |
| detekt | no replaced Material component, no `Color(...)`, no `16.dp` / `14.sp` outside the design system | `./ag check`, CI |

Known limit: traceability proves a component is used, not that it is used well. That is the role of `/sdd-review`.

## Quality harness

| Profile | What | Scope |
|---|---|---|
| `fast` | detekt (+ ktlint, Compose rules, DS rules) + Android Lint | changed modules and their dependents |
| `verify` | `fast` + unit tests + current DS catalog + DS traceability + docs check | changed modules: **required before `task done`** |
| `full` | `verify` + assemble + ticket validation | all modules (CI) |

Output is one line per finding (`file:line [rule] message`); the full log is in `build/agentic/last-run.log`. Lint runs per module (`checkDependencies = false`), legacy findings are frozen in `lint-baseline.xml`, and pure Kotlin modules are skipped.

**Scope of "changed".** The base to compare with is, in order: `AG_BASE`; the merge-base with `origin/main` (or `main`) when the branch has diverged; the last green commit (`build/agentic/last-green`, written by a passing `verify` or `full`) when you are already on the base branch; otherwise unknown, and every module is checked. A commit that is already made is therefore never mistaken for "no change". The checked modules are the changed ones plus every module that depends on them (the graph is read from `project(":x")` and `projects.x` in the build files). `harness.global_modules` (`:detekt-rules`) forces a full check.

## Guard: closing the bypasses

The gates guide the agent but do not stop it from editing `ticket.yml` by hand or running `git commit --no-verify`. Three layers close that:

| Layer | Where | Catches |
|---|---|---|
| `pre-commit` hook | `tools/hooks/pre-commit` runs `./ag guard --staged` (enabled by `./ag hooks install`) | baseline growth, hand-edited status, unapproved `--force` |
| CI | `.github/workflows/agentic-quality.yml` runs `./ag guard --ci`, `./ag selftest`, `./ag check full` | all of the above, including `--no-verify` (CI compares with the PR base) |
| `CODEOWNERS` | `.github/CODEOWNERS` (to fill in) | a PR that rewrites the rules cannot merge without a human |

What `./ag guard` checks: **baselines** (`detekt-baseline.xml` and `lint-baseline.xml` never gain an entry, C-6), **forced** (no new `FORCED` log line without approval), **tickets** (every status change carries the `status=...` log line only the CLI writes, a new ticket carries `created`, a `done` ticket passes its `done` gate, `ticket validate` is clean).

Exceptions live only in `.agents/approvals.yml` (`baseline_growth`, `forced`), edited **by a human**; an agent never touches it. Accepted limit: a determined agent can rewrite the guard itself, and only mandatory review (CODEOWNERS plus branch protection) covers that.

## Cost reduction

| Source of waste | Remedy |
|---|---|
| Instructions loaded every session | short `AGENTS.md`; tool-checked rules are not repeated in the constitution |
| Exploring code in a loop | CodeGraph (MCP) first, then `./ag find <Name>` (declaration + file:line, no code graph needed), then line-range reads |
| Re-reading the whole spec | `./ag task show F-012.3 --context` extracts only the cited requirements |
| Gradle logs | `./ag check`: one line per finding |
| Reading the design-system module | MCP `ds_search` / `ds_component`, or `./ag ds search|component` without MCP |
| Useless MCP tool definitions | MCP is limited to the design system; tickets and harness go through the terminal |
| Big model for mechanical work | `tier` per sub-task, `model:` per command |
| Rediscovering the project | `project.md` stays under its line cap (facts, glossary, pitfalls) |

The cheap path degrades gracefully: without CodeGraph or MCP the same questions are answered from the terminal, and `./ag doctor` says which tool is missing.

CodeGraph (tree-sitter + local SQLite, Kotlin supported):
```bash
npm i -g @colbymchenry/codegraph && codegraph install && codegraph init -i
```

## Setup and diagnostics

```bash
./scripts/bootstrap.sh [claude|cursor|copilot|gemini]   # fresh clone: hooks, ./ag init, catalog, CodeGraph, report
./ag doctor                                              # ok / WARN / FAIL per check
./ag selftest                                            # tests of the tooling (unittest, no extra dependency)
```

`./ag selftest` covers base resolution, the module graph, ticket gates and ids (worktrees, branches, a real bare remote), the guard (including the real hook), per-tool init output, the docs check and a golden test of the extractor (`tools/tests/golden/`, refresh with `UPDATE_GOLDEN=1 ./ag selftest` after an intended change).

## Versions

detekt 1.23.8 (latest stable) + compose-rules 0.4.x. detekt 2.0 is in alpha; the move will go through the `dev.detekt:*` coordinates and compose-rules 0.5.x. The kit's rules only use the PSI, so the migration is mechanical.
