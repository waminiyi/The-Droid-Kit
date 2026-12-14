"""Code navigation and design-system tooling without MCP."""
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import REPO, KitRepoTest, TempDirTest, clean_env, write

sys.path.insert(0, str(REPO / "tools" / "agentic"))
import find  # noqa: E402


KOTLIN = """package demo

import androidx.compose.runtime.Composable

@Immutable
data class LoginUiState(val loading: Boolean = false)

sealed interface LoginEvent

class LoginViewModel(private val repo: AuthRepository) : ViewModel() {
    val state = MutableStateFlow(LoginUiState())
    fun onEvent(event: LoginEvent) {}
    private suspend fun login(): Result<Unit> = TODO()
}

@Composable
fun LoginScreen(state: LoginUiState) {}

fun <T : Any> List<T>.firstOrLogin(): T? = firstOrNull()
object LoginDefaults
typealias LoginCallback = () -> Unit
"""


class Find(TempDirTest):
    def setUp(self):
        super().setUp()
        write(self.root, "feature/login/src/main/kotlin/Login.kt", KOTLIN)
        write(self.root, "feature/login/build/generated/Ignored.kt", "class LoginGenerated\n")
        write(self.root, "tools/tests/fixtures/ds/Fx.kt", "class LoginFixture\n")

    def hits(self, query, kind="any", limit=20):
        return find.find(query, kind, root=self.root, limit=limit)

    def test_finds_classes_with_file_and_line(self):
        hits = self.hits("LoginViewModel", "class")
        self.assertEqual(len(hits), 1)
        self.assertTrue(hits[0].startswith("feature/login/src/main/kotlin/Login.kt:10: class LoginViewModel"))

    def test_kinds_filter_declarations(self):
        self.assertTrue(all("fun " in h for h in self.hits("Login", "fun")))
        self.assertTrue(any("val state" in h for h in self.hits("state", "val")))
        names = " ".join(self.hits("Login", "class"))
        self.assertIn("LoginUiState", names)
        self.assertIn("LoginEvent", names)
        self.assertIn("LoginDefaults", names)
        self.assertIn("LoginCallback", names)

    def test_extension_and_generic_functions_are_found_by_name(self):
        self.assertTrue(any("firstOrLogin" in h for h in self.hits("firstOrLogin", "fun")))

    def test_build_and_test_fixture_directories_are_skipped(self):
        joined = " ".join(self.hits("Login"))
        self.assertNotIn("LoginGenerated", joined)
        self.assertNotIn("LoginFixture", joined)

    def test_regex_and_limit(self):
        self.assertEqual(len(self.hits("Login", limit=2)), 2)
        self.assertTrue(any("onEvent" in h for h in self.hits("on.*Event", "fun")))

    def test_whole_word_matches_come_first(self):
        hits = self.hits("LoginScreen")
        self.assertIn("LoginScreen", hits[0])

    def test_real_repository_finds_the_design_system(self):
        self.assertTrue(any("DsButton" in h for h in find.find("DsButton", "fun")))


class DsCli(KitRepoTest):
    def ag(self, *args):
        return subprocess.run([sys.executable, "tools/mcp/design_system_mcp.py", "--cli", *args], cwd=self.root,
                              capture_output=True, text=True, env=clean_env())

    def test_search_component_tokens_mirror_the_mcp_tools(self):
        search = self.ag("search", "email", "input")
        self.assertEqual(search.returncode, 0)
        self.assertIn("DsTextField", search.stdout)
        component = self.ag("component", "DsButton")
        self.assertIn("| param | type | default | doc |", component.stdout)
        self.assertIn("androidx.compose.material3.Button", component.stdout)
        self.assertIn("spacing", self.ag("tokens").stdout)

    def test_unknown_component_lists_the_available_ones(self):
        self.assertIn("Available:", self.ag("component", "DsNope").stdout)

    def test_bad_usage_exits_2(self):
        self.assertEqual(self.ag("search").returncode, 2)
        self.assertEqual(self.ag().returncode, 2)

    def test_missing_catalog_is_an_error_not_a_crash(self):
        (self.root / ".agents/generated/design-system.json").unlink()
        result = self.ag("search", "button")
        self.assertEqual(result.returncode, 1)
        self.assertIn("run ./ag ds", result.stdout)


if __name__ == "__main__":
    unittest.main()
