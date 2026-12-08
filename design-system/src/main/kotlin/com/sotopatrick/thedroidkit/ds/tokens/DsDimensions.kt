package com.sotopatrick.thedroidkit.ds.tokens

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.sotopatrick.thedroidkit.ds.annotations.DsTokens

/** Spacing scale (4-point grid). Read with `DsTheme.spacing.<name>` for paddings, gaps and offsets. */
@Immutable
@DsTokens(category = "spacing", accessor = "DsTheme.spacing")
data class DsSpacing(
    /** Gap between an icon and its label. */
    val xs: Dp = 4.dp,
    /** Gap between related elements (label and field, chips). */
    val sm: Dp = 8.dp,
    /** Default inner padding of cards and list items. */
    val md: Dp = 16.dp,
    /** Gap between sections; horizontal screen padding. */
    val lg: Dp = 24.dp,
    /** Top/bottom screen margins, hero spacing. */
    val xl: Dp = 32.dp,
)

/** Corner shapes. Read with `DsTheme.shapes.<name>`. */
@Immutable
@DsTokens(category = "shape", accessor = "DsTheme.shapes")
data class DsShapes(
    /** Chips, small badges, text fields. */
    val small: Shape = RoundedCornerShape(8.dp),
    /** Buttons and cards. */
    val medium: Shape = RoundedCornerShape(12.dp),
    /** Bottom sheets and dialogs. */
    val large: Shape = RoundedCornerShape(20.dp),
)

/** Component sizes that must stay consistent across screens. Read with `DsTheme.sizes.<name>`. */
@Immutable
@DsTokens(category = "size", accessor = "DsTheme.sizes")
data class DsSizes(
    /** Minimum touch target (accessibility). */
    val minTouchTarget: Dp = 48.dp,
    /** Standard icon size. */
    val icon: Dp = 24.dp,
    /** Hairline borders and dividers. */
    val border: Dp = 1.dp,
)
