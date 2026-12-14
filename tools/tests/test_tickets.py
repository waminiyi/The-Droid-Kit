"""Ticket CLI + gates, end to end through the real `./ag` code in a scratch repo."""
import shutil
import unittest

from helpers import REPO, KitRepoTest, commit_all, git, write

EXAMPLE = REPO / "docs" / "agentic" / "example-ticket" / "F-001-example-login-form"


class TicketFlow(KitRepoTest):
    def ready_ticket(self, title="Login") -> str:
        """A feature whose spec and plan are filled (taken from the worked example), so sub-tasks can be added."""
        self.ag_ticket("ticket", "new", "feature", title, "--slug", "login")
        folder = self.root / "tickets" / "F-001-login"
        for name in ("spec.md", "plan.md"):
            shutil.copy(EXAMPLE / name, folder / name)
        return "F-001"

    def test_ids_are_sequential_and_validate(self):
        self.ag_ticket("ticket", "new", "feature", "First", "--slug", "first")
        second = self.ag_ticket("ticket", "new", "bug", "Crash", "--slug", "crash")
        self.assertIn("B-001", second.stdout)
        self.assertEqual(self.ag_ticket("ticket", "validate").returncode, 0)

    def test_task_add_is_blocked_until_spec_and_plan_exist(self):
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login")
        blocked = self.ag_ticket("task", "add", "F-001", "x", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("blocked", blocked.stdout + blocked.stderr)
        self.assertNotIn("subtasks", (self.root / "tickets/F-001-login/ticket.yml").read_text())

    def test_force_bypasses_the_gate_and_leaves_a_trace(self):
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login")
        self.ag_ticket("task", "add", "F-001", "x", "--force")
        self.assertIn("FORCED", (self.root / "tickets/F-001-login/ticket.yml").read_text())

    def test_gates_open_once_prerequisites_exist(self):
        ticket = self.ready_ticket()
        self.assertEqual(self.ag_ticket("gate", "tasks", ticket).returncode, 0)
        self.ag_ticket("task", "add", ticket, "Validator", "--files", "feature/login/Validator.kt", "--spec", "FR-001")
        self.assertEqual(self.ag_ticket("gate", "implement", "F-001.1").returncode, 0)

    def test_sub_task_dependencies_block_start(self):
        ticket = self.ready_ticket()
        self.ag_ticket("task", "add", ticket, "A", "--files", "a.kt")
        self.ag_ticket("task", "add", ticket, "B", "--files", "b.kt", "--deps", "1")
        blocked = self.ag_ticket("task", "start", "F-001.2", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.ag_ticket("task", "start", "F-001.1")
        self.ag_ticket("task", "done", "F-001.1")
        self.assertEqual(self.ag_ticket("task", "start", "F-001.2").returncode, 0)

    def test_interrupted_task_is_visible_before_another_ready_task(self):
        ticket = self.ready_ticket()
        self.ag_ticket("task", "add", ticket, "Interrupted", "--files", "a.kt")
        self.ag_ticket("task", "add", ticket, "Independent", "--files", "b.kt")
        self.ag_ticket("task", "start", "F-001.1")
        write(self.root, "unrelated.txt", "untouched user work\n")
        before = git(self.root, "status", "--porcelain")
        shown = self.ag_ticket("ticket", "show", ticket).stdout
        self.assertIn("F-001.1", shown)
        self.assertIn("in_progress", shown)
        self.assertIn("F-001.2", self.ag_ticket("task", "next", "--ticket", ticket).stdout)
        self.assertEqual(git(self.root, "status", "--porcelain"), before)
        self.assertEqual((self.root / "unrelated.txt").read_text(), "untouched user work\n")

    def test_ticket_cannot_be_done_without_review(self):
        ticket = self.ready_ticket()
        self.ag_ticket("task", "add", ticket, "A", "--files", "a.kt")
        self.ag_ticket("task", "start", "F-001.1")
        self.ag_ticket("task", "done", "F-001.1")
        refused = self.ag_ticket("ticket", "done", ticket, check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("review.md", refused.stdout + refused.stderr)

    def test_ui_task_must_declare_and_use_design_system_components(self):
        ticket = self.ready_ticket()
        ui = "feature/login/ui/LoginScreen.kt"
        self.ag_ticket("task", "add", ticket, "Screen", "--files", ui)
        self.ag_ticket("task", "start", "F-001.1")
        undeclared = self.ag_ticket("task", "done", "F-001.1", check=False)
        self.assertIn("declares no Ds component", undeclared.stdout + undeclared.stderr)

        self.ag_ticket("task", "set", "F-001.1", "ds=DsButton")
        write(self.root, ui, "fun LoginScreen() { Text(\"hi\") }\n")
        unused = self.ag_ticket("task", "done", "F-001.1", check=False)
        self.assertIn("declared but not used", unused.stdout + unused.stderr)

        self.ag_ticket("task", "set", "F-001.1", "ds=DsNotInCatalog")
        unknown = self.ag_ticket("task", "done", "F-001.1", check=False)
        self.assertIn("not in the design-system catalog", unknown.stdout + unknown.stderr)

        self.ag_ticket("task", "set", "F-001.1", "ds=DsButton")
        write(self.root, ui, "fun LoginScreen() { DsButton(text = \"Go\", onClick = {}) }\n")
        self.assertEqual(self.ag_ticket("task", "done", "F-001.1").returncode, 0)

    def test_worked_example_stays_valid(self):
        """docs/agentic/example-ticket is documentation that must not rot: it has to pass the same gates."""
        shutil.copytree(EXAMPLE, self.root / "tickets" / EXAMPLE.name)
        self.assertEqual(self.ag_ticket("ticket", "validate").returncode, 0)
        self.assertEqual(self.ag_ticket("gate", "done", "F-001").returncode, 0)

    def test_hand_deleted_review_is_noticed_by_the_done_gate(self):
        shutil.copytree(EXAMPLE, self.root / "tickets" / EXAMPLE.name)
        (self.root / "tickets" / EXAMPLE.name / "review.md").unlink()
        self.assertNotEqual(self.ag_ticket("gate", "done", "F-001", check=False).returncode, 0)


if __name__ == "__main__":
    unittest.main()
