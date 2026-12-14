---
description: "Analyze and clarify a feature, then write its specification and create its ticket"
argument-hint: "<feature description | F-012>"
tier: large
---
Specify: $ARGUMENTS

1. For an existing ticket, run `./ag gate specify <ID>` first; stop if blocked.
   Preserve existing requirement IDs and decisions. Never override an idea
   verdict. For a new feature, check `./ag ticket list --all` for overlap.
2. Read the project glossary and investigate relevant existing behavior with
   targeted code queries. Identify scope, alternatives, blind spots and edge
   cases, including errors, accessibility, lifecycle and UI states as relevant.
3. Draft the spec from `.agents/templates/spec.md`: prioritized user stories,
   stable FR/NFR/AC IDs and testable acceptance criteria, without technical
   design. Ask design-changing questions one at a time and incorporate each
   answer. Do not guess or leave blocking `[NEEDS CLARIFICATION]` markers.
   Keep the spec within two pages.
4. For a new feature, keep the draft in session storage until clarified, then
   create the ticket with `./ag ticket new feature "<title>"` and write the
   draft to its `spec.md` using the allocated ID. If creation fails, retain the
   draft and report the error; never invent an ID. For an existing ticket,
   update its spec in place, preserving history.
5. Set the spec front matter to `status: clarified`; check
   `./ag gate plan <ID>`. Report the ticket, decisions and `/sdd-plan <ID>`.
