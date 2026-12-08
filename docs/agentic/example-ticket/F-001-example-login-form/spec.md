# F-001 — Spec : Email login form

- Statut : clarified

> Worked example shipped with the kit (docs/agentic/example-ticket). Copy it to `tickets/` to try the gates, never edit it in place.

## Contexte
Users must sign in with an email and a password. The form is the first screen of the app, so it has to validate input before
calling the server and explain every failure in plain language.

## User stories
### US1 — Sign in with email (P1)
En tant qu'utilisateur, je veux me connecter avec mon e-mail et mon mot de passe afin d'accéder à mes données.
- AC-1.1 : Étant donné un e-mail et un mot de passe valides, quand j'appuie sur « Se connecter », alors je suis redirigé vers l'accueil.
- AC-1.2 : Étant donné un e-mail mal formé, quand j'appuie sur « Se connecter », alors un message d'erreur s'affiche sous le champ et aucun appel réseau n'est fait.

## Exigences fonctionnelles
- FR-001 : Le système doit valider le format de l'e-mail et la présence du mot de passe avant tout appel réseau.
- FR-002 : Le système doit afficher l'état de chargement pendant l'authentification et désactiver le bouton.
- FR-003 : Le système doit afficher une erreur distincte pour des identifiants refusés et pour une panne réseau.

## Exigences non fonctionnelles
- NFR-001 : Le formulaire est utilisable avec TalkBack (labels et erreurs annoncés).

## États UI attendus
- Chargement · Erreur de saisie · Erreur réseau · Identifiants refusés · Succès (navigation)

## Hors périmètre
- Mot de passe oublié, connexion sociale, création de compte.

## Questions ouvertes
- Aucune.
