import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
import scope  # noqa: E402
from helpers import TempDirTest, write  # noqa: E402


class GradleScope(TempDirTest):
    def setUp(self):
        super().setUp()
        write(self.root, "settings.gradle.kts", 'rootProject.name = "x"\ninclude(":app", ":design-system")\n'
                                                'include(":feature:login")\ninclude(":core:data")\ninclude(":detekt-rules")\n')
        write(self.root, "build.gradle.kts", "// root\n")
        write(self.root, "app/build.gradle.kts", 'dependencies { implementation(project(":design-system"))\n'
                                                 'implementation(project(":feature:login")) }\n')
        write(self.root, "design-system/build.gradle.kts", "// ds\n")
        write(self.root, "feature/login/build.gradle.kts", 'dependencies { api(project(path = ":core:data")) }\n')
        write(self.root, "core/data/build.gradle", "// groovy build file\n")
        write(self.root, "detekt-rules/build.gradle.kts", "// plugin\n")

    def test_module_of_finds_the_nearest_build_file(self):
        self.assertEqual(scope.module_of("feature/login/src/main/kotlin/A.kt", self.root), ":feature:login")
        self.assertEqual(scope.module_of("core/data/src/B.kt", self.root), ":core:data")

    def test_module_of_root_files_belong_to_no_module(self):
        self.assertIsNone(scope.module_of("README.md", self.root))
        self.assertIsNone(scope.module_of("tools/x.py", self.root))

    def test_modules_come_from_settings(self):
        self.assertEqual(scope.modules(self.root),
                         [":app", ":core:data", ":design-system", ":detekt-rules", ":feature:login"])

    def test_dependency_graph(self):
        graph = scope.dependency_graph(self.root)
        self.assertEqual(graph[":app"], {":design-system", ":feature:login"})
        self.assertEqual(graph[":feature:login"], {":core:data"})
        self.assertEqual(graph[":design-system"], set())

    def test_changing_a_library_checks_its_transitive_dependents(self):
        affected = scope.affected_modules(["core/data/src/B.kt"], self.root)
        self.assertEqual(affected, [":app", ":core:data", ":feature:login"])

    def test_changing_the_design_system_checks_the_app(self):
        self.assertEqual(scope.affected_modules(["design-system/src/DsButton.kt"], self.root), [":app", ":design-system"])

    def test_changing_a_leaf_checks_only_itself(self):
        self.assertEqual(scope.affected_modules(["app/src/Main.kt"], self.root), [":app"])

    def test_no_module_touched(self):
        self.assertEqual(scope.affected_modules(["docs/readme.md"], self.root), [])

    def test_global_module_means_everything(self):
        self.assertIsNone(scope.affected_modules(["detekt-rules/src/Rule.kt"], self.root, [":detekt-rules"]))

    def test_typesafe_project_accessors(self):
        write(self.root, "app/build.gradle.kts", "dependencies { implementation(projects.designSystem)\n"
                                                 "implementation(projects.core.data) }\n")
        self.assertEqual(scope.dependency_graph(self.root)[":app"], {":design-system", ":core:data"})

    def test_dependency_cycles_terminate(self):
        write(self.root, "design-system/build.gradle.kts", 'dependencies { api(project(":app")) }\n')
        self.assertIn(":app", scope.affected_modules(["design-system/src/A.kt"], self.root))


if __name__ == "__main__":
    unittest.main()
