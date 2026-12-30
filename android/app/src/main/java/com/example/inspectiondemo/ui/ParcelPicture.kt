package com.example.inspectiondemo.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import com.example.inspectiondemo.domain.PICTURE_COLUMNS
import com.example.inspectiondemo.domain.PICTURE_ROWS
import com.example.inspectiondemo.domain.Portion

/** The drawing is 400 x 300 units, so one marking cell is 100 x 100. */
private const val CELL = 100f

private val WholePicture = Portion(0, 0, PICTURE_COLUMNS - 1, PICTURE_ROWS - 1)

/**
 * A drawn parcel, made of shapes only. No photo is involved.
 *
 * @param part the part to show, enlarged to fill the picture
 * @param marked a part to outline
 * @param fades whether the rest fades, so that the marked part stands out
 * @param spoken what a screen reader says, or null when the picture only decorates
 */
@Composable
fun ParcelPicture(
    reference: String,
    modifier: Modifier = Modifier,
    part: Portion = WholePicture,
    marked: Portion? = null,
    fades: Boolean = true,
    showCells: Boolean = false,
    spoken: String? = null,
) {
    val measurer = rememberTextMeasurer()
    val accent = MaterialTheme.colorScheme.primary
    val meaning = if (spoken == null) {
        Modifier
    } else {
        Modifier.semantics {
            contentDescription = spoken
            role = Role.Image
        }
    }
    Canvas(modifier.aspectRatio(part.columns.toFloat() / part.rows).then(meaning)) {
        val zoom = size.width / (part.columns * CELL)
        clipRect {
            withTransform({
                scale(zoom, zoom, pivot = Offset.Zero)
                translate(-part.left * CELL, -part.top * CELL)
            }) {
                drawParcel(reference, measurer)
            }
        }
        if (showCells) drawCells()
        marked?.let { drawMark(it, accent, fades) }
    }
}

private fun DrawScope.drawParcel(reference: String, measurer: TextMeasurer) {
    drawOval(Palette.Ink.copy(alpha = 0.10f), topLeft = Offset(58f, 246f), size = Size(290f, 34f))

    val front = shape(70f to 112f, 272f to 112f, 272f to 262f, 70f to 262f)
    val top = shape(70f to 112f, 128f to 58f, 330f to 58f, 272f to 112f)
    val side = shape(272f to 112f, 330f to 58f, 330f to 206f, 272f to 262f)
    drawPath(front, Palette.Kraft)
    drawPath(top, Palette.KraftLight)
    drawPath(side, Palette.KraftDark)

    // Tape over the top and down the front, with a torn end
    drawPath(shape(154f to 112f, 188f to 112f, 246f to 58f, 212f to 58f), Palette.Tape)
    drawPath(
        shape(154f to 112f, 188f to 112f, 188f to 152f, 179.5f to 145f, 171f to 152f, 162.5f to 145f, 154f to 152f),
        Palette.Tape,
    )
    listOf(front, top, side).forEach { drawPath(it, Palette.KraftEdge.copy(alpha = 0.55f), style = Stroke(1.6f)) }

    // Two arrows: this side up
    for (x in listOf(92f, 116f)) {
        line(Palette.KraftEdge, 4f, x to 240f, x to 208f)
        line(Palette.KraftEdge, 4f, x - 8f to 217f, x to 208f)
        line(Palette.KraftEdge, 4f, x + 8f to 217f, x to 208f)
    }
    line(Palette.KraftEdge, 4f, 82f to 249f, 126f to 249f)

    // Label: the last character of the reference, two lines of "text" and a bar code
    drawRect(Color.White, Offset(192f, 168f), Size(70f, 80f))
    drawRect(Palette.KraftEdge.copy(alpha = 0.35f), Offset(192f, 168f), Size(70f, 80f), style = Stroke(1.2f))
    val letter = measurer.measure(
        reference.takeLast(1),
        TextStyle(color = Palette.Ink, fontSize = 34f.toSp(), fontWeight = FontWeight.Black),
    )
    drawText(letter, topLeft = Offset(212f - letter.size.width / 2f, 194f - letter.size.height / 2f))
    line(Palette.InkSoft, 3f, 230f to 184f, 254f to 184f)
    line(Palette.InkSoft, 3f, 230f to 194f, 248f to 194f)
    line(Palette.InkSoft, 3f, 230f to 204f, 254f to 204f)
    var x = 199f
    for (width in listOf(3f, 1.5f, 4f, 2f, 1.5f, 5f, 2f, 3f, 1.5f, 4f, 2f)) {
        drawRect(Palette.Ink, Offset(x, 218f), Size(width, 22f))
        x += width + 2.6f
    }

    // A small crease, in a different place on each parcel, so that there is something to mark
    val crease = Creases[(reference.lastOrNull()?.code ?: 0) % Creases.size]
    line(Palette.KraftEdge, 2.4f, crease.x - 11f to crease.y + 7f, crease.x - 2f to crease.y - 9f)
    line(Palette.KraftEdge, 2.4f, crease.x - 1f to crease.y + 10f, crease.x + 8f to crease.y - 7f)
    line(Palette.KraftEdge, 2.4f, crease.x + 9f to crease.y + 8f, crease.x + 15f to crease.y - 3f)
}

private val Creases = listOf(
    Offset(98f, 136f),
    Offset(236f, 138f),
    Offset(100f, 178f),
    Offset(300f, 150f),
    Offset(282f, 78f),
)

/** Drawn as one path, because Android 8 shows single dashed lines as solid ones. */
private fun DrawScope.drawCells() {
    val lines = Path().apply {
        for (column in 1 until PICTURE_COLUMNS) {
            val x = size.width * column / PICTURE_COLUMNS
            moveTo(x, 0f)
            lineTo(x, size.height)
        }
        for (row in 1 until PICTURE_ROWS) {
            val y = size.height * row / PICTURE_ROWS
            moveTo(0f, y)
            lineTo(size.width, y)
        }
    }
    val dashes = PathEffect.dashPathEffect(floatArrayOf(5.dp.toPx(), 5.dp.toPx()))
    drawPath(lines, Palette.Ink.copy(alpha = 0.28f), style = Stroke(1.dp.toPx(), pathEffect = dashes))
}

private fun DrawScope.drawMark(portion: Portion, accent: Color, fades: Boolean) {
    val cell = Size(size.width / PICTURE_COLUMNS, size.height / PICTURE_ROWS)
    val area = Rect(
        left = portion.left * cell.width,
        top = portion.top * cell.height,
        right = (portion.right + 1) * cell.width,
        bottom = (portion.bottom + 1) * cell.height,
    )
    if (fades) {
        // Above, below, left and right of the marked part
        val veil = Color.White.copy(alpha = 0.62f)
        drawRect(veil, Offset.Zero, Size(size.width, area.top))
        drawRect(veil, Offset(0f, area.bottom), Size(size.width, size.height - area.bottom))
        drawRect(veil, Offset(0f, area.top), Size(area.left, area.height))
        drawRect(veil, Offset(area.right, area.top), Size(size.width - area.right, area.height))
    }

    val line = 3.dp.toPx()
    val inner = area.deflate(line)
    drawRect(Color.White, inner.topLeft, inner.size, style = Stroke(line * 2))
    drawRect(accent, inner.topLeft, inner.size, style = Stroke(line))
}

/** The four corners of a camera frame, as on the app icon. */
fun Modifier.markingCorners(color: Color): Modifier = drawWithContent {
    drawContent()
    val length = 15.dp.toPx()
    val inset = 3.dp.toPx()
    val corners = Path().apply {
        for ((x, wayX) in listOf(inset to length, size.width - inset to -length)) {
            for ((y, wayY) in listOf(inset to length, size.height - inset to -length)) {
                moveTo(x, y + wayY)
                lineTo(x, y)
                lineTo(x + wayX, y)
            }
        }
    }
    drawPath(corners, color, style = Stroke(3.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
}

private fun shape(vararg points: Pair<Float, Float>) = Path().apply {
    points.forEachIndexed { index, (x, y) -> if (index == 0) moveTo(x, y) else lineTo(x, y) }
    close()
}

private fun DrawScope.line(color: Color, width: Float, from: Pair<Float, Float>, to: Pair<Float, Float>) =
    drawLine(color, Offset(from.first, from.second), Offset(to.first, to.second), width, StrokeCap.Round)
