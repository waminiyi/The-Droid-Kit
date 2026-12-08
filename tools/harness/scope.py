"""Which Gradle modules a change touches: the changed modules plus everything that depends on them.

Pure functions over a project root, so they can be tested against a temporary Gradle skeleton.
"""
from __future__ import annotations

import re
from pathlib import Path

BUILD_FILES = ("build.gradle.kts", "build.gradle")
PROJECT_DEP = re.compile(r"""project\(\s*(?:path\s*=\s*)?["'](:[\w:.\-]+)["']\s*\)""")
TYPESAFE_DEP = re.compile(r"\bprojects\.((?:[A-Za-z]\w*)(?:\.[A-Za-z]\w*)*)")
INCLUDE = re.compile(r"""include\s*\(([^)]*)\)""", re.S)


def _build_file(directory: Path) -> Path | None:
    return next((directory / name for name in BUILD_FILES if (directory / name).is_file()), None)


def module_of(path: str, root: Path) -> str | None:
    """Nearest enclosing Gradle module (":app", ":feature:login") of a repo-relative file, None for the root."""
    current = (root / path).parent
    while current != root and root in current.parents:
        if _build_file(current):
            return ":" + current.relative_to(root).as_posix().replace("/", ":")
        current = current.parent
    return None


def _directory(module: str, root: Path) -> Path:
    return root / module.strip(":").replace(":", "/")


def modules(root: Path) -> list[str]:
    """Modules declared by `include(...)` in settings.gradle(.kts) that have a build file."""
    found: list[str] = []
    for name in ("settings.gradle.kts", "settings.gradle"):
        settings = root / name
        if settings.is_file():
            for call in INCLUDE.findall(settings.read_text(encoding="utf-8")):
                found += re.findall(r"""["'](:[\w:.\-]+)["']""", call)
    return sorted({m for m in found if _build_file(_directory(m, root))})


def _squash(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def dependency_graph(root: Path) -> dict[str, set[str]]:
    """module -> modules it depends on, from `project(":x")` and `projects.x.y` in its build file."""
    known = modules(root)
    by_squashed = {_squash(m): m for m in known}
    graph: dict[str, set[str]] = {}
    for module in known:
        build = _build_file(_directory(module, root))
        text = build.read_text(encoding="utf-8") if build else ""
        deps = {d for d in PROJECT_DEP.findall(text) if d in known}
        for accessor in TYPESAFE_DEP.findall(text):
            target = by_squashed.get(_squash(accessor))
            if target:
                deps.add(target)
        graph[module] = deps - {module}
    return graph


def with_dependents(changed: set[str], graph: dict[str, set[str]]) -> set[str]:
    """`changed` plus every module that (transitively) depends on one of them."""
    result = set(changed)
    grew = True
    while grew:
        grew = False
        for module, deps in graph.items():
            if module not in result and deps & result:
                result.add(module)
                grew = True
    return result


def affected_modules(files: list[str], root: Path, global_modules: list[str] | None = None) -> list[str] | None:
    """Modules to check for these changed files. None = everything.

    `global_modules` are modules that influence every other module without a declared dependency
    (e.g. a detekt plugin module): touching one means checking all.
    """
    touched = {m for f in files if (m := module_of(f, root))}
    if touched & set(global_modules or []):
        return None
    graph = dependency_graph(root)
    return sorted(with_dependents(touched, graph))
