package com.sotopatrick.thedroidkit.ds.annotations

/**
 * Marks a public design-system composable. `./ag ds` extracts it into the agent catalog
 * (`.agents/generated/design-system.{json,md}`) and the MCP `ds_*` tools.
 *
 * KDoc conventions read by the extractor:
 * - first paragraph: summary;
 * - `@param`: one per parameter;
 * - `@usage`: when to use it; `@avoid`: when not to (both repeatable);
 * - `@sample`: a preview function whose body becomes the usage example.
 *
 * @property category Free-form group: action, input, text, layout, feedback, navigation, theme…
 * @property replaces Fully-qualified composables this component replaces. They become forbidden
 *   imports outside `:design-system` (detekt rule `DsForbiddenComposable`, config generated).
 */
@Retention(AnnotationRetention.SOURCE)
@Target(AnnotationTarget.FUNCTION)
annotation class DsComponent(
    val category: String,
    val replaces: Array<String> = [],
)

/**
 * Marks a token holder (data class or object). Every property becomes a token in the catalog.
 *
 * @property category Token family: color, spacing, typography, shape, elevation…
 * @property accessor Expression features use to read the tokens, e.g. `DsTheme.colors`.
 */
@Retention(AnnotationRetention.SOURCE)
@Target(AnnotationTarget.CLASS)
annotation class DsTokens(
    val category: String,
    val accessor: String,
)

/**
 * Marks a concrete instance of a [DsTokens] class (e.g. the light or dark color scheme)
 * so the catalog can show the resolved value of each token per variant.
 */
@Retention(AnnotationRetention.SOURCE)
@Target(AnnotationTarget.PROPERTY)
annotation class DsTokenValues(val variant: String)
