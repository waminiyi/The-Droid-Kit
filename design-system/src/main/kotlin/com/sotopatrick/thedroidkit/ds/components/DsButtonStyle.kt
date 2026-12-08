package com.sotopatrick.thedroidkit.ds.components

/** Visual emphasis of a [DsButton]. */
enum class DsButtonStyle {
    /** Main action of the screen. At most one per screen. */
    Primary,

    /** Alternative action next to a primary one. */
    Secondary,

    /** Low-emphasis action (cancel, "learn more"). */
    Tertiary,
}
