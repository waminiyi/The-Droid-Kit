"""Design-system scanner: unit tests of the Kotlin helpers + a golden test over tricky fixtures.

Refresh the golden files after an intentional change:  UPDATE_GOLDEN=1 ./ag selftest
"""
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "design_system"))
sys.path.insert(0, str(HERE.parents[0] / "agentic"))
import extract  # noqa: E402
import kotlin_scan as ks  # noqa: E402

FIXTURES = HERE / "fixtures" / "ds"
GOLDEN = HERE / "golden"


class Matching(unittest.TestCase):
    def test_matching_paren_skips_strings_and_comments(self):
        text = 'f(a = ")", b = \'(\', /* ) */ c = 1) tail'
        self.assertEqual(text[ks.matching(text, 1)], ")")
        self.assertEqual(text[ks.matching(text, 1) + 1:], " tail")

    def test_matching_handles_nesting(self):
        text = "x(a(b(c)), d)"
        self.assertEqual(ks.matching(text, 1), len(text) - 1)

    def test_split_top_level_ignores_nested_commas(self):
        parts = ks.split_top_level("a: Map<String, List<Int>> = emptyMap(), b: (Int, Int) -> Unit, c = \"x, y\"")
        self.assertEqual(len(parts), 3)

    def test_strip_comments_keeps_strings(self):
        stripped = ks.strip_comments('val a = "// not a comment" // real\n/* block */val b = 1')
        self.assertIn('"// not a comment"', stripped)
        self.assertNotIn("real", stripped)
        self.assertNotIn("block", stripped)


class Params(unittest.TestCase):
    def parse(self, text):
        return {p.name: p for p in ks.parse_params(text)}

    def test_defaults_and_types(self):
        params = self.parse("a: Int, b: List<String> = emptyList(), c: () -> Unit = {}")
        self.assertEqual(params["b"].type, "List<String>")
        self.assertEqual(params["b"].default, "emptyList()")
        self.assertIsNone(params["a"].default)
        self.assertEqual(params["c"].default, "{}")

    def test_function_type_with_receiver_and_composable_annotation(self):
        params = self.parse("content: @Composable ColumnScope.() -> Unit, onDone: (String, Int) -> Boolean = { _, _ -> true }")
        self.assertEqual(params["content"].type, "@Composable ColumnScope.() -> Unit")
        self.assertEqual(params["onDone"].default, "{ _, _ -> true }")

    def test_trailing_comma(self):
        self.assertEqual(list(self.parse("a: Int,\n b: Int,\n")), ["a", "b"])

    def test_vararg_and_modifiers_are_not_part_of_the_name(self):
        self.assertIn("items", self.parse("vararg items: String"))


class KDocParsing(unittest.TestCase):
    RAW = "\n * Summary line.\n *\n * More text.\n *\n * @usage First.\n * @usage Second.\n * @param a Alpha.\n * @param b Beta\n *   continued.\n "

    def test_summary_description_and_tags(self):
        doc = ks.parse_kdoc(self.RAW)
        self.assertEqual(doc.summary, "Summary line.")
        self.assertIn("More text.", doc.description)
        self.assertEqual(doc.tags["usage"], ["First.", "Second."])
        self.assertEqual(doc.params["a"], "Alpha.")

    def test_multiline_param(self):
        self.assertIn("continued.", ks.parse_kdoc(self.RAW).params["b"])

    def test_none(self):
        self.assertEqual(ks.parse_kdoc(None).summary, "")


class Golden(unittest.TestCase):
    """Whole-pipeline snapshot. The fixtures hold what broke naive regex scanners: nested generics, lambdas and
    strings with commas/parens/braces in defaults, generic functions, expression bodies, palette references."""

    def build(self):
        files = sorted(FIXTURES.glob("*.kt"))
        catalog, warnings = extract.build_catalog(files)
        return catalog, warnings

    def check_golden(self, name: str, actual: str):
        path = GOLDEN / name
        if os.environ.get("UPDATE_GOLDEN"):
            path.write_text(actual, encoding="utf-8")
        self.assertEqual(actual, path.read_text(encoding="utf-8"), f"{name} changed: UPDATE_GOLDEN=1 ./ag selftest if intended")

    def test_catalog_matches_golden(self):
        catalog, _ = self.build()
        self.check_golden("design-system.json", json.dumps(catalog, indent=1, ensure_ascii=False) + "\n")

    def test_detekt_config_matches_golden(self):
        catalog, _ = self.build()
        self.check_golden("design-system.generated.yml", extract.render_detekt(catalog))

    def test_warnings_matches_golden(self):
        _, warnings = self.build()
        self.check_golden("warnings.txt", "\n".join(warnings) + "\n")

    def test_semantic_expectations(self):
        """Independent of the snapshot, so an UPDATE_GOLDEN cannot silently bless a broken scan."""
        catalog, warnings = self.build()
        components = {c["name"]: c for c in catalog["components"]}
        self.assertEqual(sorted(components), ["FxBadge", "FxButton", "FxChipList"])
        button = components["FxButton"]
        self.assertEqual([p["name"] for p in button["params"]],
                         ["label", "onClick", "modifier", "style", "validator", "greeting"])
        self.assertEqual({p["name"] for p in button["params"] if p["required"]}, {"label", "onClick"})
        self.assertEqual(button["replaces"], ["androidx.compose.material3.Button", "androidx.compose.material3.TextButton"])
        self.assertEqual(button["usage"], ["One per screen.", "Use loading = true while the action runs."])
        self.assertIn("FxButton(label = \"Pay\"", button["example"])
        self.assertEqual(components["FxChipList"]["name"], "FxChipList")  # generic with a bounded type parameter
        self.assertTrue(any("FxLeaked" in w and "@DsComponent" in w for w in warnings))
        self.assertTrue(any("FxGenericLeaked" in w for w in warnings))
        self.assertFalse(any("FxInternalHelper" in w or "FxButtonSample" in w for w in warnings))
        tokens = {t["type"]: t for t in catalog["tokens"]}
        primary = tokens["FxColors"]["items"][0]
        self.assertEqual(primary["values"], {"light": "#6650A4", "dark": "#D0BCFF"})  # palette reference resolved
        self.assertEqual(tokens["FxColors"]["items"][2]["values"]["light"], "#80000000")
        self.assertTrue(any("undocumented" in w for w in warnings))

    def test_committed_catalog_is_up_to_date(self):
        """`./ag ds --check` as a unit test: the real design system and its committed outputs agree."""
        catalog, _ = extract.build_catalog()
        committed = json.loads((extract.ROOT / extract.config()["design_system"]["out_json"]).read_text(encoding="utf-8"))
        self.assertEqual(catalog, committed)


if __name__ == "__main__":
    unittest.main()
