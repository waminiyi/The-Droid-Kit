"""Anti-bypass guard: baselines never grow, forced gates and hand-edited tickets are caught, hook + CI entry points."""
import re
import shutil
import subprocess
import unittest

from helpers import REPO, KitRepoTest, clean_env, commit_all, git, write

EXAMPLE = REPO / "docs" / "agentic" / "example-ticket" / "F-001-example-login-form"


def detekt(*ids: str) -> str:
    return "<SmellBaseline><CurrentIssues>" + "".join(f"<ID>{i}</ID>" for i in ids) + "</CurrentIssues></SmellBaseline>"


def lint(*issues: tuple[str, str, str]) -> str:
    body = "".join(f'<issue id="{i}" message="{m}"><location file="{f}"/></issue>' for i, m, f in issues)
    return f'<?xml version="1.0"?><issues format="6">{body}</issues>'


def runnable() -> bool:
    return bool(shutil.which("uv")) or subprocess.run(["python3", "-c", "import yaml"], capture_output=True).returncode == 0


class Baselines(KitRepoTest):
    def setUp(self):
        super().setUp()
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "B:Two.kt$y"))
        write(self.root, "app/lint-baseline.xml", lint(("Rule", "msg", "src/A.kt")))
        self.base = commit_all(self.root, "baselines")

    def out(self, result):
        return result.stdout + result.stderr

    def test_unchanged_baselines_pass(self):
        self.assertEqual(self.guard(base=self.base).returncode, 0)

    def test_new_detekt_entry_is_refused(self):
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "B:Two.kt$y", "C:New.kt$z"))
        result = self.guard(base=self.base)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[baselines] app/detekt-baseline.xml: +1", self.out(result))

    def test_shrinking_a_baseline_is_fine(self):
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x"))
        self.assertEqual(self.guard(base=self.base).returncode, 0)

    def test_new_lint_entry_is_refused_but_a_moved_line_is_not(self):
        write(self.root, "app/lint-baseline.xml", lint(("Rule", "msg", "src/A.kt"), ("Other", "m", "src/B.kt")))
        self.assertEqual(self.guard(base=self.base).returncode, 1)
        write(self.root, "app/lint-baseline.xml", lint(("Rule", "msg", "src/A.kt")))
        self.assertEqual(self.guard(base=self.base).returncode, 0)

    def test_duplicate_of_an_existing_entry_counts_as_growth(self):
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "A:One.kt$x", "B:Two.kt$y"))
        self.assertEqual(self.guard(base=self.base).returncode, 1)

    def test_a_new_module_must_start_with_an_empty_baseline(self):
        write(self.root, "feature/detekt-baseline.xml", detekt("A:One.kt$x"))
        self.assertEqual(self.guard(base=self.base).returncode, 1)
        write(self.root, "feature/detekt-baseline.xml", detekt())
        self.assertEqual(self.guard(base=self.base).returncode, 0)

    def test_human_approval_allows_growth(self):
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "B:Two.kt$y", "C:New.kt$z"))
        write(self.root, ".agents/approvals.yml", "baseline_growth:\n  - {path: app/detekt-baseline.xml, reason: test}\n")
        result = self.guard(base=self.base)
        self.assertEqual(result.returncode, 0)
        self.assertIn("approved", self.out(result))

    def test_ci_mode_fails_without_a_base(self):
        result = self.guard("--ci")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no base commit", self.out(result))

    def test_local_mode_without_a_base_only_warns(self):
        self.assertEqual(self.guard().returncode, 0)

    def test_staged_mode_compares_the_index_with_head(self):
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "B:Two.kt$y", "C:New.kt$z"))
        git(self.root, "add", "app/detekt-baseline.xml")
        self.assertEqual(self.guard("--staged").returncode, 1)

    def test_staged_mode_accepts_the_baselines_of_a_first_commit(self):
        shutil.rmtree(self.root / ".git")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", "-A")
        result = self.guard("--staged")
        self.assertEqual(result.returncode, 0, self.out(result))
        self.assertIn("first commit", self.out(result))

    @unittest.skipUnless(runnable(), "needs PyYAML or uv for ./ag")
    def test_pre_commit_hook_blocks_the_commit_and_no_verify_is_the_documented_escape(self):
        git(self.root, "config", "core.hooksPath", "tools/hooks")
        write(self.root, "app/detekt-baseline.xml", detekt("A:One.kt$x", "B:Two.kt$y", "C:New.kt$z"))
        git(self.root, "add", "-A")
        blocked = subprocess.run(["git", "commit", "-m", "grow"], cwd=self.root, capture_output=True, text=True, env=clean_env())
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("baselines never grow", blocked.stdout + blocked.stderr)
        self.assertEqual(subprocess.run(["git", "commit", "-q", "--no-verify", "-m", "grow"], cwd=self.root,
                                        capture_output=True, env=clean_env()).returncode, 0)
        # ...and the server-side twin still catches it
        self.assertEqual(self.guard("--ci", base=self.base).returncode, 1)


class Tickets(KitRepoTest):
    def setUp(self):
        super().setUp()
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login")
        for name in ("spec.md", "plan.md"):
            shutil.copy(EXAMPLE / name, self.root / "tickets/F-001-login" / name)
        self.base = commit_all(self.root, "ticket")
        self.yml = self.root / "tickets/F-001-login/ticket.yml"

    def messages(self, result):
        return result.stdout + result.stderr

    def test_the_normal_cli_flow_passes(self):
        self.ag_ticket("task", "add", "F-001", "Validator", "--files", "a.kt", "--spec", "FR-001")
        self.ag_ticket("task", "start", "F-001.1")
        self.ag_ticket("task", "done", "F-001.1")
        self.assertEqual(self.guard(base=self.base).returncode, 0, self.guard(base=self.base).stdout)

    def test_a_brand_new_ticket_passes(self):
        self.ag_ticket("ticket", "new", "feature", "Another", "--slug", "another")
        self.assertEqual(self.guard(base=self.base).returncode, 0, self.guard(base=self.base).stdout)

    def test_a_hand_written_new_ticket_is_caught(self):
        folder = self.root / "tickets/F-009-fake"
        write(self.root, "tickets/F-009-fake/ticket.yml", "id: F-009\ntype: feature\ntitle: Fake\nslug: fake\nstatus: done\n")
        write(self.root, "tickets/F-009-fake/spec.md", "# F-009\n")
        self.assertIn("new ticket without a `created` log entry", self.messages(self.guard(base=self.base)))

    def test_a_forced_gate_needs_a_human_approval(self):
        self.ag_ticket("ticket", "new", "feature", "Fresh", "--slug", "fresh")  # spec and plan are still templates
        base = commit_all(self.root, "fresh ticket")
        self.ag_ticket("task", "add", "F-002", "Early", "--force")
        result = self.guard(base=base)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[forced] F-002", self.messages(result))
        write(self.root, ".agents/approvals.yml", "forced:\n  - {id: F-002, reason: test}\n")
        self.assertEqual(self.guard(base=base).returncode, 0)

    def test_hand_edited_ticket_status_is_caught(self):
        self.yml.write_text(self.yml.read_text().replace("status: spec", "status: plan"))
        result = self.guard(base=self.base)
        self.assertEqual(result.returncode, 1)
        self.assertIn("has no `status=plan` log entry", self.messages(result))

    def test_hand_edited_sub_task_status_is_caught(self):
        self.ag_ticket("task", "add", "F-001", "Validator", "--files", "a.kt")
        base = commit_all(self.root, "task")
        self.yml.write_text(re.sub(r"(subtasks:\n- id: F-001.1\n  title: Validator\n  status: )todo", r"\1done", self.yml.read_text()))
        result = self.guard(base=base)
        self.assertEqual(result.returncode, 1)
        self.assertIn("F-001.1: status todo -> done has no `status=done` log entry", self.messages(result))

    def test_sub_task_created_already_done_is_caught(self):
        self.ag_ticket("task", "add", "F-001", "Validator", "--files", "a.kt")
        self.yml.write_text(self.yml.read_text().replace("status: todo", "status: done"))
        self.assertIn("F-001.1: status - -> done", self.messages(self.guard(base=self.base)))

    def test_done_ticket_must_pass_its_done_gate(self):
        self.ag_ticket("task", "add", "F-001", "Validator", "--files", "a.kt")
        base = commit_all(self.root, "task")
        text = self.yml.read_text().replace("status: spec", "status: done")
        self.yml.write_text(text.rstrip("\n") + "\n- 2026-01-01T00:00+00:00 [agent] status=done\n")
        result = self.guard(base=base)
        self.assertEqual(result.returncode, 1)
        self.assertIn("`done` gate fails", self.messages(result))

    def test_closing_a_ticket_through_the_cli_passes(self):
        shutil.rmtree(self.root / "tickets/F-001-login")
        shutil.copytree(EXAMPLE, self.root / "tickets" / EXAMPLE.name)
        # the example is already done; replay its closing against a base where it was open
        text = (self.root / "tickets" / EXAMPLE.name / "ticket.yml").read_text()
        self.assertIn("status: done", text)
        self.assertEqual(self.guard(base=self.base).returncode, 0, self.guard(base=self.base).stdout)


if __name__ == "__main__":
    unittest.main()
