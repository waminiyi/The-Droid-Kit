#!/usr/bin/env bash
# One-shot setup of a fresh clone: hooks, tool configs, git base, CodeGraph, then a health report.
#   ./scripts/bootstrap.sh [claude|cursor|copilot|gemini ...]     (default: claude)
# Safe to re-run. Installs nothing globally: it tells you what is missing instead.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

tools=("$@")
[ ${#tools[@]} -gt 0 ] || tools=(claude)

step() { printf '\n==> %s\n' "$*"; }

step "Prerequisites"
for bin in git python3; do
  command -v "$bin" >/dev/null || { echo "missing: $bin" >&2; exit 2; }
done
if ! python3 -c "import yaml" 2>/dev/null && ! command -v uv >/dev/null; then
  echo "PyYAML missing and uv not found: run 'pip install pyyaml' (or install uv), then re-run." >&2
  exit 2
fi
command -v java >/dev/null || echo "warning: java not found, Gradle checks will fail (JDK 17+)" >&2

step "Git hooks (pre-commit guard)"
./ag hooks install

step "Git base for 'changed files' scope"
if git remote | grep -q .; then
  git fetch --quiet origin main 2>/dev/null && echo "origin/main fetched" || echo "could not fetch origin/main (offline?): scope falls back to the last green run"
else
  echo "no git remote: scope falls back to the last green run"
fi

step "Slash commands and MCP config for: ${tools[*]}"
./ag init "${tools[@]}"

step "Design-system catalog"
./ag ds --check || { echo "catalog stale: regenerating"; ./ag ds; }

step "CodeGraph (token saver)"
if [ -d .codegraph ]; then
  echo "index present"
elif command -v codegraph >/dev/null; then
  codegraph init -i
else
  echo "not installed (optional): npm i -g @colbymchenry/codegraph && codegraph install && codegraph init -i"
fi

step "Health report"
./ag doctor || { echo; echo "doctor found failures: fix them before starting."; exit 1; }
echo
echo "Ready. Restart your agent tool so it loads the generated MCP servers and /sdd-* commands."
