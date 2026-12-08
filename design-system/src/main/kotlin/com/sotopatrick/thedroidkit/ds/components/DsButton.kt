package com.sotopatrick.thedroidkit.ds.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import com.sotopatrick.thedroidkit.ds.annotations.DsComponent
import com.sotopatrick.thedroidkit.ds.theme.DsTheme

/**
 * Action button with three emphasis levels.
 *
 * @usage One Primary for the main action of a screen; Secondary for alternatives; Tertiary for low-emphasis actions.
 * @usage Set `loading = true` while the action runs instead of disabling the button.
 * @avoid Two Primary buttons on the same screen.
 * @avoid Using it for navigation inside a paragraph of text.
 * @param text Label, sentence case, ≤ 25 characters.
 * @param onClick Called on tap; ignored while [loading] or disabled.
 * @param modifier Layout modifier (width, padding from `DsTheme.spacing`).
 * @param style Emphasis level, see [DsButtonStyle].
 * @param enabled False when the action is impossible (e.g. invalid form).
 * @param loading Shows a progress indicator in place of the label.
 * @sample com.sotopatrick.thedroidkit.ds.components.DsButtonPreview
 */
@DsComponent(
    category = "action",
    replaces = [
        "androidx.compose.material3.Button",
        "androidx.compose.material3.OutlinedButton",
        "androidx.compose.material3.TextButton",
        "androidx.compose.material3.ElevatedButton",
        "androidx.compose.material3.FilledTonalButton",
    ],
)
@Composable
fun DsButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    style: DsButtonStyle = DsButtonStyle.Primary,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    val sized = modifier.heightIn(min = DsTheme.sizes.minTouchTarget)
    val action = { if (!loading) onClick() }
    val content: @Composable () -> Unit = {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(DsTheme.sizes.icon),
                strokeWidth = DsTheme.sizes.border * 2,
            )
        } else {
            DsText(text = text, style = DsTheme.typography.label, color = null)
        }
    }
    when (style) {
        DsButtonStyle.Primary -> Button(
            onClick = action,
            modifier = sized,
            enabled = enabled,
            shape = DsTheme.shapes.medium,
            colors = ButtonDefaults.buttonColors(
                containerColor = DsTheme.colors.primary,
                contentColor = DsTheme.colors.onPrimary,
            ),
        ) { content() }

        DsButtonStyle.Secondary -> OutlinedButton(
            onClick = action,
            modifier = sized,
            enabled = enabled,
            shape = DsTheme.shapes.medium,
            border = BorderStroke(DsTheme.sizes.border, DsTheme.colors.outline),
        ) { content() }

        DsButtonStyle.Tertiary -> TextButton(
            onClick = action,
            modifier = sized,
            enabled = enabled,
            shape = DsTheme.shapes.medium,
        ) { content() }
    }
}

@Preview
@Composable
internal fun DsButtonPreview() {
    DsTheme {
        Column(verticalArrangement = Arrangement.spacedBy(DsTheme.spacing.sm)) {
            DsButton(text = "Continuer", onClick = {})
            DsButton(text = "Annuler", onClick = {}, style = DsButtonStyle.Tertiary)
            DsButton(text = "Envoyer", onClick = {}, loading = true)
        }
    }
}
