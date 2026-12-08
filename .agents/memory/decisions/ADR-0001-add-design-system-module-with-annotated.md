# ADR-0001: Add :design-system module with annotated Compose catalog and MCP server

- Status: accepted   <!-- proposed | accepted | superseded by ADR-XXXX -->
- Date: 2026-12-08
- Related: agentic setup step 5

## Context
Agents need a single source of truth for UI so features stay on the design system and cost few tokens.
The Compose code, annotated, can generate a catalog that agents query instead of reading sources.

## Decision
Add the `:design-system` module (tokens, `DsTheme`, `Ds*` components annotated `@DsComponent`/`@DsTokens`).
`./ag ds` generates `.agents/generated/design-system.json`, exposed to agents by an MCP server (`ds_search`, `ds_component`, `ds_tokens`).

## Alternatives considered
- Free-form docs of the design system — rejected: drift from the code, no automatic check.

## Consequences
- `./ag check verify` fails on a stale catalog: run `./ag ds` after changing the module.
- Feature modules must depend on `:design-system`; enforcement rules come with step 6.
