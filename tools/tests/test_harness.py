"""Report parsers and task mapping of the quality harness (no Gradle needed)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "harness"))
sys.path.insert(0, str(HERE.parents[0] / "agentic"))
import check  # noqa: E402
from helpers import TempDirTest, write  # noqa: E402

DETEKT = """<?xml version="1.0"?><checkstyle version="4.3">
<file name="/abs/app/src/Main.kt"><error line="12" column="3" severity="warning" message="Too long " source="detekt.LongMethod"/></file>
<file name="/abs/app/src/Ok.kt"/></checkstyle>"""
LINT = """<?xml version="1.0"?><issues>
<issue id="HardcodedText" severity="Error" message="Hardcoded string"><location file="src/A.xml" line="4"/></issue>
<issue id="OldApi" severity="Warning" message="warn"><location file="src/B.xml" line="1"/></issue></issues>"""
JUNIT = """<testsuite><testcase classname="com.x.LoginTest" name="rejects bad email"><failure message="expected:&lt;1&gt; but was:&lt;2&gt;">
at com.x.LoginTest.rejects(LoginTest.kt:33)</failure></testcase><testcase classname="com.x.LoginTest" name="ok"/></testsuite>"""


class Parsers(TempDirTest):
    def test_detekt(self):
        path = write(self.root, "d.xml", DETEKT)
        [finding] = check.parse_detekt(path)
        self.assertEqual((finding.line, finding.rule, finding.message), (12, "LongMethod", "Too long"))

    def test_lint_keeps_errors_and_counts_warnings(self):
        findings, warnings = check.parse_lint(write(self.root, "l.xml", LINT))
        self.assertEqual([f.rule for f in findings], ["HardcodedText"])
        self.assertEqual(warnings, 1)

    def test_junit_failure_points_at_the_source_line(self):
        [finding] = check.parse_junit(write(self.root, "j.xml", JUNIT))
        self.assertEqual(finding.file, "LoginTest.kt:33")
        self.assertEqual(finding.rule, "LoginTest.rejects bad email")

    def test_kotlin_compiler_errors(self):
        log = "e: file:///p/app/src/A.kt:7:5 Unresolved reference: foo\nBUILD FAILED"
        [finding] = check.parse_log(log)
        self.assertEqual((finding.line, finding.message), (7, "Unresolved reference: foo"))

    def test_gradle_failure_summary(self):
        log = "* What went wrong:\nExecution failed for task ':app:detekt'.\n> boom\n\n* Try:\nrun with --stacktrace"
        self.assertIn("Execution failed", check.build_failure_summary(log))
        self.assertNotIn("stacktrace", check.build_failure_summary(log))


class TaskMapping(unittest.TestCase):
    def test_all_modules_passes_tasks_through(self):
        self.assertEqual(check.gradle_tasks(["detekt", "lintDebug"], None), ["detekt", "lintDebug"])

    def test_every_profile_runs_the_bang_check(self):
        self.assertEqual(check.profile_pre_steps({"pre": ["ds-check"]}), ["no-bang", "ds-check"])

    def test_profiles_keep_quality_checks_without_budget(self):
        profiles = check.config()["harness"]["profiles"]
        self.assertNotIn("budget", check.PRE_STEPS)
        for name in ("verify", "full"):
            self.assertTrue({"ds-check", "ds-trace", "docs-check"} <= set(profiles[name]["pre"]))
            self.assertNotIn("budget", profiles[name]["pre"])


if __name__ == "__main__":
    unittest.main()
