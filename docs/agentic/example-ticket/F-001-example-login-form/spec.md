---
status: clarified
---
# F-001 — Spec: Email login form

> Worked example shipped with the kit (docs/agentic/example-ticket). Copy it to `tickets/` to try the gates, never edit it in place.

## Context
Users must sign in with an email and a password. The form is the first screen of the app, so it has to validate input before
calling the server and explain every failure in plain language.

## User stories
### US1 — Sign in with email (P1)
As a user, I want to sign in with my email and password so that I can access my data.
- AC-1.1: Given a valid email and password, when I tap "Sign in", then I am taken to the home screen.
- AC-1.2: Given a malformed email, when I tap "Sign in", then an error message appears under the field and no network call is made.

## Functional requirements
- FR-001: The system must validate the email format and the presence of the password before any network call.
- FR-002: The system must show a loading state during authentication and disable the button.
- FR-003: The system must show a distinct error for refused credentials and for a network failure.

## Non-functional requirements
- NFR-001: The form is usable with TalkBack (labels and errors are announced).

## Expected UI states
- Loading · Input error · Network error · Credentials refused · Success (navigation)

## Out of scope
- Forgotten password, social sign-in, account creation.

## Open questions
- None.
