---
status: clarified
---
# F-001 — Spec: Simplify the agentic feature workflow

## Context
The current feature workflow requires too many separate commands for work that
belongs together. Keep the existing quality guarantees while simplifying it.

## User stories
### US1 — Deliver a feature with four stages (P1)
As a kit user, I want one command each for specification, planning,
implementation and review so that the workflow is easier to follow.

- AC-1.1: Given a new feature, specification analyzes existing behavior and
  resolves blocking questions before creating its ticket.
- AC-1.2: Given a clarified specification, planning creates traceable,
  dependency-ordered sub-tasks without duplicating existing ones.
- AC-1.3: Given ready sub-tasks, implementation continues until completion or
  a blocker and commits each completed sub-task separately.
- AC-1.4: Given changes to review, review checks specification compliance,
  the design system, the constitution and the quality harness.

## Functional requirements
- FR-001: The feature workflow exposes specify, plan, implement and review;
  clarification and consistency analysis are integrated into those stages.
- FR-002: Specification investigates existing behavior, blind spots and edge
  cases, asks blocking questions individually and creates new tickets only
  after the specification is complete.
- FR-003: Planning creates or reconciles ordered, testable sub-tasks with
  requirement and design-system traceability.
- FR-004: Implementation processes ready sub-tasks in order, validates each,
  updates its status and creates an isolated commit without a co-author trailer.
- FR-005: Implementation stops for relevant pre-existing changes, pre-staged
  changes, validation failures, commit failures and unresolved blockers.
- FR-006: Review checks the specification, design system, constitution and
  harness, records findings and preserves human-controlled ticket closure.
- FR-007: Existing feature tickets and the separate bug workflow remain usable
  without rewriting ticket history or bypassing existing decisions.
- FR-008: Remove the context budget command and all its automated checks.

## Non-functional requirements
- NFR-001: Existing quality, design-system, gate and guard protections remain
  in place except for the removed context-budget check.
- NFR-002: Generated commands and documentation describe the same workflow.

## Out of scope
- Changing Android application behavior, dependencies or the constitution.
