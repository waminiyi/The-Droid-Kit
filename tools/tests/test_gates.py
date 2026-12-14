"""Gates read YAML front matter keys, never headings or wording (tools/tickets/gates.py)."""
import shutil
import unittest

import yaml

from helpers import REPO, KitRepoTest, commit_all, write

EXAMPLE = REPO / "docs" / "agentic" / "example-ticket" / "F-001-example-login-form"


class GateContract(KitRepoTest):
    def feature(self) -> str:
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login")
        return "tickets/F-001-login"

    def gate(self, step: str, ticket: str = "F-001"):
        return self.ag_ticket("gate", step, ticket, check=False)

    def set_gates_config(self, **values) -> None:
        path = self.root / ".agents" / "config.yml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["gates"] = values
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    # -- free wording ------------------------------------------------------------------------------------------
    def test_spec_and_plan_pass_with_renamed_and_deleted_headings_in_another_language(self):
        folder = self.feature()
        write(self.root, f"{folder}/spec.md",
              "---\nstatus: clarified\n---\n# Connexion\n\n## Exigences\n- FR-001 : le formulaire valide l'e-mail\n")
        write(self.root, f"{folder}/plan.md", "---\nstatus: draft\n---\n# Plan\nUn ViewModel, un écran, un dépôt.\n")
        self.assertEqual(self.gate("plan").returncode, 0)
        self.assertEqual(self.gate("tasks").returncode, 0)

    def test_untouched_template_plan_is_blocked_but_partially_filled_one_passes(self):
        folder = self.feature()
        shutil.copy(self.root / ".agents/templates/spec.md", self.root / folder / "spec.md")
        write(self.root, f"{folder}/spec.md", "---\nstatus: clarified\n---\nFR-001 the form validates the email\n")
        shutil.copy(self.root / ".agents/templates/plan.md", self.root / folder / "plan.md")
        blocked = self.gate("tasks")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("plan.md", blocked.stdout + blocked.stderr)
        import re
        plan = (self.root / folder / "plan.md").read_text()
        total = len(re.findall(r"<[^<>\n]+>", plan))
        filled = re.sub(r"<[^<>\n]+>", "done", plan, count=total // 2 + 1)
        write(self.root, f"{folder}/plan.md", filled)
        # more than half of the placeholders replaced: the plan was worked on, whatever it says
        self.assertEqual(self.gate("tasks").returncode, 0)

    def test_spec_without_requirements_or_with_open_questions_is_blocked(self):
        folder = self.feature()
        write(self.root, f"{folder}/spec.md", "---\nstatus: draft\n---\nJust some prose, no requirement.\n")
        self.assertNotEqual(self.gate("plan").returncode, 0)
        write(self.root, f"{folder}/spec.md", "---\nstatus: draft\n---\nFR-001 x [NEEDS CLARIFICATION] which provider?\n")
        result = self.gate("plan")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("/sdd-specify F-001", result.stdout)

    # -- configurable values ---------------------------------------------------------------------------------------
    def test_values_can_be_written_in_another_language(self):
        folder = self.feature()
        write(self.root, f"{folder}/spec.md", "---\nstatus: clarifié\n---\nFR-001 x\n")
        write(self.root, f"{folder}/plan.md", "---\nstatus: approuvé\n---\nUn plan réel et rempli.\n")
        self.set_tickets_config(require_plan_approval=True)
        self.assertNotEqual(self.gate("tasks").returncode, 0)  # "approuvé" is not "approved" yet
        self.set_gates_config(values={"approved": "approuvé"})
        self.assertEqual(self.gate("tasks").returncode, 0)

    def test_plan_approval_is_required_only_when_configured(self):
        folder = self.feature()
        write(self.root, f"{folder}/spec.md", "---\nstatus: clarified\n---\nFR-001 x\n")
        write(self.root, f"{folder}/plan.md", "---\nstatus: draft\n---\nA real plan with content.\n")
        self.assertEqual(self.gate("tasks").returncode, 0)
        self.set_tickets_config(require_plan_approval=True)
        self.assertNotEqual(self.gate("tasks").returncode, 0)

    def test_approval_gate_allows_resume_and_blocks_revised_draft(self):
        folder = self.feature()
        write(self.root, f"{folder}/spec.md", "---\nstatus: clarified\n---\nFR-001 x\n")
        plan = f"{folder}/plan.md"
        write(self.root, plan, "---\nstatus: draft\n---\nInitial plan.\n")
        self.set_tickets_config(require_plan_approval=True)
        self.assertNotEqual(self.gate("tasks").returncode, 0)
        write(self.root, plan, "---\nstatus: approved\n---\nInitial plan.\n")
        self.assertEqual(self.gate("tasks").returncode, 0)
        self.ag_ticket("task", "add", "F-001", "First", "--files", "a.kt")
        write(self.root, plan, "---\nstatus: draft\n---\nRevised plan.\n")
        self.assertNotEqual(self.gate("tasks").returncode, 0)
        write(self.root, plan, "---\nstatus: approved\n---\nRevised plan.\n")
        self.assertEqual(self.gate("tasks").returncode, 0)

    # -- errors ----------------------------------------------------------------------------------------------------
    def test_invalid_front_matter_names_the_file(self):
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login", "--doc", "idea")
        write(self.root, "tickets/F-001-login/idea.md", "---\nverdict: [unclosed\n---\nText\n")
        result = self.gate("specify")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("idea.md", result.stdout + result.stderr)

    # -- idea / review / bug ------------------------------------------------------------------------------------------
    def test_idea_verdict_controls_specify(self):
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login", "--doc", "idea")
        idea = self.root / "tickets/F-001-login/idea.md"
        self.assertNotEqual(self.gate("specify").returncode, 0)  # verdict: pending
        for verdict, ok in (("no-go", False), ("go", True), ("go-with-conditions", True)):
            write(self.root, "tickets/F-001-login/idea.md", f"---\nverdict: {verdict}\n---\nWhatever text.\n")
            self.assertEqual(self.gate("specify").returncode == 0, ok, verdict)
        self.assertTrue(idea.exists())

    def test_existing_idea_requires_a_human_decision(self):
        self.ag_ticket("ticket", "new", "feature", "Login", "--slug", "login", "--doc", "idea")
        result = self.gate("specify")
        self.assertIn("ask the human", result.stdout)
        self.assertNotIn("/sdd-idea", result.stdout)

    def test_missing_tasks_directs_features_to_plan(self):
        folder = self.feature()
        write(self.root, f"{folder}/plan.md", "---\nstatus: draft\n---\nA completed plan.\n")
        result = self.gate("implement")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("/sdd-plan F-001", result.stdout)

    def test_review_verdict_controls_done(self):
        shutil.copytree(EXAMPLE, self.root / "tickets" / EXAMPLE.name)
        review = self.root / "tickets" / EXAMPLE.name / "review.md"
        review.write_text("---\nverdict: changes-requested\n---\n# Review\n", encoding="utf-8")
        self.assertNotEqual(self.gate("done").returncode, 0)
        review.write_text("---\nverdict: approve\n---\nfree text\n", encoding="utf-8")
        self.assertEqual(self.gate("done").returncode, 0)

    def bug(self, front: str) -> None:
        self.ag_ticket("ticket", "new", "bug", "Crash", "--slug", "crash")
        write(self.root, "tickets/B-001-crash/bug.md", f"---\n{front}---\n# Crash\nAny wording.\n")

    def test_bug_fix_needs_confirmed_verdict_and_a_fix_scope(self):
        self.bug("verdict: to-assess\nfix_scope: []\n")
        self.assertNotEqual(self.gate("bug-fix", "B-001").returncode, 0)
        self.bug_front("verdict: confirmed\nfix_scope: []\n")
        self.assertNotEqual(self.gate("bug-fix", "B-001").returncode, 0)
        self.bug_front("verdict: confirmed\nfix_scope: [app/src/A.kt]\n")
        self.assertEqual(self.gate("bug-fix", "B-001").returncode, 0)

    def bug_front(self, front: str) -> None:
        write(self.root, "tickets/B-001-crash/bug.md", f"---\n{front}---\n# Crash\n")

    def test_sub_task_files_are_limited_to_fix_scope(self):
        self.bug("verdict: confirmed\nfix_scope: [app/src/A.kt]\n")
        write(self.root, "tickets/B-001-crash/plan.md", "---\nstatus: approved\n---\nA real plan with content.\n")
        outside = self.ag_ticket("task", "add", "B-001", "x", "--files", "app/src/Other.kt", check=False)
        self.assertNotEqual(outside.returncode, 0)
        self.assertIn("fix_scope", outside.stdout + outside.stderr)
        self.assertEqual(self.ag_ticket("task", "add", "B-001", "x", "--files", "app/src/A.kt").returncode, 0)

    def test_bug_done_needs_resolution_resolved(self):
        self.bug("verdict: confirmed\nfix_scope: [app/src/A.kt]\nresolution: pending\n")
        self.assertNotEqual(self.gate("done", "B-001").returncode, 0)
        self.bug_front("verdict: confirmed\nfix_scope: [app/src/A.kt]\nresolution: resolved\n")
        refused = self.gate("done", "B-001")
        self.assertNotIn("resolution", refused.stdout + refused.stderr)

    # -- shipped files ---------------------------------------------------------------------------------------------
    def test_shipped_templates_carry_the_keys_the_gates_read(self):
        keys = {"idea": {"verdict"}, "spec": {"status"}, "plan": {"status"}, "review": {"verdict"},
                "bug": {"verdict", "fix_scope", "resolution"}}
        for name, expected in keys.items():
            text = (REPO / ".agents/templates" / f"{name}.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), name)
            front = yaml.safe_load(text.split("---\n")[1])
            self.assertTrue(expected <= set(front), f"{name} template lacks {expected - set(front)}")


if __name__ == "__main__":
    unittest.main()
