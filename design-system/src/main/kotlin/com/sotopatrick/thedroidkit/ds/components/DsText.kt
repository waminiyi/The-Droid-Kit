package com.sotopatrick.thedroidkit.ds.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import com.sotopatrick.thedroidkit.ds.annotations.DsComponent
import com.sotopatrick.thedroidkit.ds.theme.DsTheme

/**
 * Text using design-system typography and colors.
 *
 * @usage All visible text. Pick the role with `style = DsTheme.typography.<role>`.
 * @avoid Passing a raw `TextStyle(...)` or `fontSize`: add a typography token instead.
 * @param text The string to display (from resources in features).
 * @param modifier Layout modifier.
 * @param style Typography token, `DsTheme.typography.body` by default.
 * @param color A `DsTheme.colors` token; `null` inherits the container's content color (inside buttons).
 * @param maxLines Truncates with an ellipsis beyond this number of lines.
 * @sample com.sotopatrick.thedroidkit.ds.components.DsTextPreview
 */
@DsComponent(category = "text", replaces = ["androidx.compose.material3.Text"])
@Composable
fun DsText(
    text: String,
    modifier: Modifier = Modifier,
    style: TextStyle = DsTheme.typography.body,
    color: Color? = DsTheme.colors.onSurface,
    maxLines: Int = Int.MAX_VALUE,
) {
    Text(
        text = text,
        modifier = modifier,
        style = style,
        color = color ?: LocalContentColor.current,
        maxLines = maxLines,
        overflow = TextOverflow.Ellipsis,
    )
}

@Preview
@Composable
internal fun DsTextPreview() {
    DsTheme {
        Column(verticalArrangement = Arrangement.spacedBy(DsTheme.spacing.sm)) {
            DsText(text = "Mes commandes", style = DsTheme.typography.title)
            DsText(
                text = "Delivered on March 12",
                style = DsTheme.typography.caption,
                color = DsTheme.colors.onSurfaceVariant,
            )
        }
    }
}
