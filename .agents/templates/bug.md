---
slug: <slug>
severity: major        # blocker | major | minor
verdict: to-assess     # to-assess | confirmed | not-a-bug | missing-info  (/sdd-bug-fix needs confirmed)
fix_scope: []          # files the fix may touch, e.g. [app/src/A.kt]; sub-tasks are limited to them
resolution: pending    # pending | resolved | not-resolved  (set by /sdd-bug-test, read by ./ag ticket done)
---
# <ID> — Bug: <title>

> Bug flow: /sdd-bug-assess (read-only: Report → Fix plan, sets verdict and fix_scope) → /sdd-bug-fix → /sdd-bug-test (sets resolution).

## Report
<the report text, verbatim>

## Symptom
<what is observed, where, which version>

## Reproduction
<replayable steps: command, test or manipulation; Expected: … · Actual: …>

## Analysis
<suspect code paths (file:line), root cause, hypotheses ruled out>

## Fix plan
<regression test (lowest possible layer), minimal change, other occurrences of the pattern, risks>

## Fix
<filled by /sdd-bug-fix: the change, the test added, scope extensions and why>

## Verification
<filled by /sdd-bug-test: reproduction replayed and the results>

## Lesson
<one line for the Pitfalls section of project.md if it generalizes>
