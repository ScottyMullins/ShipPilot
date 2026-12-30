package com.example.inspectiondemo

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import com.example.inspectiondemo.ui.Palette
import org.junit.Assert.assertTrue
import org.junit.Test

/** Every text colour must reach 4.5 : 1 on its background, the usual limit for small text. */
class ContrastTest {

    @Test
    fun everyTextCanBeReadOnItsBackground() {
        val pairs = mapOf(
            "ink on paper" to (Palette.Ink to Palette.Paper),
            "ink on white" to (Palette.Ink to Color.White),
            "soft ink on paper" to (Palette.InkSoft to Palette.Paper),
            "soft ink on white" to (Palette.InkSoft to Color.White),
            "inspector on paper" to (Palette.Teal to Palette.Paper),
            "inspector on white" to (Palette.Teal to Color.White),
            "inspector on its card" to (Palette.Teal to Palette.TealSoft),
            "white on inspector button" to (Color.White to Palette.Teal),
            "reviewer on paper" to (Palette.Plum to Palette.Paper),
            "reviewer on white" to (Palette.Plum to Color.White),
            "reviewer on its card" to (Palette.Plum to Palette.PlumSoft),
            "white on reviewer button" to (Color.White to Palette.Plum),
            "failure on white" to (Palette.Brick to Color.White),
            "failure on its panel" to (Palette.Brick to Palette.BrickSoft),
            "ink on the failure panel" to (Palette.Ink to Palette.BrickSoft),
            "demo label on ink" to (Palette.KraftLight to Palette.Ink),
        )
        for ((name, colours) in pairs) {
            val (light, dark) = listOf(colours.first.luminance(), colours.second.luminance()).sortedDescending()
            val contrast = (light + 0.05f) / (dark + 0.05f)
            assertTrue("$name: $contrast", contrast >= 4.5f)
        }
    }
}
