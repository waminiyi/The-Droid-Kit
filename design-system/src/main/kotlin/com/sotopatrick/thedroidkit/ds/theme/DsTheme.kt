package com.sotopatrick.thedroidkit.ds.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import com.sotopatrick.thedroidkit.ds.annotations.DsComponent
import com.sotopatrick.thedroidkit.ds.tokens.DarkColorScheme
import com.sotopatrick.thedroidkit.ds.tokens.DsColorScheme
import com.sotopatrick.thedroidkit.ds.tokens.DsShapes
import com.sotopatrick.thedroidkit.ds.tokens.DsSizes
import com.sotopatrick.thedroidkit.ds.tokens.DsSpacing
import com.sotopatrick.thedroidkit.ds.tokens.DsTypography
import com.sotopatrick.thedroidkit.ds.tokens.LightColorScheme

private val LocalDsColors = staticCompositionLocalOf { LightColorScheme }
private val LocalDsSpacing = staticCompositionLocalOf { DsSpacing() }
private val LocalDsShapes = staticCompositionLocalOf { DsShapes() }
private val LocalDsSizes = staticCompositionLocalOf { DsSizes() }
private val LocalDsTypography = staticCompositionLocalOf { DsTypography() }

/** Entry point to read design tokens from any composable: `DsTheme.colors.primary`, `DsTheme.spacing.md`… */
object DsTheme {
    val colors: DsColorScheme
        @Composable @ReadOnlyComposable
        get() = LocalDsColors.current

    val spacing: DsSpacing
        @Composable @ReadOnlyComposable
        get() = LocalDsSpacing.current

    val shapes: DsShapes
        @Composable @ReadOnlyComposable
        get() = LocalDsShapes.current

    val sizes: DsSizes
        @Composable @ReadOnlyComposable
        get() = LocalDsSizes.current

    val typography: DsTypography
        @Composable @ReadOnlyComposable
        get() = LocalDsTypography.current
}

/**
 * Root theme. Wrap every screen (and every preview) in it.
 *
 * Material 3 is configured underneath so that Material internals (ripples, selection, dialogs)
 * match the design system, but features must never read `MaterialTheme` directly.
 *
 * @usage Once at the root of the activity's `setContent`, and in each `@Preview`.
 * @avoid Nesting several DsTheme to change one color: add a semantic token instead.
 * @param darkTheme Forces the dark variant; follows the system by default.
 * @param content The UI.
 */
@DsComponent(category = "theme", replaces = ["androidx.compose.material3.MaterialTheme"])
@Composable
fun DsTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    val colors = if (darkTheme) DarkColorScheme else LightColorScheme
    val material = if (darkTheme) darkColorScheme() else lightColorScheme()
    CompositionLocalProvider(LocalDsColors provides colors) {
        MaterialTheme(
            colorScheme = material.copy(
                primary = colors.primary,
                onPrimary = colors.onPrimary,
                surface = colors.surface,
                onSurface = colors.onSurface,
                background = colors.surface,
                onBackground = colors.onSurface,
                error = colors.error,
                onError = colors.onError,
                outline = colors.outline,
            ),
            content = content,
        )
    }
}
