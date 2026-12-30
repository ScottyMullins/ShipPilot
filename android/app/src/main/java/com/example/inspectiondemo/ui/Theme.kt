package com.example.inspectiondemo.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.example.inspectiondemo.DemoRole

/** Few colours with fixed jobs: paper and ink, the brown of a parcel, and one accent for each role. */
object Palette {
    val Ink = Color(0xFF1D2B3A)
    val InkSoft = Color(0xFF55616E)
    val Paper = Color(0xFFF7F3EA)
    val Line = Color(0xFFDDD4C3)

    val Kraft = Color(0xFFD9A55F)
    val KraftLight = Color(0xFFEBC78F)
    val KraftDark = Color(0xFFB57F3C)
    val KraftEdge = Color(0xFF7C5424)
    val Tape = Color(0xFFF8EBCD)

    val Teal = Color(0xFF0A6C68)
    val TealSoft = Color(0xFFD8ECEA)
    val Plum = Color(0xFF6A3D8F)
    val PlumSoft = Color(0xFFEADFF3)

    /** Only for "that did not work". Never for a weight difference. */
    val Brick = Color(0xFFA23B2A)
    val BrickSoft = Color(0xFFF9E4DE)
}

val DemoRole?.accent get() = if (this == DemoRole.Reviewer) Palette.Plum else Palette.Teal
val DemoRole?.accentSoft get() = if (this == DemoRole.Reviewer) Palette.PlumSoft else Palette.TealSoft

@Composable
fun DemoTheme(role: DemoRole?, content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = role.accent,
            onPrimary = Color.White,
            primaryContainer = role.accentSoft,
            onPrimaryContainer = role.accent,
            background = Palette.Paper,
            onBackground = Palette.Ink,
            surface = Color.White,
            onSurface = Palette.Ink,
            onSurfaceVariant = Palette.InkSoft,
            surfaceContainerHigh = Color.White,
            surfaceContainerHighest = Palette.Line,
            outline = Palette.InkSoft,
            outlineVariant = Palette.Line,
            error = Palette.Brick,
            onError = Color.White,
            errorContainer = Palette.BrickSoft,
            onErrorContainer = Palette.Brick,
        ),
        shapes = Shapes(
            small = RoundedCornerShape(10.dp),
            medium = RoundedCornerShape(16.dp),
            large = RoundedCornerShape(24.dp),
            extraLarge = RoundedCornerShape(28.dp),
        ),
        content = content,
    )
}
