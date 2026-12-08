# Setup agentic — Android / Compose

Kit spec-driven inspiré de spec-kit, pour un projet Android Jetpack Compose, pensé pour **limiter les tokens** : chaque outil renvoie à l'agent le minimum utile.

## Vue d'ensemble

```
AGENTS.md                     point d'entrée unique de tous les agents (court, renvoie vers le reste)
CLAUDE.md                     @AGENTS.md + spécificités Claude Code
ag                            CLI unique : ticket · task · board · check · ds · init · adr
.agents/
  config.yml                  config de tout l'outillage
  memory/                     constitution.md · project.md (faits, glossaire, pièges) · decisions/ (ADR, à la demande)
  commands/                   source des commandes /sdd-* (format neutre)
  templates/                  idea · spec · plan · bug · review · adr
  generated/                  design-system.json (./ag ds, servi par le MCP)
tickets/F-012-slug/           ticket.yml (ticket + sous-tâches) · idea · spec · plan · review   |  B-007-slug/ : ticket.yml · bug.md
tools/
  tickets/                    store · CLI · board web
  harness/check.py            Gradle sur les modules modifiés → une ligne par problème
  design_system/              extracteur Compose → JSON + config detekt
  mcp/design_system_mcp.py    serveur MCP : ds_search · ds_component · ds_tokens
  agentic/                    init_tools.py (./ag init) · adr.py · common.py
design-system/                module Compose annoté (exemple : 3 composants + tokens)
detekt-rules/                 3 règles detekt d'enforcement du design system (+ tests)
build-logic/                  convention plugin `agentic.quality` (detekt, ktlint, compose-rules, lint)
config/detekt/                detekt.yml + design-system.generated.yml (généré)
```

Commités : tout ce qui précède, y compris `.agents/generated/` et `design-system.generated.yml` (la CI vérifie qu'ils sont à jour).
Locaux, ignorés par git : les fichiers produits par `./ag init` (`.claude/commands/`, `.mcp.json`, `.cursor/`, `.github/prompts/`, `.vscode/mcp.json`, `.gemini/`), `build/agentic/`, `.codegraph/`.

## Tickets et sous-tâches

| | Ticket | Sous-tâche |
|---|---|---|
| C'est | ce qu'on livre : une feature ou un bug | comment on l'implémente, découlé du plan |
| Identifiant | `F-012` (feature) · `B-007` (bug) | `F-012.3` |
| Porte | spec (ou bug.md), plan, review | fichiers, exigences couvertes, composants Ds, critères d'acceptation |
| Statuts | `idea → spec → plan → dev → review → done` · `rejected` | `todo · in_progress · blocked · review · done` |

`dev` et `review` sont calculés : dès qu'une sous-tâche démarre le ticket passe en `dev`, quand toutes sont finies il passe en `review`. Le schéma de `ticket.yml` est documenté dans `tickets/README.md`.

| Action | Commande |
|---|---|
| Créer | `./ag ticket new feature "Connexion par email" [--priority P1] [--labels auth] [--doc idea]` · `./ag ticket new bug "Crash panier vide"` |
| Mettre à jour | `./ag ticket set F-012 title="…" priority=P1 labels=a,b assignee=… status=spec` |
| Clore / rejeter / supprimer | `./ag ticket done F-012` · `./ag ticket reject F-012 "raison"` · `./ag ticket delete F-012 [--force]` (refusé si le travail a commencé : préférer `reject`) |
| Sous-tâches | `./ag task add F-012 "titre" --files … --spec FR-001 --ds DsButton --accept "…" --deps 1` · `task set` · `task delete` |
| Exécution | `./ag task next --context` · `task start` · `task done` · `task block "raison"` · `task log "…"` |
| Vue d'ensemble | `./ag ticket list` · `./ag ticket show F-012` · `./ag board` (terminal) · `./ag ticket serve` (web) |

Plusieurs agents peuvent travailler en parallèle : chaque écriture prend un verrou (`tickets/.lock`).

Le **slug** (kebab-case minuscule, unique) vient du titre ou de `--slug login-crash` ; il est stocké dans `ticket.yml` et forme le nom du dossier. Toutes les commandes acceptent l'id ou le slug. `./ag ticket rename F-012 "Nouveau titre" [--slug x]` garde titre, slug et dossier synchronisés.

### Étapes verrouillées

Un agent ne peut pas sauter d'étape : chaque `/sdd-*` commence par `./ag gate <étape> <ID>`, et le CLI applique les mêmes contrôles lui-même (`--force` les contourne, avec une trace dans le log).

| Étape | Prérequis | Appliqué par |
|---|---|---|
| specify | si `idea.md` existe : verdict GO | `/sdd-specify` |
| plan | `spec.md` avec exigences, plus aucun `[NEEDS CLARIFICATION]` | `/sdd-plan` |
| tasks | `plan.md` rempli (approuvé si `tickets.require_plan_approval: true`) | `task add`, `ticket set status=plan` |
| implement | plan + sous-tâches (bug : évaluation confirmée), dépendances terminées | `task start` |
| bug-fix | `bug.md` : verdict « bug confirmé », reproduction, analyse, périmètre | `task add` (fichiers limités au périmètre) |
| bug-test | sous-tâches du correctif terminées | `/sdd-bug-test` |
| done | sous-tâches terminées + review `APPROVE` (feature) ou `Verdict : résolu` (bug) | `ticket done` |

## Workflow

```
Feature : /sdd-idea → /sdd-specify → /sdd-clarify → /sdd-plan → /sdd-tasks → /sdd-analyze → /sdd-implement (×N) → /sdd-review
Bug     : /sdd-bug-assess "<rapport>" slug=login-crash → /sdd-bug-fix B-007 → /sdd-bug-test B-007
Mémoire : /sdd-remember
```

| Commande | Produit | Modèle conseillé |
|---|---|---|
| `/sdd-idea` | ticket au statut `idea` + `idea.md`, verdict GO/NO-GO | fort |
| `/sdd-specify` | `spec.md` : user stories, FR/NFR/AC identifiés, états UI | fort |
| `/sdd-clarify` | questions une par une, spec mise à jour | fort |
| `/sdd-plan` | `plan.md` : fichiers, contrats, constitution, DS, décisions | fort |
| `/sdd-tasks` | sous-tâches avec fichiers, exigences, composants Ds, critères | moyen (`sonnet`) |
| `/sdd-analyze` | rapport lecture seule : couverture, incohérences, violations | fort |
| `/sdd-implement` | une sous-tâche, tests d'abord, `./ag check verify`, statut | moyen (`sonnet`) |
| `/sdd-review` | `review.md`, sous-tâches de correction | fort |
| `/sdd-bug-assess` | lecture seule : `bug.md` (rapport, reproduction, cause, périmètre du correctif, verdict) | fort |
| `/sdd-bug-fix` | sous-tâches limitées au périmètre évalué, test d'abord | moyen (`sonnet`) |
| `/sdd-bug-test` | lecture seule : rejoue la reproduction d'origine, verdict résolu / non résolu | moyen (`sonnet`) |
| `/sdd-remember` | mise à jour compacte de `project.md` (validée par toi) | petit (`haiku`) |

Les commandes sont écrites une fois dans `.agents/commands/`. Chaque développeur génère celles de son outil : `./ag init claude` (ou `cursor`, `copilot`, `gemini`, plusieurs à la fois). À relancer après modification d'une commande. Un outil sans slash commands lit directement `.agents/commands/<cmd>.md` (consigne dans `AGENTS.md`).

## Design system : obligatoire, via MCP

Le code Compose de `:design-system` est la seule source de vérité. Annotations et KDoc portent ce que l'agent doit savoir (`@DsComponent(category, replaces)`, `@DsTokens`, `@DsTokenValues`, `@param`, `@usage`, `@avoid`, `@sample`).

`./ag ds` génère :
- `.agents/generated/design-system.json`, servi par le MCP `design-system` : `ds_search "champ email"`, `ds_component DsTextField` (signature, paramètres, règles, exemple), `ds_tokens color` ;
- `config/detekt/design-system.generated.yml` : chaque `replaces` devient un import interdit hors du module.

`./ag ds --check` échoue si le catalogue est périmé ou si un composable public du DS n'est pas annoté/documenté.

Trois verrous obligent l'agent à passer par le DS :

| Verrou | Ce qu'il garantit | Où |
|---|---|---|
| Consignes | interroger `ds_search`/`ds_component` avant tout code UI, ne jamais deviner un paramètre | `AGENTS.md` §2, `/sdd-plan`, `/sdd-tasks`, `/sdd-implement` |
| Traçabilité | une sous-tâche qui touche un fichier UI déclare ses composants (`ds:`), qui doivent exister dans le catalogue **et** apparaître dans le code | `./ag task done`, `./ag check verify/full` (`ds-trace`) ; fichiers UI définis par `ui_files` dans `config.yml` |
| detekt | pas de composant Material remplacé, de `Color(…)`, de `16.dp`/`14.sp` hors du DS | `./ag check`, CI |

Limite connue : la traçabilité vérifie que le composant est utilisé, pas qu'il l'est bien. C'est le rôle de `/sdd-review`.

## Harness

| Profil | Quoi | Portée |
|---|---|---|
| `fast` | detekt (+ ktlint, règles Compose, règles DS) + Android Lint | modules modifiés vs `main` |
| `verify` | `fast` + tests unitaires + catalogue DS à jour + traçabilité DS | modules modifiés : **obligatoire avant `task done`** |
| `full` | `verify` + assemble + validation des tickets | tous les modules (CI) |

Sortie : une ligne par problème (`fichier:ligne [règle] message`), log complet dans `build/agentic/last-run.log`. Lint : uniquement le module (`checkDependencies = false`), existant gelé dans `lint-baseline.xml` (`./gradlew updateLintBaseline`), modules Kotlin purs ignorés.

## Réduction des coûts

| Source de gaspillage | Parade |
|---|---|
| Instructions chargées à chaque session | `AGENTS.md` court ; règles vérifiées par un outil non répétées dans la constitution ; fichiers agents en anglais |
| Exploration du code en boucle | CodeGraph (MCP) d'abord, lecture par plages de lignes |
| Relire toute la spec | `./ag task show F-012.3 --context` n'extrait que les exigences citées |
| Logs Gradle | `./ag check` : une ligne par problème |
| Lire le module DS | MCP `ds_search` / `ds_component` |
| Définitions d'outils MCP inutiles | MCP limité au design system ; tickets et harness via le terminal |
| Gros modèle pour du mécanique | `tier` par sous-tâche, `model:` par commande |
| Redécouvrir le projet | `project.md` ≤ 150 lignes (faits, glossaire, pièges) |

**CodeGraph** (tree-sitter + SQLite local, Kotlin supporté) :
```bash
npm i -g @colbymchenry/codegraph && codegraph install && codegraph init -i
```

## Versions

detekt 1.23.8 (dernière stable) + compose-rules 0.4.x. detekt 2.0 est en alpha ; la migration passera par les coordonnées `dev.detekt:*` et compose-rules 0.5.x. Les règles du kit n'utilisent que le PSI : migration mécanique.
