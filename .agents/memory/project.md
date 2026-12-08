# Project memory

Living facts about this repository. Keep ≤ 150 lines: replace outdated lines, don't append history.
Updated by `/sdd-remember` (human-reviewed).

## Identity
- App: <name> — <one-line purpose>
- Package root: `com.example.app`
- Min/target SDK: <24>/<35> · Kotlin <2.x> · AGP <x> · Gradle <x>

## Stack
- UI: Jetpack Compose + `:design-system` (Material 3 hidden behind Ds components)
- DI: <Hilt | Koin> · Navigation: <Navigation Compose type-safe> · Async: Coroutines/Flow
- Network: <Retrofit/Ktor> · Persistence: <Room/DataStore> · Images: <Coil>
- Tests: <JUnit4|5>, Turbine, <MockK only for framework edges>, Robolectric <yes/no>

## Module map
| Module | Role |
|---|---|
| `:app` | Entry point, navigation graph, DI root |
| `:design-system` | Tokens, theme, `Ds*` components (source of truth for UI) |
| `:core:model` | Pure Kotlin domain models |
| `:core:data` | Repositories |
| `:feature:<x>` | One feature: screen(s) + ViewModel |
| `:detekt-rules` | Custom detekt rules (DS enforcement) |
| `build-logic` | Gradle convention plugins |

## Conventions not enforced by tools
- ViewModel naming: `<Screen>ViewModel`, state `<Screen>UiState`, events `<Screen>Event`.
- Package by feature, not by layer.
- <add yours>

## Commands
- Harness: `./ag check fast|verify|full` (profiles in `.agents/config.yml`)
- Run app: `./gradlew :app:installDebug`

## Glossary
Domain terms. Specs, code names and UI copy use them consistently.
| Term (FR) | Code name | Definition |
|---|---|---|
| Utilisateur | `User` | <definition> |

## Pitfalls & lessons
Actionable lessons (max ~30). Format: `- <context>: <lesson> (source: F-012 | B-007 | review)`
- <e.g. Room schema exports are committed in core/data/schemas — bump the version on any entity change>
