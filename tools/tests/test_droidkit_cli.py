"""droidkit (cli/): creating a project from a miniature template, without bootstrap or Gradle."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import REPO, TempDirTest, clean_env, commit_all, init_repo, write

CLI_SRC = REPO / "cli" / "src"
sys.path.insert(0, str(CLI_SRC))
from droidkit.scaffold import (  # noqa: E402
    Identity, default_name, default_package, find_android_sdk, leftovers, move_package_dirs, validate_package,
    write_local_properties,
)

OLD = "com/sotopatrick/thedroidkit"


class DroidkitNewTest(TempDirTest):
    def setUp(self) -> None:
        super().setUp()
        self.template = self.root / "kit"
        t = self.template
        t.mkdir()
        write(t, "ag", "#!/usr/bin/env bash\necho ag\n").chmod(0o755)
        write(t, "settings.gradle.kts", 'include(":app")\nrootProject.name = "The Droid(Kit"\n')
        write(t, "app/build.gradle.kts", 'android {\n    namespace = "com.sotopatrick.thedroidkit"\n}\n')
        write(t, f"app/src/main/java/{OLD}/MainActivity.kt",
              "package com.sotopatrick.thedroidkit\n\nimport com.sotopatrick.thedroidkit.ui.theme.TheDroidKitTheme\n")
        write(t, f"app/src/main/java/{OLD}/ui/theme/Theme.kt", "package com.sotopatrick.thedroidkit.ui.theme\n\nfun TheDroidKitTheme() {}\n")
        write(t, f"design-system/src/main/kotlin/{OLD}/ds/DsText.kt", "package com.sotopatrick.thedroidkit.ds\n")
        write(t, "app/src/main/res/values/themes.xml", '<style name="Theme.TheDroidKit" />\n')
        write(t, "app/src/main/res/values/strings.xml", '<resources>\n    <string name="app_name">The Droid Kit</string>\n</resources>\n')
        write(t, ".agents/memory/project.md", "## Identity\n- App: The Droid Kit — a starter kit.\n- Package root: `com.sotopatrick.thedroidkit`\n")
        write(t, ".agents/generated/design-system.json", f'{{"file": "design-system/src/main/kotlin/{OLD}/ds/DsText.kt"}}\n')
        write(t, "app/lint-baseline.xml", '<issue file="$HOME/AndroidStudioProjects/TheDroidKit/gradle/libs.versions.toml"/>\n')
        write(t, "Readme.md", "# The Droid Kit\n")
        write(t, "cli/pyproject.toml", "[project]\nname = 'droidkit'\n")
        write(t, "tools/tests/test_droidkit_cli.py", "# kit only\n")
        write(t, "tickets/README.md", "# Tickets\n")
        write(t, "tickets/F-001-x/ticket.yml", "id: F-001\n")
        write(t, ".agents/memory/decisions/ADR-0001-add-design-system-module.md", "# kit only\n")
        write(t, ".agents/memory/decisions/ADR-0003-ship-a-global-droidkit-cli-to-scaffold.md", "# kit only\n")
        write(t, "app/src/main/res/raw/blob.bin", "")
        (t / "app/src/main/res/raw/blob.bin").write_bytes(b"\0com.sotopatrick.thedroidkit")
        init_repo(t)
        commit_all(t, "template")
        self.dest = self.root / "out" / "my-app"

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        env = clean_env(PYTHONPATH=str(CLI_SRC))
        return subprocess.run([sys.executable, "-m", "droidkit.cli", "new", str(self.dest), "--template", str(self.template),
                               "--no-bootstrap", "--yes", *args], capture_output=True, text=True, env=env,
                              stdin=subprocess.DEVNULL, cwd=self.root)

    def read(self, rel: str) -> str:
        return (self.dest / rel).read_text(encoding="utf-8")

    def test_given_template_when_new_then_package_theme_and_names_are_renamed(self) -> None:
        result = self.run_cli("--name", "My App", "--package", "com.acme.myapp")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("package com.acme.myapp\n", self.read("app/src/main/java/com/acme/myapp/MainActivity.kt"))
        self.assertIn("import com.acme.myapp.ui.theme.MyAppTheme", self.read("app/src/main/java/com/acme/myapp/MainActivity.kt"))
        self.assertIn("fun MyAppTheme()", self.read("app/src/main/java/com/acme/myapp/ui/theme/Theme.kt"))
        self.assertIn('namespace = "com.acme.myapp"', self.read("app/build.gradle.kts"))
        self.assertIn('rootProject.name = "My App"', self.read("settings.gradle.kts"))
        self.assertIn('"app_name">My App<', self.read("app/src/main/res/values/strings.xml"))
        self.assertIn("Theme.MyApp", self.read("app/src/main/res/values/themes.xml"))
        self.assertIn("- App: My App —", self.read(".agents/memory/project.md"))
        self.assertIn("com/acme/myapp/ds/DsText.kt", self.read(".agents/generated/design-system.json"))
        self.assertTrue(self.read("Readme.md").startswith("# My App\n"))
        self.assertNotIn("AndroidStudioProjects/TheDroidKit", self.read("app/lint-baseline.xml"))
        self.assertTrue((self.dest / ".git").is_dir())
        self.assertNotIn("warning", result.stdout)

    def test_given_template_when_new_then_old_package_folders_are_gone(self) -> None:
        self.run_cli("--name", "My App", "--package", "org.acme.myapp")
        self.assertFalse((self.dest / "app/src/main/java/com").exists())
        self.assertTrue((self.dest / "design-system/src/main/kotlin/org/acme/myapp/ds/DsText.kt").is_file())

    def test_given_kit_only_files_when_new_then_they_are_not_copied(self) -> None:
        self.run_cli("--name", "My App", "--package", "com.acme.myapp")
        self.assertFalse((self.dest / "cli").exists())
        self.assertFalse((self.dest / "tools/tests/test_droidkit_cli.py").exists())
        self.assertFalse((self.dest / "tickets/F-001-x").exists())
        self.assertTrue((self.dest / "tickets/README.md").is_file())
        self.assertFalse((self.dest / ".agents/memory/decisions").exists())

    def test_given_executable_script_when_new_then_it_stays_executable(self) -> None:
        self.run_cli("--name", "My App", "--package", "com.acme.myapp")
        self.assertTrue(os.access(self.dest / "ag", os.X_OK))

    def test_given_binary_file_when_new_then_it_is_copied_untouched(self) -> None:
        self.run_cli("--name", "My App", "--package", "com.acme.myapp")
        self.assertEqual((self.dest / "app/src/main/res/raw/blob.bin").read_bytes(), b"\0com.sotopatrick.thedroidkit")

    def test_given_non_empty_folder_when_new_then_it_refuses(self) -> None:
        write(self.dest, "keep.txt", "mine\n")
        result = self.run_cli("--name", "My App", "--package", "com.acme.myapp")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not empty", result.stderr)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["keep.txt"])

    def test_given_invalid_package_when_new_then_it_refuses(self) -> None:
        result = self.run_cli("--name", "My App", "--package", "com.acme.new")
        self.assertEqual(result.returncode, 2)
        self.assertIn("keyword", result.stderr)
        self.assertFalse(self.dest.exists())

    def test_given_no_terminal_when_a_value_is_missing_then_it_fails(self) -> None:
        result = self.run_cli("--package", "com.acme.myapp")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--name", result.stderr)


class DroidkitPureTest(unittest.TestCase):
    def test_given_folder_name_when_defaults_then_name_and_package_derive_from_it(self) -> None:
        self.assertEqual(default_name(Path("my-cool_app")), "My Cool App")
        self.assertEqual(default_package("My Cool App"), "com.example.mycoolapp")
        self.assertEqual(default_package("2048"), "com.example.app2048")

    def test_given_names_when_pascal_then_theme_name_is_an_identifier(self) -> None:
        self.assertEqual(Identity("my cool app", "a.b").pascal, "MyCoolApp")
        self.assertEqual(Identity("2048 Game", "a.b").pascal, "App2048Game")

    def test_given_packages_when_validated_then_only_valid_ones_pass(self) -> None:
        self.assertIsNone(validate_package("com.acme.my_app2"))
        for bad in ("acme", "Com.acme.app", "com.acme.", "com.1acme.app", "com.acme.class"):
            self.assertIsNotNone(validate_package(bad), bad)


class DroidkitFolderTest(TempDirTest):
    def test_given_new_package_inside_old_when_moved_then_sources_follow(self) -> None:
        write(self.root, f"app/src/main/java/{OLD}/A.kt", "package x\n")
        move_package_dirs(self.root, "com.sotopatrick.thedroidkit.sample")
        self.assertTrue((self.root / f"app/src/main/java/{OLD}/sample/A.kt").is_file())

    def test_given_android_home_when_sdk_searched_then_it_wins_over_defaults(self) -> None:
        sdk = self.root / "sdk"
        sdk.mkdir()
        (self.root / "Library/Android/sdk").mkdir(parents=True)
        self.assertEqual(find_android_sdk({"ANDROID_HOME": str(sdk)}, self.root), sdk)
        self.assertEqual(find_android_sdk({}, self.root), self.root / "Library/Android/sdk")

    def test_given_no_sdk_when_searched_then_none_and_no_local_properties(self) -> None:
        sdk = find_android_sdk({}, self.root)
        self.assertIsNone(sdk)
        self.assertFalse(write_local_properties(self.root, sdk))
        self.assertFalse((self.root / "local.properties").exists())

    def test_given_sdk_when_local_properties_written_then_path_is_escaped(self) -> None:
        self.assertTrue(write_local_properties(self.root, Path("C:\\Android\\Sdk")))
        self.assertEqual((self.root / "local.properties").read_text(), "sdk.dir=C\\:\\\\Android\\\\Sdk\n")

    def test_given_leftover_mention_when_scanned_then_it_is_reported(self) -> None:
        write(self.root, "notes.md", "ok\nsee com.sotopatrick.thedroidkit\n")
        self.assertEqual(leftovers(self.root), ["notes.md:2: see com.sotopatrick.thedroidkit"])


if __name__ == "__main__":
    unittest.main()
