package com.sotopatrick.thedroidkit.detekt.rules

import io.gitlab.arturbosch.detekt.test.TestConfig
import io.gitlab.arturbosch.detekt.test.lint
import org.junit.jupiter.api.Nested
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class DesignSystemRulesTest {

    @Nested
    inner class ForbiddenComposable {
        private val rule = DsForbiddenComposable(
            TestConfig("replacements" to listOf("androidx.compose.material3.Button=DsButton")),
        )

        @Test
        fun `reports import of a replaced composable`() {
            val findings = rule.lint("import androidx.compose.material3.Button\n")
            assertEquals(1, findings.size)
            assertTrue("DsButton" in findings.single().message)
        }

        @Test
        fun `reports fully qualified call`() {
            val code = "fun f() { androidx.compose.material3.Button(onClick = {}) {} }"
            assertEquals(1, rule.lint(code).size)
        }

        @Test
        fun `accepts imports without replacement`() {
            assertEquals(0, rule.lint("import androidx.compose.material3.CircularProgressIndicator\n").size)
        }
    }

    @Nested
    inner class RawColor {
        private val rule = DsNoRawColor()

        @Test
        fun `reports Color constructor and named colors`() {
            val code = """
                val a = Color(0xFF00FF00)
                val b = Color.Red
            """.trimIndent()
            assertEquals(2, rule.lint(code).size)
        }

        @Test
        fun `accepts tokens and allowed named colors`() {
            val code = """
                val a = DsTheme.colors.primary
                val b = Color.Transparent
            """.trimIndent()
            assertEquals(0, rule.lint(code).size)
        }
    }

    @Nested
    inner class HardcodedDimension {
        private val rule = DsNoHardcodedDimension()

        @Test
        fun `reports literal dp and sp`() {
            val code = """
                val a = 16.dp
                val b = 14.sp
            """.trimIndent()
            assertEquals(2, rule.lint(code).size)
        }

        @Test
        fun `accepts zero and tokens`() {
            val code = """
                val a = 0.dp
                val b = DsTheme.spacing.md
            """.trimIndent()
            assertEquals(0, rule.lint(code).size)
        }
    }
}
