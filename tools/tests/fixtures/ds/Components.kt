package fixture.components

/**
 * Primary action button.
 *
 * Longer description on a second paragraph, with a [link] and `code`.
 *
 * @usage One per screen.
 * @usage Use loading = true while the action runs.
 * @avoid Nesting inside another button.
 * @param label Text shown, for example "Pay (now)" with a parenthesis in a string.
 * @param onClick Called on tap.
 * @param modifier Layout modifier.
 * @param style Emphasis map: nested generics with commas.
 * @param validator Lambda default containing a comma.
 * @param greeting String default with a comma and parentheses.
 * @sample fixture.components.FxButtonSample
 */
@DsComponent(
    category = "action",
    replaces = [
        "androidx.compose.material3.Button",
        "androidx.compose.material3.TextButton", // trailing comment, ignored
    ],
)
@Composable
fun FxButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    style: Map<String, List<Int>> = emptyMap(),
    validator: (String, Int) -> Boolean = { text, _ -> text.isNotEmpty() },
    greeting: String = "a, b (c) }",
) {
    // a brace in a comment } must not end the body
    val braces = "{ not a block }"
    Button(onClick = onClick) { Text(label + braces) }
}

/**
 * Generic chip list.
 *
 * @param items Items to render.
 * @param render Renders one item.
 * @param modifier Layout modifier.
 */
@DsComponent("display")
@Composable
fun <T : Comparable<T>> FxChipList(
    items: List<T>,
    render: @Composable (T) -> Unit,
    modifier: Modifier = Modifier,
) = Row(modifier) { items.sorted().forEach { render(it) } }

@DsComponent(category = "feedback")
@Composable
fun FxBadge(count: Int) {
    Text("$count")
}

@Composable
fun FxLeaked(text: String) {
    Text(text)
}

@Composable
fun <T : Any> FxGenericLeaked(item: T) {
    Text(item.toString())
}

@Composable
internal fun FxInternalHelper() {
    Text("internal is not public API")
}

@Preview
@Composable
fun FxButtonSample() {
    FxButton(label = "Pay", onClick = {})
}
