package com.sotopatrick.thedroidkit.ds.tokens

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import com.sotopatrick.thedroidkit.ds.annotations.DsTokenValues
import com.sotopatrick.thedroidkit.ds.annotations.DsTokens

/** Raw palette. Internal on purpose: features only see semantic colors through [DsColorScheme]. */
internal object DsPalette {
    val Blue600 = Color(0xFF2F5BEA)
    val Blue200 = Color(0xFFAFC2FF)
    val Neutral0 = Color(0xFFFFFFFF)
    val Neutral50 = Color(0xFFF6F7F9)
    val Neutral100 = Color(0xFFE4E7EC)
    val Neutral500 = Color(0xFF667085)
    val Neutral800 = Color(0xFF1D2939)
    val Neutral900 = Color(0xFF101828)
    val Neutral950 = Color(0xFF0C111D)
    val Red600 = Color(0xFFD92D20)
    val Red300 = Color(0xFFFDA29B)
    val Green600 = Color(0xFF079455)
    val Green300 = Color(0xFF75E0A7)
}

/** Semantic colors. Read them with `DsTheme.colors.<name>`; never use raw colors in features. */
@Immutable
@DsTokens(category = "color", accessor = "DsTheme.colors")
data class DsColorScheme(
    /** Brand color: primary buttons, selected states, focused borders. */
    val primary: Color,
    /** Text and icons drawn on [primary]. */
    val onPrimary: Color,
    /** Screen and card background. */
    val surface: Color,
    /** Default text and icons on [surface]. */
    val onSurface: Color,
    /** Secondary background: input fields, chips, grouped sections. */
    val surfaceVariant: Color,
    /** Secondary text: hints, captions, metadata. */
    val onSurfaceVariant: Color,
    /** Borders and dividers. */
    val outline: Color,
    /** Errors: validation messages, destructive actions. */
    val error: Color,
    /** Text and icons drawn on [error]. */
    val onError: Color,
    /** Positive feedback: success messages, completed states. */
    val success: Color,
)

@DsTokenValues(variant = "light")
internal val LightColorScheme = DsColorScheme(
    primary = DsPalette.Blue600,
    onPrimary = DsPalette.Neutral0,
    surface = DsPalette.Neutral0,
    onSurface = DsPalette.Neutral900,
    surfaceVariant = DsPalette.Neutral50,
    onSurfaceVariant = DsPalette.Neutral500,
    outline = DsPalette.Neutral100,
    error = DsPalette.Red600,
    onError = DsPalette.Neutral0,
    success = DsPalette.Green600,
)

@DsTokenValues(variant = "dark")
internal val DarkColorScheme = DsColorScheme(
    primary = DsPalette.Blue200,
    onPrimary = DsPalette.Neutral950,
    surface = DsPalette.Neutral950,
    onSurface = DsPalette.Neutral50,
    surfaceVariant = DsPalette.Neutral900,
    onSurfaceVariant = DsPalette.Neutral100,
    outline = DsPalette.Neutral800,
    error = DsPalette.Red300,
    onError = DsPalette.Neutral950,
    success = DsPalette.Green300,
)
