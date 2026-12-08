"""Doc/tooling consistency: each rule on synthetic docs, and the real repository must be clean."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import REPO, KitRepoTest, clean_env, write

sys.path.insert(0, str(REPO / "tools" / "agentic"))


FILES = {"AGENTS_md": "AGENTS.md", "CLAUDE_md": "CLAUDE.md",
         "constitution": ".agents/memory/constitution.md"}


class Rules(KitRepoTest):
    def setUp(self):
        super().setUp()
        # the real memory files and commands quote files this scratch repo lacks: start from a blank slate
        shutil.rmtree(self.root / ".agents" / "memory")
        shutil.rmtree(self.root / ".agents" / "commands")
        shutil.rmtree(self.root / ".agents" / "templates")
        write(self.root, ".agents/commands/sdd-plan.md", "---\ndescription: x\n---\nPlan.\n")
    def check(self, **files):
        for name, text in files.items():
            write(self.root, FILES.get(name, name), text)
        result = subprocess.run([sys.executable, "tools/agentic/doccheck.py"], cwd=self.root, capture_output=True,
                                text=True, env=clean_env())
        return result.returncode, result.stdout + result.stderr

    def test_clean_docs_pass(self):
        code, out = self.check(AGENTS_md="Run `./ag check fast`, `./ag ticket list` and `/sdd-plan`. See `tools/harness/check.py`.\n")
        self.assertEqual((code, out.strip()), (0, "docs: consistent with the tooling"))

    def test_unknown_ag_command(self):
        code, out = self.check(AGENTS_md="Run `./ag frobnicate`.\n")
        self.assertEqual(code, 1)
        self.assertIn("`./ag frobnicate` is not a command", out)

    def test_unknown_ticket_subcommand_but_known_loop_registered_ones_pass(self):
        code, out = self.check(AGENTS_md="`./ag ticket nope` and `./ag task start F-001.1` and `./ag task done F-001.1`\n")
        self.assertIn("`./ag ticket nope`", out)
        self.assertNotIn("task start", out)

    def test_unknown_profile(self):
        code, out = self.check(AGENTS_md="Use `./ag check turbo` before done, or `./ag check fast|verify`.\n")
        self.assertIn("`./ag check turbo` is not a profile", out)
        self.assertEqual(out.count("is not a profile"), 1)

    def test_unknown_slash_command(self):
        code, out = self.check(AGENTS_md="Start with `/sdd-plan`, never `/sdd-nothing`.\n")
        self.assertIn("`/sdd-nothing` has no source", out)
        self.assertNotIn("/sdd-plan` has no source", out)

    def test_missing_path_but_generated_and_pattern_paths_are_fine(self):
        code, out = self.check(AGENTS_md="See `tools/nope.py`, `.claude/commands/x.md`, `build/agentic/last-run.log`, "
                                         "`tickets/<ID>-<slug>/ticket.yml`, `app/src/<module>/A.kt` and `tools/harness/check.py:12`.\n")
        self.assertIn("`tools/nope.py` does not exist", out)
        self.assertEqual(out.count("does not exist"), 1)

    def test_long_line_repeated_across_always_on_docs(self):
        line = "- Write the thing the same way everywhere or the two copies will disagree sooner or later.\n"
        code, out = self.check(AGENTS_md=line, CLAUDE_md=line)
        self.assertEqual(code, 1)
        self.assertIn("repeats AGENTS.md", out)

    def test_short_lines_and_code_blocks_may_repeat(self):
        block = "```bash\n./ag check verify   # one long command line that is deliberately repeated in two documents here\n```\nShort.\n"
        code, out = self.check(AGENTS_md=block, CLAUDE_md=block)
        self.assertEqual(code, 0, out)

    def test_threshold_owned_by_detekt_is_not_restated(self):
        write(self.root, "config/detekt/detekt.yml", "complexity:\n  LongMethod:\n    threshold: 40\n")
        code, out = self.check(constitution="- Functions stay under 40 lines.\n")
        self.assertIn("restates a detekt threshold", out)


class RealRepository(unittest.TestCase):
    def test_docs_agree_with_the_tooling(self):
        import doccheck
        self.assertEqual(doccheck.run(), [])


if __name__ == "__main__":
    unittest.main()
