---
description: "Update project memory from what was learned (concise, deduplicated)"
argument-hint: "[what to remember | empty = infer from this session]"
tier: small
claude_model: haiku
---
Update the project memory with: $ARGUMENTS

1. Classify each item:
   - stable project fact (module, convention, command) → the right section of `.agents/memory/project.md` (replace stale lines);
   - lesson learned → `## Pitfalls & lessons` of `project.md` (format in that section);
   - domain term → `## Glossary` of `project.md`;
   - project-wide architectural decision → `./ag adr new "title"` and fill it;
   - rule that could be automated → propose a detekt rule or harness check instead of a memory line.
2. Deduplicate and compress: merge with existing lines, delete obsolete ones. `project.md` stays ≤ 150 lines.
3. Never write secrets, personal data or transient state (current branch, today's errors).
4. Show the diff of the memory files and ask the human to confirm before keeping it.
