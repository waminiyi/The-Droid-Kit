#!/usr/bin/env python3
"""Extract the Compose design system into agent-friendly artifacts.

Source of truth = Kotlin code in :design-system, annotated with @DsTokens / @DsTokenValues / @DsComponent.
Outputs (paths in .agents/config.yml):
  - design-system.json : catalog served to agents by the MCP server (ds_search, ds_component, ds_tokens)
  - design-system.generated.yml : detekt config (forbidden composables -> Ds replacement)

  ./ag ds            regenerate
  ./ag ds --check    exit 1 if outputs are stale or a public composable is undocumented
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
from common import ROOT, config, rel, write_if_changed  # noqa: E402
from kotlin_scan import (  # noqa: E402
    annotations_before, find_function, function_body, kdoc_before, matching, named_args, parse_kdoc, parse_params, string_literals,
    strip_comments,
)

COLOR_LITERAL = re.compile(r"^Color\(\s*0x([0-9A-Fa-f]{8})\s*\)$")


def normalize_value(expr: str | None, constants: dict[str, str]) -> str | None:
    if expr is None:
        return None
    expr = constants.get(expr, expr)
    color = COLOR_LITERAL.match(expr)
    if color:
        argb = color.group(1).upper()
        return f"#{argb[2:]}" if argb.startswith("FF") else f"#{argb}"
    expr = re.sub(r"\bTextStyle\((.*)\)$", r"\1", expr)  # compact typography
    expr = re.sub(r"\bRoundedCornerShape\((.*)\)$", r"rounded \1", expr)
    return expr if len(expr) <= 120 else expr[:117] + "..."


def scan_constants(text: str) -> dict[str, str]:
    """`object X { val Y = expr }` -> {"X.Y": "expr"} (used to resolve palette references)."""
    constants: dict[str, str] = {}
    for match in re.finditer(r"\bobject\s+(\w+)\s*\{", text):
        body = text[match.end():matching(text, match.end() - 1)]
        for prop in re.finditer(r"\bval\s+(\w+)\s*(?::[^=\n]+)?=\s*([^\n]+)", strip_comments(body)):
            constants[f"{match.group(1)}.{prop.group(1)}"] = prop.group(2).strip()
    return constants


def scan_token_classes(path: Path, text: str) -> list[dict]:
    groups = []
    for match in re.finditer(r"@DsTokens\s*\(", text):
        args = named_args(text[match.end():matching(text, match.end() - 1)])
        decl = re.compile(r"\b(?:data\s+)?(class|object)\s+(\w+)").search(text, match.end())
        kind, name = decl.group(1), decl.group(2)
        doc = parse_kdoc(kdoc_before(text, match.start()))
        items = []
        if kind == "class":
            paren = text.index("(", decl.end())
            for param in parse_params(text[paren + 1:matching(text, paren)]):
                items.append({"name": param.name, "type": param.type, "doc": parse_kdoc(param.kdoc).summary,
                              "default": param.default})
        else:
            brace = text.index("{", decl.end())
            body = text[brace + 1:matching(text, brace)]
            pattern = re.compile(r"(?:/\*\*(?P<doc>.*?)\*/\s*)?(?:@\w+\s*)*val\s+(?P<name>\w+)\s*(?::\s*(?P<type>[^=\n]+))?=\s*(?P<value>[^\n]+)", re.S)
            for prop in pattern.finditer(body):
                items.append({"name": prop["name"], "type": (prop["type"] or "").strip(),
                              "doc": parse_kdoc(prop["doc"]).summary, "default": prop["value"].strip()})
        groups.append({
            "category": string_literals(args.get("category", args.get("_0", "")))[0],
            "accessor": string_literals(args.get("accessor", args.get("_1", "")))[0],
            "type": name, "doc": doc.summary, "file": rel(path), "items": items, "variants": {},
        })
    return groups


def scan_token_values(text: str) -> list[tuple[str, str, dict[str, str]]]:
    """@DsTokenValues("light") val X = DsColorScheme(primary = ..., ...) -> (variant, class, args)."""
    found = []
    for match in re.finditer(r"@DsTokenValues\s*\(", text):
        args = text[match.end():matching(text, match.end() - 1)]
        variant = string_literals(args)[0]
        call = re.compile(r"\bval\s+\w+\s*(?::[^=]+)?=\s*(\w+)\s*\(").search(text, match.end())
        paren = call.end() - 1
        found.append((variant, call.group(1), named_args(text[paren + 1:matching(text, paren)])))
    return found


def scan_components(path: Path, text: str) -> list[dict]:
    components = []
    for match in re.finditer(r"@DsComponent\s*\(", text):
        args = named_args(text[match.end():matching(text, match.end() - 1)])
        found = find_function(text, match.end())
        if found is None:
            raise ValueError(f"{rel(path)}: @DsComponent is not followed by a function")
        name, paren = found
        params = parse_params(text[paren + 1:matching(text, paren)])
        doc = parse_kdoc(kdoc_before(text, match.start()))
        signature = f"{name}(" + ", ".join(
            f"{p.name}: {p.type}" + (f" = {p.default}" if p.default else "") for p in params
        ) + ")"
        sample = None
        for ref in doc.tags.get("sample", []):
            sample = function_body(text, ref.split(".")[-1].strip())
        components.append({
            "name": name,
            "category": string_literals(args.get("category", args.get("_0", "")))[0],
            "summary": doc.summary,
            "description": doc.description if doc.description != doc.summary else None,
            "signature": signature,
            "params": [{"name": p.name, "type": p.type, "default": p.default, "required": p.default is None,
                        "doc": doc.params.get(p.name, "")} for p in params],
            "usage": doc.tags.get("usage", []),
            "avoid": doc.tags.get("avoid", []),
            "replaces": string_literals(args.get("replaces", "")),
            "example": sample,
            "file": rel(path),
        })
    return components


def undocumented_composables(path: Path, text: str) -> list[str]:
    """Public @Composable functions without @DsComponent (previews and internal/private excluded)."""
    problems = []
    for match in re.finditer(r"@Composable\s+((?:\w+\s+)*)fun\s*(?:<[^()]*?>\s*)?(?:[\w.]+\.)?(\w+)\s*\(", text):
        modifiers, name = match.group(1), match.group(2)
        if re.search(r"\b(private|internal)\b", modifiers):
            continue
        annotations = annotations_before(text, match.start())
        if "@DsComponent" not in annotations and "@Preview" not in annotations:
            line = text[:match.start()].count("\n") + 1
            problems.append(f"{rel(path)}:{line}: public composable {name} lacks @DsComponent")
    return problems


def source_files() -> list[Path]:
    settings = config().get("design_system", {})
    return sorted(p for src in settings.get("sources", []) for p in (ROOT / src).rglob("*.kt"))


def build_catalog(files: list[Path] | None = None) -> tuple[dict, list[str]]:
    """Catalog + warnings from Kotlin files (default: the configured design-system sources)."""
    files = sorted(files) if files is not None else source_files()
    texts = {p: p.read_text(encoding="utf-8") for p in files}
    constants: dict[str, str] = {}
    for text in texts.values():
        constants.update(scan_constants(text))

    groups, components, warnings = [], [], []
    values: list[tuple[str, str, dict[str, str]]] = []
    for path, text in texts.items():
        groups += scan_token_classes(path, text)
        values += scan_token_values(text)
        components += scan_components(path, text)
        warnings += undocumented_composables(path, text)

    by_type = {g["type"]: g for g in groups}
    for variant, type_name, args in values:
        group = by_type.get(type_name)
        if group:
            group["variants"][variant] = {k: normalize_value(v, constants) for k, v in args.items()}
    for group in groups:
        for item in group["items"]:
            item["value"] = normalize_value(item.pop("default"), constants)
            for variant, mapping in group["variants"].items():
                if item["name"] in mapping:
                    item.setdefault("values", {})[variant] = mapping[item["name"]]
        group.pop("variants")

    for component in components:
        if not component["summary"]:
            warnings.append(f"{component['file']}: {component['name']} has no KDoc summary")
        for param in component["params"]:
            if not param["doc"]:
                warnings.append(f"{component['file']}: {component['name']}({param['name']}) has no @param doc")
    for group in groups:
        for item in group["items"]:
            if not item["doc"]:
                warnings.append(f"{group['file']}: token {group['type']}.{item['name']} has no KDoc")

    catalog = {
        "version": 1,
        "generated_by": "./ag ds",
        "tokens": sorted(groups, key=lambda g: g["category"]),
        "components": sorted(components, key=lambda c: (c["category"], c["name"])),
    }
    return catalog, warnings


def render_detekt(catalog: dict) -> str:
    replacements = sorted(
        f"{fqn}={component['name']}" for component in catalog["components"] for fqn in component["replaces"]
    )
    lines = [
        "# generated by ./ag ds from @DsComponent(replaces = ...) — do not edit",
        "design-system:",
        "  DsForbiddenComposable:",
        "    replacements:",
    ]
    lines += [f"      - '{r}'" for r in replacements] or ["      []"]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail on stale outputs or undocumented API")
    args = parser.parse_args()

    settings = config().get("design_system", {})
    catalog, warnings = build_catalog()
    outputs = {
        ROOT / settings["out_json"]: json.dumps(catalog, indent=1, ensure_ascii=False) + "\n",
        ROOT / settings["out_detekt"]: render_detekt(catalog),
    }
    drift: list[str] = []
    for path, content in outputs.items():
        write_if_changed(path, content, args.check, drift)

    for warning in warnings:
        print(f"warning: {warning}")
    summary = f"ds: {len(catalog['components'])} components, {sum(len(g['items']) for g in catalog['tokens'])} tokens"
    if args.check:
        if drift:
            print("stale design-system outputs (run ./ag ds): " + ", ".join(drift))
        if drift or warnings:
            return 1
        print(summary + " — up to date")
        return 0
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
