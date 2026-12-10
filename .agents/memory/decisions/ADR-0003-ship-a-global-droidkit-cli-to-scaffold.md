# ADR-0003: Ship a global droidkit CLI to scaffold new projects

- Status: proposed   <!-- proposed | accepted | superseded by ADR-XXXX -->
- Date: 2026-12-10
- Related: kit tooling (no ticket)

## Context
Starting an app from the kit means copying the repository by hand, renaming the `com.sotopatrick.thedroidkit` package (sources, Gradle, detekt service file, generated catalog), the `TheDroidKit` theme names, `rootProject.name`, `app_name` and `project.md`, then running `scripts/bootstrap.sh`. It is slow and easy to get half right.
The tool must run before any project exists, so it cannot live behind `./ag`, which runs inside a clone.

## Decision
Add `cli/`, an installable Python package (stdlib only) exposing `droidkit new <dir>`: it copies the template's tracked files into an empty folder, renames the project identity, runs `git init`, `scripts/bootstrap.sh` and `./ag check full`.
Installed with `uv tool install "git+https://github.com/waminiyi/The-Droid-Kit#subdirectory=cli"`. New projects only: adopting the kit into an existing project is out of scope.

## Alternatives considered
- `./ag new` run from a clone — rejected: needs a clone of the kit first; the user asked for a globally installed command.
- A GitHub template repository plus manual renaming — rejected: leaves the renaming, the error-prone part, to people.

## Consequences
- One more package to keep working: its tests run in `./ag selftest` (`tools/tests/test_droidkit_cli.py`).
- Renaming relies on the kit's identifiers (`com.sotopatrick.thedroidkit`, `TheDroidKit`); renaming the kit itself means updating `cli/src/droidkit/scaffold.py`.
- `cli/` and the kit's ADRs are not copied into generated projects: a new project starts with no ADR.
