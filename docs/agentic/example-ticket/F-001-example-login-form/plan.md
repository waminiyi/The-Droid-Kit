# F-001 — Plan : Email login form

- Statut : approved

## Approche
Un `LoginViewModel` expose un `StateFlow<LoginUiState>` et reçoit des `LoginEvent`. La validation est une fonction pure testée
sans Android. L'écran `LoginScreen` est sans état et n'utilise que des composants `Ds*` (`DsTextField`, `DsButton`, `DsText`).
L'appel d'authentification passe par un `AuthRepository` injecté, remplacé par un faux dans les tests.

## Conformité constitution
| Article | OK / écart | Note |
|---|---|---|
| C-1 Architecture | OK | UI -> ViewModel -> repository, flux unidirectionnel |
| C-2 UI & DS | OK | uniquement `Ds*` et `DsTheme` |
| C-3 Clarté | OK | validation isolée dans `LoginValidator` |
| C-4 Tests | OK | ViewModel et validator testés avec Turbine |
| C-5 Dépendances | OK | aucune nouvelle dépendance |

## Impact modules & fichiers
| Module | Fichier (nouveau/modifié) | Rôle |
|---|---|---|
| :feature:login | `LoginValidator.kt` (nouveau) | règles de validation pures |
| :feature:login | `LoginViewModel.kt` (nouveau) | état, événements, appel repository |
| :feature:login | `ui/LoginScreen.kt` (nouveau) | écran Compose |

## Design system
- Composants utilisés (vérifiés via `ds_search` / `ds_component`) : DsTextField, DsButton
- Composants manquants à créer dans `:design-system` : aucun

## Stratégie de test
- Unitaires : `LoginValidator` (cas valides et invalides), `LoginViewModel` (chargement, erreur réseau, identifiants refusés)

## Décisions
- Validation côté client uniquement pour le format ; le serveur reste la source de vérité des identifiants.

## Risques
- Messages d'erreur à traduire si l'app devient multilingue.

## Traçabilité
| Exigence | Couverte par |
|---|---|
| FR-001 | F-001.1 |
| FR-002 | F-001.2 |
| FR-003 | F-001.2 |
