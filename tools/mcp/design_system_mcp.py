#!/usr/bin/env python3
"""Design-system MCP server (stdio, no SDK dependency).

Agents must query it before writing UI: ds_search (find), ds_component (exact API + example), ds_tokens.
Data: .agents/generated/design-system.json, produced by `./ag ds` from the Compose code of :design-system.
Registered for your tool by `./ag init <tool>`.
"""
from __future__ import annotations

import json
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
from common import ROOT, config  # noqa: E402

SERVER_INFO = {"name": "design-system", "version": "2.0.0"}
DEFAULT_PROTOCOL = "2025-06-18"
STR = {"type": "string"}


def _schema(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties, "required": required or [], "additionalProperties": False}


def _catalog() -> dict:
    settings = config().get("design_system")
    if not settings:
        raise ValueError("design system not set up yet")
    path = ROOT / settings["out_json"]
    if not path.exists():
        raise ValueError("design-system catalog missing: run ./ag ds")
    return json.loads(path.read_text(encoding="utf-8"))


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


# ------------------------------------------------------------------ design system

def ds_search(query: str, limit: int = 8) -> str:
    catalog = _catalog()
    wanted = _words(query)
    scored = []
    for c in catalog["components"]:
        score = 5 * len(wanted & _words(c["name"])) + 3 * len(wanted & _words(c["category"]))
        score += 4 * len(wanted & _words(" ".join(r.rsplit(".", 1)[-1] for r in c["replaces"])))
        details = [c["summary"], c.get("description") or "", *c["usage"], *(p["name"] + " " + p["doc"] for p in c["params"])]
        score += len(wanted & _words(" ".join(details)))
        if score:
            scored.append((score, f"component {c['name']} ({c['category']}): {c['summary']}"))
    for group in catalog["tokens"]:
        for item in group["items"]:
            score = 3 * len(wanted & _words(item["name"] + " " + group["category"])) + len(wanted & _words(item["doc"]))
            if score:
                scored.append((score, f"token {group['accessor']}.{item['name']}: {item['doc']}"))
    scored.sort(key=lambda s: -s[0])
    lines = [line for _, line in scored[:limit]]
    return "\n".join(lines) if lines else "no match — the element may be missing: propose a new Ds component (C-2)"


def ds_component(name: str) -> str:
    for c in _catalog()["components"]:
        if c["name"].lower() == name.lower():
            out = [f"# {c['name']} ({c['category']})", c["description"] or c["summary"], "", f"`{c['signature']}`", "",
                   "| param | type | default | doc |", "|---|---|---|---|"]
            out += [f"| {p['name']} | `{p['type']}` | {p['default'] or 'required'} | {p['doc']} |" for p in c["params"]]
            out += [""] + [f"- Use: {u}" for u in c["usage"]] + [f"- Avoid: {a}" for a in c["avoid"]]
            if c["replaces"]:
                out.append("- Replaces (forbidden in features): " + ", ".join(c["replaces"]))
            if c["example"]:
                out += ["", "```kotlin", c["example"], "```"]
            return "\n".join(out)
    names = ", ".join(c["name"] for c in _catalog()["components"])
    return f"unknown component '{name}'. Available: {names}"


def ds_tokens(category: str | None = None) -> str:
    out = []
    for group in _catalog()["tokens"]:
        if category and group["category"] != category:
            continue
        out.append(f"## {group['category']} — {group['accessor']}.<name>")
        for item in group["items"]:
            value = item.get("values") or item.get("value") or ""
            if isinstance(value, dict):
                value = ", ".join(f"{k} {v}" for k, v in value.items())
            out.append(f"- {item['name']} ({value}): {item['doc']}")
    return "\n".join(out) or f"unknown category '{category}'"


TOOLS = {
    "ds_search": (ds_search, "MANDATORY before writing UI: find design-system components/tokens for a need, "
                             "e.g. 'email input', 'error color', 'TextField'.",
                  _schema({"query": STR, "limit": {"type": "integer"}}, ["query"])),
    "ds_component": (ds_component, "Exact API of a Ds component (params, usage rules, example). Call it for every "
                                   "component you use; never guess parameters.",
                     _schema({"name": STR}, ["name"])),
    "ds_tokens": (ds_tokens, "Design tokens, optionally one category (color, spacing, typography, shape, size).",
                  _schema({"category": STR})),
}


def handle(message: dict) -> dict | None:
    method, msg_id = message.get("method"), message.get("id")
    if msg_id is None:  # notification
        return None
    if method == "initialize":
        version = message.get("params", {}).get("protocolVersion") or DEFAULT_PROTOCOL
        result = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO,
                  "instructions": "Design-system catalog of this Android app. Before writing or changing UI code, "
                                  "call ds_search for each UI element and ds_component for each component you use. "
                                  "Never use Material components, raw colors or dp/sp literals in features."}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_, d, s) in TOOLS.items()]}
    elif method == "tools/call":
        params = message.get("params", {})
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        try:
            text, is_error = TOOLS[name][0](**args), False
        except (ValueError, TypeError) as error:
            text, is_error = f"error: {error}", True
        result = {"content": [{"type": "text", "text": text}], "isError": is_error}
    else:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def cli(argv: list[str]) -> int:
    """Same three tools from the terminal, for sessions where the MCP server is not loaded:
    `./ag ds search "email input"` · `./ag ds component DsTextField` · `./ag ds tokens [category]`."""
    usage = "usage: ./ag ds search <need> | component <Name> | tokens [category]"
    if not argv:
        print(usage)
        return 2
    command, rest = argv[0], argv[1:]
    try:
        if command == "search" and rest:
            print(ds_search(" ".join(rest)))
        elif command == "component" and len(rest) == 1:
            print(ds_component(rest[0]))
        elif command == "tokens" and len(rest) <= 1:
            print(ds_tokens(rest[0] if rest else None))
        else:
            print(usage)
            return 2
    except ValueError as error:
        print(f"error: {error}")
        return 1
    return 0


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        raise SystemExit(cli(sys.argv[2:]))
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            response = handle(json.loads(line))
        except Exception:  # never crash the server on one bad message
            traceback.print_exc(file=sys.stderr)
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": "internal error"}}
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
