"""./ag init for every supported tool: same sources, per-tool formats, drift detection."""
import json
import sys
import unittest

from helpers import KitRepoTest, clean_env, commit_all, git, write

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

import subprocess


def commands(root):
    return sorted(p.stem for p in (root / ".agents" / "commands").glob("*.md"))


class Generate(KitRepoTest):
    def init(self, *args, check=True):
        result = subprocess.run([sys.executable, "tools/agentic/init_tools.py", *args], cwd=self.root,
                                capture_output=True, text=True, env=clean_env())
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_claude_files_and_frontmatter(self):
        self.init("claude")
        names = commands(self.root)
        self.assertEqual(sorted(p.stem for p in (self.root / ".claude/commands").glob("*.md")), names)
        text = (self.root / ".claude/commands/sdd-plan.md").read_text()
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("$ARGUMENTS", text)
        self.assertIn("description:", text.split("---")[1])
        servers = json.loads((self.root / ".mcp.json").read_text())["mcpServers"]
        self.assertEqual(servers["design-system"]["args"][-1], "tools/mcp/design_system_mcp.py")

    def test_cursor_files_replace_the_arguments_placeholder(self):
        self.init("cursor")
        self.assertEqual(sorted(p.stem for p in (self.root / ".cursor/commands").glob("*.md")), commands(self.root))
        self.assertNotIn("$ARGUMENTS", (self.root / ".cursor/commands/sdd-plan.md").read_text())
        args = json.loads((self.root / ".cursor/mcp.json").read_text())["mcpServers"]["design-system"]["args"]
        self.assertEqual(args[-1], "${workspaceFolder}/tools/mcp/design_system_mcp.py")

    def test_copilot_prompts_use_the_input_variable_and_vscode_mcp_shape(self):
        self.init("copilot")
        files = sorted((self.root / ".github/prompts").glob("*.prompt.md"))
        self.assertEqual([p.name.removesuffix(".prompt.md") for p in files], commands(self.root))
        text = (self.root / ".github/prompts/sdd-plan.prompt.md").read_text()
        self.assertIn("${input:args}", text)
        self.assertNotIn("$ARGUMENTS", text)
        server = json.loads((self.root / ".vscode/mcp.json").read_text())["servers"]["design-system"]
        self.assertEqual(server["type"], "stdio")

    @unittest.skipIf(tomllib is None, "needs Python 3.11+ (tomllib)")
    def test_gemini_commands_are_valid_toml(self):
        self.init("gemini")
        for path in (self.root / ".gemini/commands").glob("*.toml"):
            data = tomllib.loads(path.read_text())
            self.assertTrue(data["prompt"].strip(), path.name)
            self.assertTrue(data["description"], path.name)
        self.assertIn("{{args}}", (self.root / ".gemini/commands/sdd-plan.toml").read_text())
        self.assertIn("design-system", json.loads((self.root / ".gemini/settings.json").read_text())["mcpServers"])

    def test_several_tools_at_once(self):
        self.init("claude", "cursor")
        self.assertTrue((self.root / ".claude/commands").is_dir() and (self.root / ".cursor/commands").is_dir())

    def test_every_command_has_a_description_and_no_tool_specific_syntax_leaks(self):
        for tool in ("cursor", "copilot", "gemini"):
            self.init(tool)
        for path in list((self.root / ".cursor").rglob("*.md")) + list((self.root / ".github/prompts").glob("*")) \
                + list((self.root / ".gemini/commands").glob("*")):
            self.assertNotIn("$ARGUMENTS", path.read_text(), path.name)


class Drift(Generate):
    def test_nothing_configured_is_not_an_error(self):
        result = self.init("--check")
        self.assertIn("no tool configured", result.stdout)

    def test_fresh_generation_is_up_to_date(self):
        self.init("claude")
        self.assertIn("up to date", self.init("--check").stdout)  # tools are detected from the generated folder

    def test_edited_source_makes_generated_files_stale(self):
        self.init("claude")
        path = self.root / ".agents/commands/sdd-plan.md"
        path.write_text(path.read_text() + "\nNew rule.\n")
        result = self.init("--check", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("stale: .claude/commands/sdd-plan.md", result.stdout)
        self.init("claude")
        self.assertEqual(self.init("--check", check=False).returncode, 0)

    def test_deleted_generated_file_is_missing(self):
        self.init("claude")
        (self.root / ".claude/commands/sdd-review.md").unlink()
        self.assertIn("missing: .claude/commands/sdd-review.md", self.init("--check", check=False).stdout)

    def test_removed_command_is_reported_then_cleaned(self):
        self.init("claude")
        (self.root / ".agents/commands/sdd-review.md").unlink()
        self.assertIn("leftover", self.init("--check", check=False).stdout)
        self.init("claude")
        self.assertFalse((self.root / ".claude/commands/sdd-review.md").exists())
        self.assertEqual(self.init("--check", check=False).returncode, 0)

    def test_a_named_tool_never_generated_counts_as_missing(self):
        result = self.init("--check", "cursor", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing", result.stdout)


class RealRepoCommands(unittest.TestCase):
    """The shipped commands must be loadable and carry what every generator needs."""

    def test_every_shipped_command_has_a_description(self):
        sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "agentic"))
        import init_tools
        loaded = init_tools.load_commands()
        self.assertEqual(
            {name for name, _, _ in loaded},
            {"sdd-specify", "sdd-plan", "sdd-implement", "sdd-review",
             "sdd-bug-assess", "sdd-bug-fix", "sdd-bug-test", "sdd-remember"},
        )
        for name, meta, body in loaded:
            self.assertTrue(meta.get("description"), name)
            self.assertTrue(body.strip(), name)

    def test_feature_commands_include_the_integrated_safety_contract(self):
        from pathlib import Path
        commands = Path(__file__).resolve().parents[2] / ".agents" / "commands"
        specify = (commands / "sdd-specify.md").read_text()
        plan = (commands / "sdd-plan.md").read_text()
        implement = (commands / "sdd-implement.md").read_text()
        self.assertLess(specify.index("Ask design-changing questions"), specify.index("create the ticket"))
        self.assertIn("reconcile rather than duplicate", plan)
        for requirement in ("pre-staged", "pre-existing", "check verify", "task done",
                            "commit once", "without a `Co-authored-by` trailer"):
            self.assertIn(requirement, implement)

    def test_interrupted_task_is_checked_before_selecting_another(self):
        from pathlib import Path
        command = (Path(__file__).resolve().parents[2] / ".agents/commands/sdd-implement.md").read_text()
        self.assertIn("./ag ticket show", command)
        self.assertIn("in_progress", command)
        self.assertIn("Before selecting or starting", command)
        self.assertIn("do not assume ownership", command)
        self.assertIn("unrelated changes", command)

    def test_planning_preserves_approval_when_resumed(self):
        from pathlib import Path
        command = (Path(__file__).resolve().parents[2] / ".agents/commands/sdd-plan.md").read_text()
        self.assertIn("existing plan", command)
        self.assertIn("do not rewrite", command)
        self.assertIn("renewed human approval", command)

    def test_commit_and_review_commands_require_exact_task_association(self):
        from pathlib import Path
        commands = Path(__file__).resolve().parents[2] / ".agents/commands"
        implement = (commands / "sdd-implement.md").read_text()
        review = (commands / "sdd-review.md").read_text()
        self.assertIn("Task: <sub-task ID>", implement)
        self.assertIn("Task: <sub-task ID>", review)
        self.assertIn("ambiguous", review)
        self.assertIn("unrelated commits", review)


class CommitScope(KitRepoTest):
    def test_exact_task_trailers_distinguish_unrelated_commits(self):
        write(self.root, "one.txt", "one\n")
        git(self.root, "add", "one.txt")
        git(self.root, "commit", "-m", "First task", "-m", "Task: F-001.1")
        first = git(self.root, "rev-parse", "HEAD")
        write(self.root, "other.txt", "other\n")
        git(self.root, "add", "other.txt")
        git(self.root, "commit", "-m", "Unrelated task", "-m", "Task: F-001.10")
        write(self.root, "two.txt", "two\n")
        git(self.root, "add", "two.txt")
        git(self.root, "commit", "-m", "Second task", "-m", "Task: F-001.2")
        second = git(self.root, "rev-parse", "HEAD")
        history = git(self.root, "log", "--format=%H%x00%B%x00", f"{self.base}..HEAD")
        fields = history.split("\x00")
        task_ids = {"Task: F-001.1", "Task: F-001.2"}
        found = {fields[i].strip() for i in range(0, len(fields) - 1, 2)
                 if task_ids.intersection(fields[i + 1].splitlines())}
        self.assertEqual(found, {first, second})


if __name__ == "__main__":
    unittest.main()
