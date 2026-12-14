import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentic"))
import doctor  # noqa: E402
from helpers import TempDirTest, write  # noqa: E402


class ProjectMemoryCheck(TempDirTest):
    def level(self, text: str) -> str:
        write(self.root, ".agents/memory/project.md", text)
        with mock.patch.object(doctor, "ROOT", self.root):
            return doctor.check_project_memory()[0]

    def test_placeholders_in_prose_warn(self):
        self.assertEqual(self.level("- App: <name> — <purpose>\n"), doctor.WARN)

    def test_code_spans_are_naming_patterns_not_placeholders(self):
        self.assertEqual(self.level("- ViewModel naming: `<Screen>ViewModel`, module `:feature:<x>`\n"), doctor.OK)

    def test_missing_file_fails(self):
        with mock.patch.object(doctor, "ROOT", self.root):
            self.assertEqual(doctor.check_project_memory()[0], doctor.FAIL)


class RepoIsHealthy(unittest.TestCase):
    """The kit's own repository must not ship placeholders in its project memory."""

    def test_project_memory_is_filled_in(self):
        self.assertEqual(doctor.check_project_memory()[0], doctor.OK)

    def test_every_check_reports_a_known_level(self):
        for check in doctor.CHECKS:
            level, message = check()
            self.assertIn(level, (doctor.OK, doctor.WARN, doctor.FAIL), check.__name__)
            self.assertTrue(re.search(r"\S", message))

    def test_budget_is_not_a_doctor_check(self):
        self.assertNotIn("check_budget", [check.__name__ for check in doctor.CHECKS])


if __name__ == "__main__":
    unittest.main()
