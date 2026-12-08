package fixture.tokens

object Palette {
    val White = Color(0xFFFFFFFF)
    val Brand = Color(0xFF6650A4)
}

/** Color roles. Read with `FxTheme.colors.<name>`. */
@Immutable
@DsTokens(category = "color", accessor = "FxTheme.colors")
data class FxColors(
    /** Brand color, used for primary actions. */
    val primary: Color,
    /** Content drawn on top of [primary]. */
    val onPrimary: Color,
    /** Translucent scrim. */
    val scrim: Color,
)

@DsTokenValues("light")
val LightColors = FxColors(
    primary = Palette.Brand,
    onPrimary = Palette.White,
    scrim = Color(0x80000000),
)

@DsTokenValues("dark")
val DarkColors = FxColors(
    primary = Color(0xFFD0BCFF),
    onPrimary = Color(0xFF381E72),
    scrim = Color(0x80FFFFFF),
)

/** Spacing scale. */
@DsTokens(category = "spacing", accessor = "FxTheme.spacing")
object FxSpacing {
    /** Small gap. */
    val sm = 8.dp

    /** Medium gap. */
    val md: Dp = 16.dp

    val undocumented = 32.dp
}
