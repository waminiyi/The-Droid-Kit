# ADR-0002: Add :detekt-rules module to enforce the design system

- Status: accepted   <!-- proposed | accepted | superseded by ADR-XXXX -->
- Date: 2026-12-08
- Related: agentic setup step 6

## Context
Constitution C-2 requires Ds* components only; prompts alone do not stop agents from using Material, raw colors or dp/sp literals.

## Decision
Add `:detekt-rules` (custom detekt rules DsForbiddenComposable, DsNoRawColor, DsNoHardcodedDimension), loaded as a detekt plugin by the convention plugin.
The existing `:app` template code is baselined (`app/detekt-baseline.xml`) and migrated screen by screen.

## Alternatives considered
- Prompt rules only — rejected: not enforceable, drift over time.

## Consequences
- Violations fail `./ag check`; new code cannot bypass the design system.
- The `:app` baseline must only shrink as the template theme/screens move to `:design-system`.
