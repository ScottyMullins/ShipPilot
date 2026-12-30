package com.example.inspectiondemo.ui

import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.hideFromAccessibility
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import com.example.inspectiondemo.DemoRole
import com.example.inspectiondemo.R

/** On a tablet lines would become too long to read, and both ends of the bar would be far from the page. */
internal val PageWidth = 960.dp

/** The frame of every page: a bar that stays in place and content that scrolls. */
@Composable
fun PageFrame(bar: @Composable () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        // On top of the page, so that cards scrolling away below never take a piece of its buttons
        Box(Modifier.zIndex(1f).widthIn(max = PageWidth + 32.dp)) { bar() }
        content()
    }
}

@Composable
fun Page(bar: @Composable () -> Unit, scrollKey: Any? = Unit, content: @Composable ColumnScope.() -> Unit) {
    val scroll = key(scrollKey) { rememberScrollState() }
    PageFrame(bar) {
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(scroll)
                .padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(
                modifier = Modifier.widthIn(max = PageWidth).fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(16.dp),
                content = content,
            )
        }
    }
}

/** The way back, the current role and the server environment. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun RoleBar(@DrawableRes backIcon: Int, backLabel: String, current: DemoRole?, onBack: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack, modifier = Modifier.size(52.dp).testTag("nav.back")) {
            Icon(painterResource(backIcon), contentDescription = backLabel, tint = Palette.Ink)
        }
        FlowRow(
            modifier = Modifier.weight(1f).padding(end = 12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(
                modifier = Modifier.align(Alignment.CenterVertically).testTag("role.current"),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    painter = painterResource(
                        if (current == DemoRole.Reviewer) R.drawable.ic_note else R.drawable.ic_frame,
                    ),
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = current.accent,
                )
                Text(
                    text = stringResource(
                        if (current == DemoRole.Reviewer) R.string.role_reviewer else R.string.role_inspector,
                    ),
                    color = current.accent,
                    style = MaterialTheme.typography.titleSmall,
                )
            }
            DemoLabel(Modifier.align(Alignment.CenterVertically))
        }
    }
}

/** Both sources are on the online simulation server. */
@Composable
fun DemoLabel(modifier: Modifier = Modifier, large: Boolean = false, color: Color = Palette.Ink) {
    Text(
        text = stringResource(R.string.demo_label),
        modifier = modifier
            .border(if (large) 3.dp else 1.5.dp, color, RoundedCornerShape(if (large) 12.dp else 8.dp))
            .padding(horizontal = if (large) 16.dp else 10.dp, vertical = if (large) 6.dp else 3.dp)
            .testTag("demo.label"),
        color = color,
        fontWeight = FontWeight.Black,
        letterSpacing = if (large) 1.sp else 0.4.sp,
        style = if (large) MaterialTheme.typography.labelLarge else MaterialTheme.typography.labelMedium,
    )
}

@Composable
fun sourceName(source: String) = stringResource(if (source == "SIM") R.string.source_sim else R.string.source_desk)

@Composable
fun stageName(stage: String): String = when (stage) {
    "WAIT" -> stringResource(R.string.stage_wait)
    "SHIPPED" -> stringResource(R.string.stage_shipped)
    "SIGNED" -> stringResource(R.string.stage_signed)
    "WAIT_RETURN" -> stringResource(R.string.stage_wait_return)
    "AFTER" -> stringResource(R.string.stage_after)
    "OPEN", "PENDING" -> stringResource(R.string.stage_open)
    "RECEIVED" -> stringResource(R.string.stage_received)
    "IN_REVIEW" -> stringResource(R.string.stage_review)
    "REVIEWED" -> stringResource(R.string.stage_reviewed)
    "DECIDED" -> stringResource(R.string.stage_decided)
    "CLOSED" -> stringResource(R.string.stage_closed)
    "CANCELLED" -> stringResource(R.string.stage_cancelled)
    "NEED_INFO", "MORE" -> stringResource(R.string.stage_more)
    "INCOMPLETE" -> stringResource(R.string.stage_incomplete)
    "READY" -> stringResource(R.string.stage_ready)
    "JUDGED" -> stringResource(R.string.stage_judged)
    "REWORK" -> stringResource(R.string.stage_rework)
    "REQUESTED" -> stringResource(R.string.stage_requested)
    "APPROVED" -> stringResource(R.string.stage_approved)
    else -> stage.ifBlank { stringResource(R.string.stage_unknown) }
}

@Composable
fun PageTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        modifier = modifier.semantics { heading() },
        fontWeight = FontWeight.Bold,
        style = MaterialTheme.typography.headlineMedium,
    )
}

@Composable
fun PanelTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        modifier = modifier.semantics { heading() },
        fontWeight = FontWeight.SemiBold,
        style = MaterialTheme.typography.titleMedium,
    )
}

@Composable
fun Panel(
    modifier: Modifier = Modifier,
    color: Color = Color.White,
    border: Color = Palette.Line,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.large,
        color = color,
        contentColor = Palette.Ink,
        border = BorderStroke(1.dp, border),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content,
        )
    }
}

/**
 * Gives a text field a name of its own for screen readers. They skip words that are scrolled out of view,
 * so the small label at the upper edge is not enough while only the rest of the field can be seen.
 */
@Composable
fun Modifier.named(@StringRes name: Int): Modifier {
    val words = stringResource(name)
    return semantics { contentDescription = words }
}

/** The label people see at the edge of a field. Screen readers already get it from the field. */
@Composable
fun FieldLabel(@StringRes name: Int) =
    Text(stringResource(name), Modifier.semantics { hideFromAccessibility() })

/** A short message that a screen reader speaks by itself when it appears or changes. */
@Composable
fun StatusLine(
    @DrawableRes icon: Int,
    text: String,
    modifier: Modifier = Modifier,
    color: Color = Palette.InkSoft,
    urgent: Boolean = false,
) {
    Row(
        modifier = modifier.semantics(mergeDescendants = true) {
            liveRegion = if (urgent) LiveRegionMode.Assertive else LiveRegionMode.Polite
        },
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(painterResource(icon), contentDescription = null, modifier = Modifier.size(20.dp), tint = color)
        Text(text, color = color, style = MaterialTheme.typography.bodyMedium)
    }
}
