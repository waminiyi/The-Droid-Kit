package com.sotopatrick.thedroidkit.ds.tokens

import androidx.compose.runtime.Immutable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import com.sotopatrick.thedroidkit.ds.annotations.DsTokens

/** Text styles. Read with `DsTheme.typography.<name>`, usually through `DsText(style = …)`. */
@Immutable
@DsTokens(category = "typography", accessor = "DsTheme.typography")
data class DsTypography(
    /** Screen titles. One per screen. */
    val title: TextStyle = TextStyle(fontSize = 24.sp, lineHeight = 32.sp, fontWeight = FontWeight.SemiBold),
    /** Section headers inside a screen. */
    val heading: TextStyle = TextStyle(fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold),
    /** Default body text. */
    val body: TextStyle = TextStyle(fontSize = 16.sp, lineHeight = 24.sp),
    /** Labels of buttons, tabs and fields. */
    val label: TextStyle = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.Medium),
    /** Captions, hints, metadata. Use with `DsTheme.colors.onSurfaceVariant`. */
    val caption: TextStyle = TextStyle(fontSize = 12.sp, lineHeight = 16.sp),
)
