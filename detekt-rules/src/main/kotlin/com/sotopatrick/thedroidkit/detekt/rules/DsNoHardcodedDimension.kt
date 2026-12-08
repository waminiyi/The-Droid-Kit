package com.sotopatrick.thedroidkit.detekt.rules

import io.gitlab.arturbosch.detekt.api.CodeSmell
import io.gitlab.arturbosch.detekt.api.Config
import io.gitlab.arturbosch.detekt.api.Debt
import io.gitlab.arturbosch.detekt.api.Entity
import io.gitlab.arturbosch.detekt.api.Issue
import io.gitlab.arturbosch.detekt.api.Rule
import io.gitlab.arturbosch.detekt.api.Severity
import org.jetbrains.kotlin.psi.KtConstantExpression
import org.jetbrains.kotlin.psi.KtDotQualifiedExpression

/**
 * Forbids literal dimensions (`16.dp`, `14.sp`) outside the design system.
 * Use `DsTheme.spacing`, `DsTheme.sizes`, `DsTheme.typography` tokens instead.
 *
 * Config: `allowedValues` (default `['0']`), `units` (default `['dp', 'sp']`).
 */
class DsNoHardcodedDimension(config: Config = Config.empty) : Rule(config) {

    override val issue = Issue(
        id = "DsNoHardcodedDimension",
        severity = Severity.Style,
        description = "Literal dp/sp values bypass the spacing and typography scales.",
        debt = Debt.FIVE_MINS,
    )

    private val allowedValues: Set<String> by lazy { valueOrDefault("allowedValues", listOf("0")).toSet() }
    private val units: Set<String> by lazy { valueOrDefault("units", listOf("dp", "sp")).toSet() }

    override fun visitDotQualifiedExpression(expression: KtDotQualifiedExpression) {
        super.visitDotQualifiedExpression(expression)
        if (!isHardcoded(expression)) return
        val hint = if (expression.selectorExpression?.text == "sp") {
            "DsTheme.typography"
        } else {
            "DsTheme.spacing / DsTheme.sizes"
        }
        report(CodeSmell(issue, Entity.from(expression), "Literal ${expression.text}: use a $hint token."))
    }

    /** True when [expression] is a `<number>.<unit>` literal whose value is not allowed. */
    private fun isHardcoded(expression: KtDotQualifiedExpression): Boolean {
        val receiver = expression.receiverExpression as? KtConstantExpression
        val unit = expression.selectorExpression?.text
        val value = receiver?.text?.removeSuffix("f")?.removeSuffix("F")?.removeSuffix(".0")
        return value != null && unit in units && value !in allowedValues
    }
}
