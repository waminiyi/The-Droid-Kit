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
import org.jetbrains.kotlin.psi.KtElement
import org.jetbrains.kotlin.psi.KtImportDirective

/**
 * Forbids composables that have a design-system replacement (`Button` → `DsButton`…).
 *
 * The mapping comes from `@DsComponent(replaces = [...])` and is generated into
 * `config/detekt/design-system.generated.yml` by `./ag ds`, so adding a component to the
 * design system automatically forbids what it replaces.
 *
 * Config: `replacements: ['androidx.compose.material3.Button=DsButton', ...]`.
 */
class DsForbiddenComposable(config: Config = Config.empty) : Rule(config) {

    override val issue = Issue(
        id = "DsForbiddenComposable",
        severity = Severity.Style,
        description = "A design-system component exists for this composable; use it instead.",
        debt = Debt.FIVE_MINS,
    )

    private val replacements: Map<String, String> by lazy {
        valueOrDefault("replacements", emptyList<String>())
            .mapNotNull { entry -> entry.split("=").takeIf { it.size == 2 }?.let { it[0].trim() to it[1].trim() } }
            .toMap()
    }

    override fun visitImportDirective(importDirective: KtImportDirective) {
        super.visitImportDirective(importDirective)
        if (importDirective.isAllUnder) return // wildcard imports: detekt WildcardImport rule
        val path = importDirective.importPath?.pathStr ?: return
        replacements[path]?.let { replacement ->
            reportUsage(importDirective, "Use $replacement (design system) instead of $path.")
        }
    }

    override fun visitDotQualifiedExpression(expression: KtDotQualifiedExpression) {
        super.visitDotQualifiedExpression(expression)
        val call = expression.selectorExpression as? KtCallExpression ?: return
        val fqName = "${expression.receiverExpression.text}.${call.calleeExpression?.text}"
        replacements[fqName]?.let { replacement ->
            reportUsage(expression, "Use $replacement (design system) instead of $fqName.")
        }
    }

    private fun reportUsage(element: KtElement, message: String) {
        report(CodeSmell(issue, Entity.from(element), message))
    }
}
