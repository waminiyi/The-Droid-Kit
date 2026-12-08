package com.sotopatrick.thedroidkit.detekt.rules

import io.gitlab.arturbosch.detekt.api.CodeSmell
import io.gitlab.arturbosch.detekt.api.Config
import io.gitlab.arturbosch.detekt.api.Debt
import io.gitlab.arturbosch.detekt.api.Entity
import io.gitlab.arturbosch.detekt.api.Issue
import io.gitlab.arturbosch.detekt.api.Rule
import io.gitlab.arturbosch.detekt.api.Severity
import org.jetbrains.kotlin.psi.KtCallExpression
import org.jetbrains.kotlin.psi.KtDotQualifiedExpression
import org.jetbrains.kotlin.psi.KtNameReferenceExpression

/**
 * Forbids raw colors (`Color(0xFF…)`, `Color.Red`) outside the design system.
 * Features must use semantic tokens: `DsTheme.colors.<name>`.
 *
 * Config: `allowedNamedColors` (default `Transparent`, `Unspecified`).
 */
class DsNoRawColor(config: Config = Config.empty) : Rule(config) {

    override val issue = Issue(
        id = "DsNoRawColor",
        severity = Severity.Style,
        description = "Raw colors bypass the design system and break dark mode.",
        debt = Debt.FIVE_MINS,
    )

    private val allowedNamedColors: Set<String> by lazy {
        valueOrDefault("allowedNamedColors", listOf("Transparent", "Unspecified")).toSet()
    }

    override fun visitCallExpression(expression: KtCallExpression) {
        super.visitCallExpression(expression)
        if (expression.calleeExpression?.text == "Color") {
            val message = "Raw Color(...): use a DsTheme.colors token (or add one in :design-system)."
            report(CodeSmell(issue, Entity.from(expression), message))
        }
    }

    override fun visitDotQualifiedExpression(expression: KtDotQualifiedExpression) {
        super.visitDotQualifiedExpression(expression)
        val receiver = expression.receiverExpression as? KtNameReferenceExpression ?: return
        val selector = expression.selectorExpression as? KtNameReferenceExpression ?: return
        val name = selector.getReferencedName()
        if (receiver.getReferencedName() == "Color" && name.first().isUpperCase() && name !in allowedNamedColors) {
            report(CodeSmell(issue, Entity.from(expression), "Color.$name: use a DsTheme.colors token."))
        }
    }
}
