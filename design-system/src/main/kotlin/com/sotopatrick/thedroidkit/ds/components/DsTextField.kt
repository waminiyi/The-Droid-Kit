package com.sotopatrick.thedroidkit.ds.components

import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import com.sotopatrick.thedroidkit.ds.annotations.DsComponent
import com.sotopatrick.thedroidkit.ds.theme.DsTheme

/**
 * Single-line text input with label and error message.
 *
 * @usage Forms. Show validation errors through [error] after the user leaves the field or submits.
 * @avoid Using the placeholder as the only label (accessibility).
 * @param value Current text (state hoisted in the ViewModel's UiState).
 * @param onValueChange Called on each edit.
 * @param label Visible label, also read by screen readers.
 * @param modifier Layout modifier.
 * @param error Error message; non-null switches the field to the error state.
 * @param enabled False to make the field read-only and dimmed.
 * @param keyboardOptions Keyboard type and IME action (e.g. `KeyboardType.Email`, `ImeAction.Next`).
 * @sample com.sotopatrick.thedroidkit.ds.components.DsTextFieldPreview
 */
@DsComponent(
    category = "input",
    replaces = ["androidx.compose.material3.TextField", "androidx.compose.material3.OutlinedTextField"],
)
@Composable
fun DsTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    error: String? = null,
    enabled: Boolean = true,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier,
        enabled = enabled,
        singleLine = true,
        isError = error != null,
        label = { DsText(text = label, style = DsTheme.typography.label, color = null) },
        supportingText = error?.let { message ->
            {
                DsText(text = message, style = DsTheme.typography.caption, color = DsTheme.colors.error)
            }
        },
        keyboardOptions = keyboardOptions,
        shape = DsTheme.shapes.small,
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = DsTheme.colors.primary,
            unfocusedBorderColor = DsTheme.colors.outline,
            errorBorderColor = DsTheme.colors.error,
        ),
    )
}

@Preview
@Composable
internal fun DsTextFieldPreview() {
    DsTheme {
        DsTextField(value = "jane@", onValueChange = {}, label = "Email", error = "Adresse email invalide")
    }
}
