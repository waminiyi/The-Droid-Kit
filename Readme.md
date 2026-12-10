# The Droid Kit

A starter kit for running coding agents (Claude Code, Cursor, Copilot, Gemini…) on an **Android Jetpack Compose** app. The aim is clean code that follows best practices and the design system, while keeping token use low.

Inspired by spec-kit: every feature or bug goes through **spec → plan → sub-tasks → implementation → review**, and each one is tracked as a local ticket.

## What's inside

- **Short, stable memory**: `AGENTS.md` is the single entry point for every agent. Alongside it, a constitution holds the non-negotiable rules and `project.md` holds the project facts, glossary and pitfalls.
- **Jira-style tickets, kept locally**: a ticket is a feature (`F-012`) or a bug (`B-007`), with a unique slug (`login-crash`), and owns its spec, plan and review. Its sub-tasks are numbered `F-012.3`. You can follow them in the terminal (`./ag board`) or on a web board (`./ag ticket serve`).
- **Spec-driven commands**: `/sdd-idea`, `specify`, `clarify`, `plan`, `tasks`, `analyze`, `implement`, `review` and `remember` for features; `/sdd-bug-assess`, `bug-fix` and `bug-test` for bugs. They are written once, then generated for each tool with `./ag init <tool>`.
- **Gated steps**: an agent can't skip a step. `./ag gate <step> <ID>` checks the prerequisites, and the CLI itself refuses to add, start or close work when a previous step is missing.
- **Compact quality harness**: `./ag check fast|verify|full` runs detekt, ktlint, Compose rules, Android Lint and unit tests on the modules that changed. It prints one line per finding instead of the Gradle logs.
- **Mandatory design system**: the annotated Compose code is the source of truth. An MCP server exposes it to agents (`ds_search`, `ds_component`, `ds_tokens`). Custom detekt rules, plus a per-sub-task record of which design-system components it uses, enforce it.
- **Token-efficient code navigation**: CodeGraph over MCP, instead of grep loops.

## Quick look

```bash
./ag ticket new feature "Email login"   # → F-001, folder tickets/F-001-email-login/
./ag gate plan F-001                    # are the prerequisites of the plan step met?
./ag task next --context                # compact brief for the next sub-task
./ag check verify                       # required before ./ag task done
./ag ds                                 # regenerate the design-system catalog
./ag init claude                        # generate /sdd-* commands and MCP config for your tool
```

## Requirements

Java 17, Python 3.10+ with PyYAML (or `uv`), and an Android Compose project that uses a Gradle version catalog.

## Create a project

`droidkit` (in `cli/`) creates a new app from this template: every module (`:app`, `:design-system`, `:detekt-rules`, `build-logic`) and the agentic tooling, renamed to your package, then runs `scripts/bootstrap.sh` and `./ag check full`.

```bash
uv tool install "git+https://github.com/waminiyi/The-Droid-Kit#subdirectory=cli"
droidkit new MyApp --name "My App" --package com.acme.myapp   # missing values are asked
```

Options: `--tool claude|cursor|copilot|gemini` (repeatable), `--template <git url or folder>`, `--ref <branch>`, `--no-bootstrap`, `--no-check`, `--yes`.
New projects only: the target folder must be missing or empty. Adding the kit to an existing project is not automated.
