# Constitution

Non-negotiable principles. Changing this file requires an ADR and human approval.
Every plan and review must check compliance article by article (cite as `C-<n>`).

## C-1 Architecture
- Layers: `ui` (Compose screens + ViewModels) → `domain` (use cases, pure Kotlin, optional) → `data` (repositories, data sources).
  Dependencies point inward only. `domain` has no Android import.
- One feature = one module `:feature:<name>`; shared code in `:core:*`. Feature modules never depend on each other.
- Unidirectional data flow: ViewModel exposes `StateFlow<UiState>` (immutable data class), receives `onEvent(UiEvent)` or plain functions. One-shot effects via `Channel`/`SharedFlow`, never via state flags.
- Dependency injection through constructors (Hilt/Koin per project.md). No service locator calls in business code.

## C-2 UI & design system
- Screens use only `Ds*` components and `DsTheme` tokens. No `MaterialTheme`, `Color(...)`, literal `dp`/`sp` outside `:design-system`.
- A missing component is added to `:design-system` (annotated `@DsComponent`, documented, previewed), never inlined in a feature.
- Composables: stateless by default, `modifier: Modifier = Modifier` as first optional parameter, state hoisted.
- Preview for every screen state: feed each screen's states (loading, empty, error, content…) through a `PreviewParameterProvider` passed with `@PreviewParameter`, one provider per `UiState`, instead of duplicating `@Preview` functions.

## C-3 Code clarity
> Size, complexity, `!!`, `GlobalScope`, swallowed exceptions, TODO format and formatting are enforced by detekt/ktlint and `./ag check`
> (`config/detekt/detekt.yml`): not repeated here. Only what tools cannot check:
- Names say intent; no abbreviations except well-known ones (`id`, `url`, `ui`).
- Errors modeled explicitly (`Result`/sealed types) at layer boundaries.
- KDoc on every public declaration of `:core:*` and `:design-system`.
- No dead code, no commented-out code.

## C-4 Tests
- Every use case and ViewModel has unit tests (JUnit5/JUnit4 per project.md, Turbine for flows, fakes over mocks).
- A bug fix starts with a failing test reproducing the bug.
- Tests are named `given_when_then` or backtick sentences; one behavior per test.

## C-5 Dependencies & scope
- No new library, module, or pattern without an ADR (`./ag adr new "title"`). Ticket-local choices go in the "Decisions" section of its `plan.md`.
- Implement only what the spec asks. No speculative abstractions ("we might need").
- Public API changes must be listed in the plan.

## C-6 Quality gates
- `./ag check verify` green before a sub-task is `done`. detekt and lint baselines must not grow.
- Never suppress a detekt or lint finding without a one-line justification comment.
- Generated files (files from `./ag init`, `.agents/generated/*`, `config/detekt/design-system.generated.yml`) are never edited by hand.

## C-7 Cost discipline (agents)
- Follow the context budget in `AGENTS.md`. Prefer targeted queries over broad reads.
- Keep artifacts short: a spec is ≤ 2 pages, a plan ≤ 2 pages, a review lists findings, not praise.
