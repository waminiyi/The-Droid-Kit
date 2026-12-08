# AGENTS.md

Android app, Kotlin + Jetpack Compose, Gradle multi-module.
This file is the entry point for every coding agent. Keep it short: details live in the files it links to and are loaded **only when needed**.

## Always-on rules

- Obey `.agents/memory/constitution.md` (non-negotiable). Read it once per session.
- Project facts, glossary and known pitfalls: `.agents/memory/project.md`.
- Write code, identifiers, KDoc and commit messages in English. Write specs, plans and reviews in French.
- Never add a dependency, module or architectural pattern without an ADR (`./ag adr new "title"`).
- Done = `./ag check verify` is green and the requested behavior is verified.


## Context budget (cost control)

Read the least possible, in this order:

1. **Code navigation**: `rg -n` with a precise pattern, then read files by line range. Never list or read whole directories "to get a feel".
1. **Builds**: always `./ag check <profile>`. Never run raw `./gradlew` (logs are huge; the harness prints one line per finding).
1. Do not re-read a file you just edited. Do not paste big outputs back into the conversation.

## Commands

- Checks: `./ag check fast` (detekt + lint) · `./ag check verify` (+ unit tests, before "done") · `./ag check full` (CI)
## Stop and ask the human when

- a requirement is ambiguous and the answer changes the design,
- a constitution rule would have to be broken,
- a change touches > 10 files or a public API not listed in the plan,
- `./ag check` fails 3 times on the same issue.
