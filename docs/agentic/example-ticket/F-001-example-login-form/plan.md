---
status: approved
---
# F-001 — Plan: Email login form

## Approach
A `LoginViewModel` exposes a `StateFlow<LoginUiState>` and receives `LoginEvent`s. Validation is a pure function tested without
Android. The `LoginScreen` is stateless and uses only `Ds*` components (`DsTextField`, `DsButton`, `DsText`).
Authentication goes through an injected `AuthRepository`, replaced by a fake in tests.

## Constitution compliance
| Article | OK / deviation | Note |
|---|---|---|
| C-1 Architecture | OK | UI -> ViewModel -> repository, unidirectional data flow |
| C-2 UI & DS | OK | only `Ds*` and `DsTheme` |
| C-3 Clarity | OK | validation isolated in `LoginValidator` |
| C-4 Tests | OK | ViewModel and validator tested with Turbine |
| C-5 Dependencies | OK | no new dependency |

## Module impact & files
| Module | File (new/modified) | Role |
|---|---|---|
| :feature:login | `LoginValidator.kt` (new) | pure validation rules |
| :feature:login | `LoginViewModel.kt` (new) | state, events, repository call |
| :feature:login | `ui/LoginScreen.kt` (new) | Compose screen |

## Design system
- Components used (checked via `ds_search` / `ds_component`): DsTextField, DsButton
- Missing components to create in `:design-system`: none

## Test strategy
- Unit: `LoginValidator` (valid and invalid cases), `LoginViewModel` (loading, network error, refused credentials)

## Decisions
- Format validation happens on the client only; the server stays the source of truth for credentials.

## Risks
- Error messages need translating if the app becomes multilingual.

## Traceability
| Requirement | Covered by |
|---|---|
| FR-001 | F-001.1 |
| FR-002 | F-001.2 |
| FR-003 | F-001.2 |
