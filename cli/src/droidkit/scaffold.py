"""Copy The Droid Kit template into a new folder and rename the project identity. Standard library only.

Pure steps, run in order by `droidkit.cli`: fetch -> copy -> rename -> leftovers.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

DEFAULT_TEMPLATE = "https://github.com/waminiyi/The-Droid-Kit.git"

# Identity of the template, replaced in every generated project.
KIT_PACKAGE = "com.sotopatrick.thedroidkit"
KIT_PASCAL = "TheDroidKit"
KIT_BASELINE_ROOT = "$HOME/AndroidStudioProjects/TheDroidKit/"
LEFTOVER = re.compile(r"sotopatrick|thedroidkit|droid\(kit", re.I)

# Template files that belong to the kit, not to a generated project. ADRs record the kit's own decisions:
# a new project starts with none (`./ag adr new` creates the folder).
EXCLUDE = ("cli/*", "tools/tests/test_droidkit_cli.py", "tickets/*", ".agents/memory/decisions/*")
KEEP = ("tickets/README.md",)

KEYWORDS = {
    # Kotlin hard keywords
    "as", "break", "class", "continue", "do", "else", "false", "for", "fun", "if", "in", "interface", "is", "null",
    "object", "package", "return", "super", "this", "throw", "true", "try", "typealias", "typeof", "val", "var",
    "when", "while",
    # Java keywords (R classes and generated code are Java)
    "abstract", "assert", "boolean", "byte", "case", "catch", "char", "const", "default", "double", "enum", "extends",
    "final", "finally", "float", "goto", "implements", "import", "instanceof", "int", "long", "native", "new",
    "private", "protected", "public", "short", "static", "strictfp", "switch", "synchronized", "throws", "transient",
    "void", "volatile",
}
PACKAGE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


class ScaffoldError(Exception):
    """A problem the user can fix (bad input, unreachable template, non-empty folder)."""


@dataclass(frozen=True)
class Identity:
    name: str       # "My App": app_name, rootProject.name, project.md
    package: str    # "com.acme.myapp"

    @property
    def pascal(self) -> str:
        """"My App" -> "MyApp": theme names (Theme.MyApp, MyAppTheme)."""
        words = re.findall(r"[A-Za-z0-9]+", self.name)
        text = "".join(w[:1].upper() + w[1:] for w in words) or "App"
        return text if text[0].isalpha() else "App" + text


# ------------------------------------------------------------------ input

def default_name(folder: Path) -> str:
    """"my-cool_app" -> "My Cool App"."""
    words = re.findall(r"[A-Za-z0-9]+", folder.name)
    return " ".join(w[:1].upper() + w[1:] for w in words) or "My App"


def default_package(name: str) -> str:
    """"My Cool App" -> "com.example.mycoolapp"."""
    segment = re.sub(r"[^a-z0-9]", "", name.lower())
    if not segment or not segment[0].isalpha():
        segment = "app" + segment
    return f"com.example.{segment}"


def validate_name(name: str) -> str | None:
    if not name.strip():
        return "the app name is empty"
    if re.search(r'["\\$`<>&\n]', name):
        return 'the app name must not contain " \\ $ ` < > & or a line break'
    return None


def validate_package(package: str) -> str | None:
    if not PACKAGE.match(package):
        return f"'{package}' is not a package name: lowercase segments separated by dots, e.g. com.acme.myapp"
    bad = [s for s in package.split(".") if s in KEYWORDS]
    if bad:
        return f"'{package}' uses a Kotlin/Java keyword as a segment: {', '.join(bad)}"
    return None


def check_destination(dest: Path) -> None:
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise ScaffoldError(f"{dest} already exists and is not empty: droidkit only creates new projects")


# ------------------------------------------------------------------ fetch + copy

def _git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise ScaffoldError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def fetch_template(template: str, ref: str | None, workdir: Path) -> Path:
    """A local folder without `ref` is used as is (its working tree); anything else is cloned into `workdir`."""
    local = Path(template).expanduser()
    if local.is_dir() and not ref:
        if not (local / "ag").is_file():
            raise ScaffoldError(f"{local} does not look like The Droid Kit (no ./ag)")
        return local.resolve()
    source = local.resolve().as_uri() if local.is_dir() else template
    target = workdir / "template"
    _git("clone", "--quiet", "--depth", "1", *(["--branch", ref] if ref else []), source, str(target))
    return target


def template_files(template: Path) -> list[str]:
    """Files tracked by git in the template, minus the kit-only ones."""
    files = [f for f in _git("ls-files", "-z", cwd=template).split("\0") if f]
    return [f for f in files
            if (f in KEEP or not any(fnmatch(f, pattern) for pattern in EXCLUDE)) and (template / f).is_file()]


def copy_files(template: Path, files: list[str], dest: Path) -> None:
    for name in files:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(template / name, target)  # keeps the executable bit (ag, gradlew, hooks)


# ------------------------------------------------------------------ rename

def _read_text(path: Path) -> str | None:
    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _baseline_root(dest: Path) -> str:
    """How lint writes the project root in its baselines: under $HOME when possible."""
    home = Path.home().resolve()
    root = dest.resolve()
    return f"$HOME/{root.relative_to(home).as_posix()}/" if root.is_relative_to(home) else f"{root.as_posix()}/"


def _android_string(text: str) -> str:
    return text.replace("'", "\\'")


def _readme(identity: Identity) -> str:
    return (f"# {identity.name}\n\n"
            f"Android Jetpack Compose app (`{identity.package}`), created from The Droid Kit.\n\n"
            "Coding agents start at `AGENTS.md`. How the agentic tooling works: `docs/agentic/README.md`.\n\n"
            "```bash\n./ag doctor          # health of this clone\n./ag check verify    # quality gate\n```\n")


def rewrite(text: str, identity: Identity, rel: str, baseline_root: str) -> str:
    """All identity replacements for one file. Order matters: the most specific patterns first."""
    if rel.endswith("lint-baseline.xml"):
        text = text.replace(KIT_BASELINE_ROOT, baseline_root)
    text = text.replace(KIT_PACKAGE.replace(".", "/"), identity.package.replace(".", "/"))
    text = text.replace(KIT_PACKAGE, identity.package)
    text = text.replace(KIT_PASCAL, identity.pascal)
    if rel == "settings.gradle.kts":
        text = re.sub(r'^rootProject\.name\s*=\s*".*"$', f'rootProject.name = "{identity.name}"', text, flags=re.M)
    elif rel.endswith("res/values/strings.xml"):
        text = re.sub(r'(<string name="app_name">)[^<]*(</string>)',
                      lambda m: m.group(1) + _android_string(identity.name) + m.group(2), text)
    elif rel == ".agents/memory/project.md":
        text = re.sub(r"^- App: .*$", f"- App: {identity.name} — Android Jetpack Compose app built with The Droid Kit "
                      "(the `:app` module is still the Android Studio template: no product feature yet).",
                      text, flags=re.M)
    return text


def rename_contents(dest: Path, files: list[str], identity: Identity) -> list[str]:
    """Rewrite every text file; returns the files changed."""
    changed = []
    baseline_root = _baseline_root(dest)
    for rel in files:
        path = dest / rel
        if rel == "Readme.md":
            path.write_text(_readme(identity), encoding="utf-8")
            changed.append(rel)
            continue
        text = _read_text(path)
        if text is None:
            continue
        new = rewrite(text, identity, rel, baseline_root)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed.append(rel)
    return changed


def _prune_empty(start: Path, stop: Path) -> None:
    current = start
    while current != stop and current.is_dir() and not any(current.iterdir()):
        current.rmdir()
        current = current.parent


def move_package_dirs(dest: Path, package: str) -> list[str]:
    """Move every `<src set>/{java,kotlin}/com/sotopatrick/thedroidkit` to the new package path."""
    old_parts = KIT_PACKAGE.split(".")
    moved = []
    if package == KIT_PACKAGE:
        return moved
    for old in sorted(p for p in dest.rglob(old_parts[-1]) if p.is_dir()):
        if len(old.parents) < len(old_parts):
            continue
        lang = old.parents[len(old_parts) - 1]
        if old.relative_to(lang).parts != tuple(old_parts) or lang.name not in ("java", "kotlin"):
            continue
        # Through a temporary folder: the new package may live inside the old one (com.sotopatrick.thedroidkit.x).
        parking = lang / ".droidkit-move"
        shutil.move(str(old), str(parking))
        _prune_empty(old.parent, lang)
        target = lang.joinpath(*package.split("."))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(parking), str(target))
        moved.append(f"{old.relative_to(dest).as_posix()} -> {target.relative_to(dest).as_posix()}")
    return moved


def leftovers(dest: Path) -> list[str]:
    """`path:line: text` for every remaining mention of the template's identity."""
    found = []
    for path in sorted(p for p in dest.rglob("*") if p.is_file() and ".git" not in p.relative_to(dest).parts):
        text = _read_text(path)
        if text is None:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if LEFTOVER.search(line):
                found.append(f"{path.relative_to(dest).as_posix()}:{number}: {line.strip()[:120]}")
    return found


def find_android_sdk(env: dict[str, str] | None = None, home: Path | None = None) -> Path | None:
    """ANDROID_HOME / ANDROID_SDK_ROOT, else the default install folder of Android Studio."""
    env = dict(os.environ) if env is None else env
    home = home or Path.home()
    candidates = [env.get("ANDROID_HOME"), env.get("ANDROID_SDK_ROOT"), str(home / "Library/Android/sdk"),
                  str(home / "Android/Sdk"), str(Path(env.get("LOCALAPPDATA", home)) / "Android/Sdk")]
    return next((Path(c) for c in candidates if c and Path(c).is_dir()), None)


def write_local_properties(dest: Path, sdk: Path | None) -> bool:
    """Gradle needs sdk.dir and local.properties is git-ignored, so a fresh project has none. False if no SDK."""
    target = dest / "local.properties"
    if target.exists():
        return True
    if sdk is None:
        return False
    value = str(sdk).replace("\\", "\\\\").replace(":", "\\:")  # .properties escaping, as Android Studio writes it
    target.write_text(f"sdk.dir={value}\n", encoding="utf-8")
    return True


def scaffold(template: str, ref: str | None, dest: Path, identity: Identity) -> dict[str, list[str]]:
    """Fetch, copy and rename. Returns what was done, for the report."""
    check_destination(dest)
    with tempfile.TemporaryDirectory(prefix="droidkit-") as tmp:
        source = fetch_template(template, ref, Path(tmp))
        files = template_files(source)
        dest.mkdir(parents=True, exist_ok=True)
        copy_files(source, files, dest)
    changed = rename_contents(dest, files, identity)
    moved = move_package_dirs(dest, identity.package)
    return {"files": files, "changed": changed, "moved": moved, "leftovers": leftovers(dest)}

