package com.example.inspectiondemo.ui

import androidx.annotation.StringRes
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.inspectiondemo.R
import com.example.inspectiondemo.domain.ParcelCase
import com.example.inspectiondemo.domain.WeightComparison
import kotlin.math.max
import kotlin.math.min

@Composable
fun WeightPanel(parcel: ParcelCase) {
    Panel {
        PanelTitle(stringResource(R.string.weight_title))
        WeightLine(R.string.weight_sent, parcel.sentGrams, parcel.returnedGrams, false, "weight.sent")
        WeightLine(R.string.weight_returned, parcel.returnedGrams, parcel.sentGrams, true, "weight.returned")
        Row(
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            ResultBadge(parcel.comparison, size = 52.dp)
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = resultText(parcel.comparison),
                    modifier = Modifier.testTag("weight.result"),
                    fontWeight = FontWeight.Bold,
                    style = MaterialTheme.typography.headlineSmall,
                )
                details(parcel).forEach {
                    Text(stringResource(it), color = Palette.InkSoft, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}

/** Says what was measured. It never names a cause or blames anybody. */
@StringRes
private fun details(parcel: ParcelCase): List<Int> = buildList {
    val readsZero = parcel.sentGrams == 0 || parcel.returnedGrams == 0
    when (parcel.comparison) {
        WeightComparison.Missing -> add(R.string.detail_missing)
        WeightComparison.Equal -> add(R.string.detail_equal)
        is WeightComparison.Less -> if (!readsZero) add(R.string.detail_less)
        is WeightComparison.More -> if (!readsZero) add(R.string.detail_more)
    }
    if (readsZero) add(R.string.detail_zero)
    if (parcel.comparison is WeightComparison.Less || parcel.comparison is WeightComparison.More) {
        add(R.string.detail_neutral)
    }
}

@Composable
fun resultText(comparison: WeightComparison): String = when (comparison) {
    WeightComparison.Missing -> stringResource(R.string.result_missing)
    WeightComparison.Equal -> stringResource(R.string.result_equal)
    is WeightComparison.Less -> stringResource(R.string.result_less, comparison.grams)
    is WeightComparison.More -> stringResource(R.string.result_more, comparison.grams)
}

@Composable
fun ResultBadge(comparison: WeightComparison, size: Dp, spoken: String? = null) {
    Box(
        modifier = Modifier.size(size).background(MaterialTheme.colorScheme.primaryContainer, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            painter = painterResource(
                when (comparison) {
                    WeightComparison.Missing -> R.drawable.ic_unknown
                    WeightComparison.Equal -> R.drawable.ic_equal
                    is WeightComparison.Less -> R.drawable.ic_less
                    is WeightComparison.More -> R.drawable.ic_more
                },
            ),
            contentDescription = spoken,
            modifier = Modifier.size(size * 0.56f),
            tint = MaterialTheme.colorScheme.primary,
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun WeightLine(@StringRes label: Int, grams: Int?, other: Int?, showDifference: Boolean, tag: String) {
    Column(
        modifier = Modifier.semantics(mergeDescendants = true) {}.testTag(tag),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(stringResource(label), color = Palette.InkSoft, style = MaterialTheme.typography.bodyLarge)
            Text(
                text = if (grams == null) {
                    stringResource(R.string.weight_no_reading)
                } else {
                    stringResource(R.string.weight_grams, grams)
                },
                fontWeight = FontWeight.Bold,
                style = MaterialTheme.typography.titleMedium,
            )
        }
        WeightBar(grams, other, showDifference, Modifier.fillMaxWidth().height(18.dp))
    }
}

/**
 * One weight as a bar. Both bars of a case share a scale, and the hatched piece is the difference.
 * A missing reading is an empty dashed bar, so it never looks like a real 0 g.
 */
@Composable
fun WeightBar(grams: Int?, other: Int?, showDifference: Boolean, modifier: Modifier = Modifier) {
    val accent = MaterialTheme.colorScheme.primary
    Canvas(modifier) {
        if (grams == null) {
            drawMissingReading()
            return@Canvas
        }
        val full = max(1, max(grams, other ?: 0)).toFloat()
        val bar = Path().apply {
            addRoundRect(RoundRect(0f, 0f, size.width, size.height, CornerRadius(size.height / 2)))
        }
        clipPath(bar) {
            drawRect(Palette.Line.copy(alpha = 0.55f))
            drawRect(Palette.Kraft, size = Size(size.width * grams / full, size.height))
            if (showDifference && other != null && other != grams) {
                drawDifference(size.width * min(grams, other) / full, size.width * max(grams, other) / full, accent)
            }
            if (grams == 0) drawRect(Palette.Ink, size = Size(5.dp.toPx(), size.height))
        }
    }
}

private fun DrawScope.drawMissingReading() {
    val line = 1.5.dp.toPx()
    val radius = CornerRadius((size.height - line) / 2)
    val outline = Path().apply {
        addRoundRect(RoundRect(line / 2, line / 2, size.width - line / 2, size.height - line / 2, radius))
    }
    val dashes = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 5.dp.toPx()))
    drawPath(outline, Palette.InkSoft, style = Stroke(line, pathEffect = dashes))
}

private fun DrawScope.drawDifference(from: Float, to: Float, accent: Color) = clipRect(left = from, right = to) {
    drawRect(Color.White)
    val gap = 7.dp.toPx()
    var x = from - size.height
    while (x < to) {
        drawLine(accent, Offset(x, size.height), Offset(x + size.height, 0f), 2.dp.toPx())
        x += gap
    }
    drawRect(accent, Offset(from, 0f), Size(2.dp.toPx(), size.height))
}
