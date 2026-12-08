"""Ticket ids: no duplicates across worktrees, branches and machines; one lock for every worktree; export and audit."""
import json
import re
import subprocess
import sys
import unittest

from helpers import KitRepoTest, clean_env, commit_all, git, write


def new(test, root, title="Thing", kind="feature", slug=None):
    args = ["tools/tickets/tickets.py", "ticket", "new", kind, title] + (["--slug", slug] if slug else [])
    result = subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True, env=clean_env())
    test.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    return re.search(r"([FB]-\d+) created", result.stdout).group(1)


class LocalScan(KitRepoTest):
    def setUp(self):
        super().setUp()
        self.set_tickets_config(claim_remote="off")

    def test_ids_continue_from_the_highest_number(self):
        self.assertEqual(new(self, self.root, "One", slug="one"), "F-001")
        self.assertEqual(new(self, self.root, "Two", slug="two"), "F-002")

    def test_features_and_bugs_count_separately(self):
        new(self, self.root, "One", slug="one")
        self.assertEqual(new(self, self.root, "Crash", kind="bug", slug="crash"), "B-001")

    def test_another_worktree_with_an_uncommitted_ticket_is_seen(self):
        other = self.root.parent / (self.root.name + "-wt")
        git(self.root, "worktree", "add", "-q", "-b", "side", str(other))
        self.addCleanup(lambda: subprocess.run(["git", "worktree", "remove", "--force", str(other)], cwd=self.root))
        self.assertEqual(new(self, self.root, "Main", slug="main-work"), "F-001")
        self.assertEqual(new(self, other, "Side", slug="side-work"), "F-002")

    def test_a_ticket_committed_on_another_branch_is_seen(self):
        git(self.root, "checkout", "-q", "-b", "feature-a")
        self.assertEqual(new(self, self.root, "A", slug="a"), "F-001")
        commit_all(self.root, "ticket on branch a")
        git(self.root, "checkout", "-q", "main")
        self.assertFalse((self.root / "tickets").exists() and any((self.root / "tickets").glob("F-*")))
        self.assertEqual(new(self, self.root, "B", slug="b"), "F-002")

    def test_worktrees_share_one_lock_file(self):
        other = self.root.parent / (self.root.name + "-wt2")
        git(self.root, "worktree", "add", "-q", "-b", "side2", str(other))
        self.addCleanup(lambda: subprocess.run(["git", "worktree", "remove", "--force", str(other)], cwd=self.root))
        a = self.python("import ids; print(ids.lock_path())").stdout.strip()
        b = self.python("import ids; print(ids.lock_path())", cwd=other).stdout.strip()
        self.assertEqual(a, b)
        self.assertTrue(a.endswith("ag-tickets.lock"))


class Lock(KitRepoTest):
    def setUp(self):
        super().setUp()
        self.set_tickets_config(claim_remote="off", lock_timeout=1)
        self.lock = self.root / ".git" / "ag-tickets.lock"

    def test_a_lock_of_a_dead_process_is_stolen(self):
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        self.lock.write_text(str(dead.pid))
        self.assertEqual(new(self, self.root, "One", slug="one"), "F-001")
        self.assertFalse(self.lock.exists())

    def test_a_lock_of_a_live_process_blocks(self):
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(lambda: (sleeper.kill(), sleeper.wait()))
        self.lock.write_text(str(sleeper.pid))
        result = subprocess.run([sys.executable, "tools/tickets/tickets.py", "ticket", "new", "feature", "X"],
                                cwd=self.root, capture_output=True, text=True, env=clean_env())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("locked by another process", result.stdout + result.stderr)


class RemoteClaims(KitRepoTest):
    """Two clones of one remote: the second sees the first one's claim although nothing but the claim was pushed."""

    def setUp(self):
        super().setUp()
        self.remote = self.root.parent / (self.root.name + "-remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        git(self.root, "remote", "add", "origin", str(self.remote))
        git(self.root, "push", "-q", "origin", "main")
        self.clone = self.root.parent / (self.root.name + "-clone")
        subprocess.run(["git", "clone", "-q", str(self.remote), str(self.clone)], check=True, env=clean_env())
        for repo in (self.clone,):
            git(repo, "config", "commit.gpgsign", "false")

    def test_the_second_clone_skips_a_number_claimed_but_never_pushed(self):
        self.assertEqual(new(self, self.root, "First", slug="first"), "F-001")
        self.assertEqual(new(self, self.clone, "Second", slug="second"), "F-002")
        self.assertEqual(new(self, self.root, "Third", slug="third"), "F-003")
        refs = subprocess.run(["git", "ls-remote", "--refs", str(self.remote), "refs/ag/ids/*"], capture_output=True, text=True).stdout
        self.assertEqual(len(refs.splitlines()), 3)

    def test_the_claim_is_recorded_in_the_ticket_log(self):
        new(self, self.root, "First", slug="first")
        self.assertIn("id claimed on origin", (self.root / "tickets/F-001-first/ticket.yml").read_text())

    def test_claiming_an_existing_id_is_rejected_atomically(self):
        out = self.python("import ids; print(ids.claim('F-009', 'a')[0]); print(ids.claim('F-009', 'b')[0])").stdout.split()
        self.assertEqual(out, ["claimed", "taken"])

    def test_claims_command_lists_unpushed_tickets(self):
        new(self, self.root, "First", slug="first")
        listing = subprocess.run([sys.executable, "tools/tickets/tickets.py", "ticket", "claims"], cwd=self.clone,
                                 capture_output=True, text=True, env=clean_env()).stdout
        self.assertIn("F-001", listing)
        self.assertIn("first", listing)
        self.assertIn("not in this checkout", listing)

    def test_claims_never_publish_local_work(self):
        write(self.root, "secret.txt", "unpushed")
        commit_all(self.root, "unpushed local commit")
        new(self, self.root, "First", slug="first")
        shown = subprocess.run(["git", "--git-dir", str(self.remote), "log", "--all", "--format=%s"], capture_output=True, text=True).stdout
        self.assertNotIn("unpushed local commit", shown)

    def test_unreachable_remote_degrades_with_a_note_in_best_effort_mode(self):
        git(self.root, "remote", "set-url", "origin", str(self.root.parent / "does-not-exist.git"))
        self.assertEqual(new(self, self.root, "First", slug="first"), "F-001")
        self.assertIn("id not claimed", (self.root / "tickets/F-001-first/ticket.yml").read_text())

    def test_unreachable_remote_is_refused_in_required_mode(self):
        self.set_tickets_config(claim_remote="required")
        git(self.root, "remote", "set-url", "origin", str(self.root.parent / "does-not-exist.git"))
        result = subprocess.run([sys.executable, "tools/tickets/tickets.py", "ticket", "new", "feature", "X"],
                                cwd=self.root, capture_output=True, text=True, env=clean_env())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot reach", result.stdout + result.stderr)
        self.assertFalse(any((self.root / "tickets").glob("F-*")) if (self.root / "tickets").exists() else False)


class ExportAndAudit(KitRepoTest):
    def setUp(self):
        super().setUp()
        self.set_tickets_config(claim_remote="off")

    def test_export_json_is_a_stable_structure(self):
        new(self, self.root, "Login", slug="login")
        self.ag_ticket("task", "add", "F-001", "x", "--force")
        data = json.loads(self.ag_ticket("ticket", "export").stdout)
        self.assertEqual(data[0]["id"], "F-001")
        self.assertEqual(data[0]["subtasks"][0]["id"], "F-001.1")
        self.assertEqual(data[0]["progress"], {"done": 0, "total": 1})

    def test_export_markdown_and_open_filter(self):
        new(self, self.root, "Login", slug="login")
        self.assertIn("| F-001 | feature | spec |", self.ag_ticket("ticket", "export", "--format", "md").stdout)
        self.ag_ticket("ticket", "reject", "F-001", "no")
        self.assertEqual(json.loads(self.ag_ticket("ticket", "export", "--open").stdout), [])

    def test_audit_lists_forced_actions_and_strict_fails_until_approved(self):
        new(self, self.root, "Login", slug="login")
        self.ag_ticket("task", "add", "F-001", "x", "--force")
        listing = self.ag_ticket("ticket", "audit")
        self.assertIn("UNAPPROVED F-001", listing.stdout)
        self.assertNotEqual(self.ag_ticket("ticket", "audit", "--strict", check=False).returncode, 0)
        write(self.root, ".agents/approvals.yml", "forced:\n  - {id: F-001, reason: test}\n")
        self.assertEqual(self.ag_ticket("ticket", "audit", "--strict").returncode, 0)


if __name__ == "__main__":
    unittest.main()
