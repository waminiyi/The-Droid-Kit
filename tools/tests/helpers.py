"""Shared test helpers: throwaway git repositories and a copy of the tooling to run the real CLI against them."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr}")
    return result.stdout.strip()


def init_repo(root: Path) -> Path:
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "core.hooksPath", "/dev/null")
    return root


def commit_all(root: Path, message: str = "wip") -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def write(root: Path, path: str, content: str) -> Path:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def clean_env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AG_")}
    env.update(GIT_ENV)
    env.update(extra)
    return env


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()


class KitRepoTest(TempDirTest):
    """A git repo holding a copy of the kit (tools, templates, config, hooks): `self.ag(...)` runs the real CLI in it."""

    def setUp(self) -> None:
        super().setUp()
        for name in ("tools", ".agents", "ag"):
            source = REPO / name
            target = self.root / name
            if source.is_dir():
                shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "tests"))
            else:
                shutil.copy2(source, target)
        (self.root / "tools" / "tests").mkdir(exist_ok=True)
        write(self.root, "settings.gradle.kts", 'include(":app")\n')
        write(self.root, "app/build.gradle.kts", "// app\n")
        write(self.root, ".gitignore", "__pycache__/\nbuild/\n")
        init_repo(self.root)
        self.base = commit_all(self.root, "init")

    def run_script(self, script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.root / script), *args], cwd=self.root,
                              capture_output=True, text=True, env=env or clean_env())

    def ag_ticket(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        result = self.run_script("tools/tickets/tickets.py", *args)
        if check and result.returncode != 0:
            raise AssertionError(f"tickets {' '.join(args)} failed:\n{result.stdout}{result.stderr}")
        return result

    def set_tickets_config(self, **values) -> None:
        """Override keys of `tickets:` in the scratch repo's .agents/config.yml (e.g. claim_remote="off")."""
        import yaml
        path = self.root / ".agents" / "config.yml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data.setdefault("tickets", {}).update(values)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        commit_all(self.root, "test config")

    def python(self, code: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        """Run a snippet with the scratch repo's tickets modules importable (ROOT = that repo)."""
        prelude = "import sys; sys.path[:0] = ['tools/tickets', 'tools/agentic']\n"
        return subprocess.run([sys.executable, "-c", prelude + code], cwd=cwd or self.root, capture_output=True,
                              text=True, env=clean_env())

    def guard(self, *args: str, base: str | None = None) -> subprocess.CompletedProcess:
        env = clean_env(AG_BASE=base) if base else clean_env()
        return self.run_script("tools/harness/guard.py", *args, env=env)
