import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
import common  # noqa: E402
from helpers import TempDirTest, commit_all, git, init_repo, write  # noqa: E402


class TextHelpers(unittest.TestCase):
    def test_slugify_strips_accents_and_punctuation(self):
        self.assertEqual(common.slugify("Connexion par e-mail !"), "connexion-par-e-mail")

    def test_slugify_cuts_at_a_word_boundary(self):
        slug = common.slugify("a very long title that goes well beyond the forty chars limit", max_len=20)
        self.assertLessEqual(len(slug), 20)
        self.assertFalse(slug.endswith("-"))

    def test_slugify_never_returns_empty(self):
        self.assertEqual(common.slugify("!!!"), "untitled")

    def test_split_frontmatter(self):
        meta, body = common.split_frontmatter("---\nstatus: draft\n---\n# Title\n")
        self.assertEqual(meta, {"status": "draft"})
        self.assertEqual(body, "# Title\n")

    def test_split_frontmatter_absent(self):
        self.assertEqual(common.split_frontmatter("# Title\n"), ({}, "# Title\n"))


class ChangedFiles(TempDirTest):
    """The base of `./ag check` scope: the bug where committed work looked like "no change" must not come back."""

    def setUp(self):
        super().setUp()
        init_repo(self.root)
        write(self.root, ".gitignore", "build/\n")  # like the real repo: the green marker is not a change
        write(self.root, "a.txt", "a")
        self.first = commit_all(self.root, "first")
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("AG_BASE", None)

    def test_feature_branch_sees_its_committed_and_dirty_changes(self):
        git(self.root, "checkout", "-q", "-b", "feature")
        write(self.root, "b.txt", "b")
        commit_all(self.root, "feature work")
        write(self.root, "c.txt", "c")
        self.assertEqual(common.resolve_base(self.root)[0], self.first)
        self.assertEqual(common.change_scope(self.root), ["b.txt", "c.txt"])

    def test_base_tip_without_green_run_is_unknown_not_empty(self):
        write(self.root, "b.txt", "b")
        commit_all(self.root, "work committed straight on main")
        self.assertEqual(common.resolve_base(self.root)[0], None)
        self.assertIsNone(common.change_scope(self.root))
        self.assertEqual(common.changed_files(self.root), [".gitignore", "a.txt", "b.txt"])  # safe superset

    def test_last_green_run_becomes_the_base_on_the_base_branch(self):
        common.mark_green(self.root)
        write(self.root, "b.txt", "b")
        commit_all(self.root, "unverified commit")
        self.assertEqual(common.change_scope(self.root), ["b.txt"])

    def test_clean_tree_at_last_green_has_no_change(self):
        common.mark_green(self.root)
        self.assertEqual(common.change_scope(self.root), [])

    def test_stale_green_marker_that_is_not_an_ancestor_is_ignored(self):
        common.last_green_file(self.root).parent.mkdir(parents=True)
        common.last_green_file(self.root).write_text("0" * 40 + "\n")
        self.assertIsNone(common.change_scope(self.root))

    def test_ag_base_overrides_everything(self):
        write(self.root, "b.txt", "b")
        second = commit_all(self.root, "second")
        write(self.root, "c.txt", "c")
        with mock.patch.dict(os.environ, {"AG_BASE": self.first}):
            self.assertEqual(common.resolve_base(self.root), (self.first, "AG_BASE"))
            self.assertEqual(common.change_scope(self.root), ["b.txt", "c.txt"])
        self.assertNotEqual(second, self.first)

    def test_origin_main_ahead_case(self):
        """Local main ahead of origin/main: the unpushed commits are the change."""
        git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")
        write(self.root, "b.txt", "b")
        commit_all(self.root, "unpushed")
        self.assertEqual(common.change_scope(self.root), ["b.txt"])


if __name__ == "__main__":
    unittest.main()
