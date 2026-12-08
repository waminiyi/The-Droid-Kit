@AGENTS.md

## Claude Code specifics

- `/sdd-*` commands and the `design-system` MCP server are generated locally by `./ag init claude` (`.claude/commands/`, `.mcp.json`). Edit `.agents/commands/`, never the generated files.
- CodeGraph is wired by its own installer (`codegraph install`). For broad exploration, prefer one code-graph query over spawning an Explore sub-agent.
