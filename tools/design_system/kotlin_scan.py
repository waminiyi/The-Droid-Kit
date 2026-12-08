"""Minimal Kotlin source scanner for design-system extraction.

Not a full parser: it relies on the conventions of `:design-system` (annotations + KDoc) and on
balanced-bracket scanning that correctly skips strings and comments. Stdlib only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

OPEN_TO_CLOSE = {"(": ")", "[": "]", "{": "}"}


def _skip_string_or_comment(text: str, i: int) -> int:
    """If text[i] starts a string/comment, return the index just after it; else return i."""
    if text.startswith('"""', i):
        end = text.find('"""', i + 3)
        return len(text) if end < 0 else end + 3
    if text[i] == '"':
        j = i + 1
        while j < len(text) and text[j] != '"':
            j += 2 if text[j] == "\\" else 1
        return j + 1
    if text[i] == "'":
        j = i + 1
        while j < len(text) and text[j] != "'":
            j += 2 if text[j] == "\\" else 1
        return j + 1
    if text.startswith("//", i):
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return len(text) if end < 0 else end + 2
    return i


def matching(text: str, open_index: int) -> int:
    """Index of the bracket closing the one at `open_index`."""
    stack = [OPEN_TO_CLOSE[text[open_index]]]
    i = open_index + 1
    while i < len(text):
        skipped = _skip_string_or_comment(text, i)
        if skipped != i:
            i = skipped
            continue
        char = text[i]
        if char in OPEN_TO_CLOSE:
            stack.append(OPEN_TO_CLOSE[char])
        elif stack and char == stack[-1]:
            stack.pop()
            if not stack:
                return i
        i += 1
    raise ValueError(f"unbalanced bracket at {open_index}")


def split_top_level(text: str, sep: str = ",") -> list[str]:
    """Split on `sep` outside brackets, generics, strings and comments."""
    parts, depth, angle, start, i = [], 0, 0, 0, 0
    while i < len(text):
        skipped = _skip_string_or_comment(text, i)
        if skipped != i:
            i = skipped
            continue
        char = text[i]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "<" and i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
            angle += 1
        elif char == ">" and angle and text[i - 1] != "-":
            angle -= 1
        elif char == sep and depth == 0 and angle == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return [p for p in parts if p.strip()]


def find_top_level(text: str, char: str) -> int:
    """First index of `char` at depth 0 (ignores `==`, `->`, `>=`, `<=`, `!=` for '=')."""
    depth, angle, i = 0, 0, 0
    while i < len(text):
        skipped = _skip_string_or_comment(text, i)
        if skipped != i:
            i = skipped
            continue
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "<" and i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
            angle += 1
        elif c == ">" and angle and text[i - 1] != "-":
            angle -= 1
        elif c == char and depth == 0 and angle == 0:
            if char == "=" and (text[i + 1:i + 2] in ("=", ">") or text[i - 1:i] in ("=", "!", "<", ">")):
                i += 1
                continue
            return i
        i += 1
    return -1


# ---------------------------------------------------------------- KDoc

@dataclass
class KDoc:
    summary: str = ""
    description: str = ""
    params: dict[str, str] = field(default_factory=dict)
    tags: dict[str, list[str]] = field(default_factory=dict)


KDOC_BLOCK = re.compile(r"/\*\*(.*?)\*/", re.S)


def parse_kdoc(raw: str | None) -> KDoc:
    doc = KDoc()
    if not raw:
        return doc
    lines = [re.sub(r"^\s*\*?\s?", "", line).rstrip() for line in raw.strip().strip("*").splitlines()]
    body: list[str] = []
    current: tuple[str, str | None] | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current is None:
            return
        tag, name = current
        text = " ".join(x.strip() for x in buffer).strip()
        if tag in ("param", "property") and name:
            doc.params[name] = text
        else:
            doc.tags.setdefault(tag, []).append(text)

    for line in lines:
        tag = re.match(r"@(\w+)\s*(.*)", line.strip())
        if tag:
            flush()
            name, rest = None, tag.group(2)
            if tag.group(1) in ("param", "property"):
                name, _, rest = rest.partition(" ")
            current, buffer = (tag.group(1), name), [rest]
        elif current is not None:
            buffer.append(line)
        else:
            body.append(line)
    flush()
    text = "\n".join(body).strip()
    paragraphs = re.split(r"\n\s*\n", text)
    doc.summary = " ".join(paragraphs[0].split()) if paragraphs and paragraphs[0] else ""
    doc.description = text
    return doc


def kdoc_before(text: str, index: int) -> str | None:
    """KDoc that immediately precedes `index`, allowing annotations/modifiers in between."""
    head = text[:index].rstrip()
    while True:  # strip trailing annotations like @Immutable / @Foo(...)
        match = re.search(r"@[\w.]+(\([^()]*\))?\s*$", head)
        if not match:
            break
        head = head[:match.start()].rstrip()
    if head.endswith("*/"):
        start = head.rfind("/**")
        if start >= 0:
            return head[start + 3:-2]
    return None


def strip_leading_kdoc(chunk: str) -> tuple[str | None, str]:
    match = re.match(r"\s*/\*\*(.*?)\*/\s*", chunk, re.S)
    if match:
        return match.group(1), chunk[match.end():]
    return None, chunk


def strip_comments(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        if text.startswith("//", i) or text.startswith("/*", i):
            i = _skip_string_or_comment(text, i)
            continue
        if text[i] in "\"'":
            j = _skip_string_or_comment(text, i)
            out.append(text[i:j])
            i = j
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


# ---------------------------------------------------------------- declarations

@dataclass
class Param:
    name: str
    type: str
    default: str | None
    kdoc: str | None = None


ANNOTATION = re.compile(r"@[\w.]+(?::\w+)?")
MODIFIERS = re.compile(r"\b(vararg|noinline|crossinline|override|private|internal|public|protected)\b\s*")


def _remove_leading_annotations(chunk: str) -> str:
    """Drop annotations placed before the parameter name; keep type annotations (`@Composable () -> Unit`)."""
    chunk = chunk.lstrip()
    while True:
        match = ANNOTATION.match(chunk)
        if not match:
            return chunk
        end = match.end()
        if end < len(chunk) and chunk[end] == "(":  # annotation arguments are adjacent: @Foo(...)
            end = matching(chunk, end) + 1
        chunk = chunk[end:].lstrip()


def parse_params(param_list: str) -> list[Param]:
    params = []
    for chunk in split_top_level(param_list):
        kdoc, rest = strip_leading_kdoc(chunk)
        rest = strip_comments(rest)
        rest = MODIFIERS.sub("", _remove_leading_annotations(rest)).strip()
        rest = re.sub(r"^(val|var)\s+", "", rest)
        eq = find_top_level(rest, "=")
        default = " ".join(rest[eq + 1:].split()) if eq >= 0 else None
        decl = rest[:eq] if eq >= 0 else rest
        name, _, type_ = decl.partition(":")
        params.append(Param(name.strip(), " ".join(type_.split()), default, kdoc))
    return params


def named_args(arg_list: str) -> dict[str, str]:
    out = {}
    for index, chunk in enumerate(split_top_level(arg_list)):
        chunk = strip_comments(chunk).strip()
        eq = find_top_level(chunk, "=")
        if eq >= 0:
            out[chunk[:eq].strip()] = " ".join(chunk[eq + 1:].split())
        else:
            out[f"_{index}"] = " ".join(chunk.split())
    return out


def string_literals(text: str) -> list[str]:
    return re.findall(r'"((?:[^"\\]|\\.)*)"', text)


def function_body(text: str, name: str) -> str | None:
    match = re.search(rf"\bfun\s+{re.escape(name)}\s*\(", text)
    if not match:
        return None
    close = matching(text, match.end() - 1)
    brace = text.find("{", close)
    if brace < 0:
        return None
    body = text[brace + 1:matching(text, brace)]
    lines = body.strip("\n").splitlines()
    indent = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return "\n".join(l[indent:] for l in lines).strip()


def skip_angle(text: str, open_index: int) -> int:
    """Index after the `>` closing the generic list opened at `open_index` (`<T : Comparable<T>>`, `<T : () -> Unit>`)."""
    depth = 0
    i = open_index
    while i < len(text):
        char = text[i]
        if char == "<":
            depth += 1
        elif char == ">" and text[i - 1] != "-":  # `->` is a function arrow, not a closing bracket
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced generic parameter list")


def find_function(text: str, start: int) -> tuple[str, int] | None:
    """First `fun [<T>] [Receiver.]name(` at or after `start`: (name, index of its opening parenthesis)."""
    match = re.compile(r"\bfun\s*").search(text, start)
    if not match:
        return None
    i = match.end()
    if text[i:i + 1] == "<":
        i = skip_angle(text, i)
    declaration = re.compile(r"\s*((?:[\w.]|<[^()]*?>\.)*?(\w+))\s*\(").match(text, i)
    if not declaration:
        return None
    return declaration.group(2), declaration.end() - 1


_ANNOTATION_AT_END = re.compile(r"(@[\w.]+)(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?\s*\Z")


def annotations_before(text: str, index: int) -> list[str]:
    """Names of the annotations stacked directly above `index` (`@DsComponent(...)` then `@Composable` -> both).

    Stops at the first thing that is not an annotation (KDoc end, `}` of the previous declaration...), so an
    annotation of a neighbouring function is never attributed to this one.
    """
    names: list[str] = []
    position = index
    while True:
        head = text[max(0, position - 1500):position]
        match = _ANNOTATION_AT_END.search(head)
        if not match:
            return names
        names.append(match.group(1))
        position -= len(head) - match.start()
