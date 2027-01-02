package com.example.inspectiondemo.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import android.widget.Toast
import androidx.annotation.StringRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.example.inspectiondemo.BuildConfig
import com.example.inspectiondemo.DemoRole
import com.example.inspectiondemo.DemoState
import com.example.inspectiondemo.DemoViewModel
import com.example.inspectiondemo.R
import com.example.inspectiondemo.data.AppLanguage
import com.example.inspectiondemo.domain.Portion

private const val SAMPLE = "DEMO-A"
private val SamplePart = Portion(left = 1, top = 1, right = 2, bottom = 2)

@Composable
fun StartScreen(
    state: DemoState,
    model: DemoViewModel,
    language: AppLanguage,
    onLanguage: (AppLanguage) -> Unit,
) {
    Page(bar = { LanguageBar(language, onLanguage) }, scrollKey = state.username to state.mustChange) {
        Hero()
        if (BuildConfig.PRIVATE_SITE) {
            Panel { Text(stringResource(R.string.private_workspace)) }
        } else if (state.username.isNotEmpty()) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    stringResource(R.string.signed_in, state.username),
                    Modifier.weight(1f).testTag("account.name"),
                    style = MaterialTheme.typography.titleMedium,
                )
                OutlinedButton(model::logout, Modifier.heightIn(min = 48.dp).testTag("account.logout")) {
                    Text(stringResource(R.string.sign_out))
                }
            }
        }
        if (!BuildConfig.PRIVATE_SITE) when {
            state.username.isEmpty() || state.mustChange -> Credentials(
                state.mustChange,
                model,
                Modifier.align(Alignment.CenterHorizontally).widthIn(max = 480.dp),
            )
            state.roles.isEmpty() -> Panel {
                StatusLine(R.drawable.ic_alert, stringResource(R.string.no_roles))
            }
            else -> {
                PanelTitle(stringResource(R.string.start_title))
                RoleCards(state.roles, model::chooseRole)
            }
        }
        val context = LocalContext.current
        // No cookies, user IDs or receipt keys cross the app/browser boundary.
        OutlinedButton(
            onClick = {
                val target = (BuildConfig.API_ORIGIN + "/?business=1").toUri()
                try {
                    context.startActivity(Intent(Intent.ACTION_VIEW, target).addCategory(Intent.CATEGORY_BROWSABLE))
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(context, R.string.browser_needed, Toast.LENGTH_LONG).show()
                } catch (_: SecurityException) {
                    Toast.makeText(context, R.string.browser_needed, Toast.LENGTH_LONG).show()
                }
            },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).testTag("business.browser"),
        ) {
            Text(stringResource(R.string.business_browser))
        }
    }
}

@Composable
private fun Credentials(change: Boolean, model: DemoViewModel, modifier: Modifier) {
    val focus = LocalFocusManager.current
    var username by rememberSaveable { mutableStateOf("") }
    // Only the account name may be restored by Android. Passwords stay out of saved state.
    var current by remember(change) { mutableStateOf("") }
    var password by remember(change) { mutableStateOf("") }
    val ready = password.isNotEmpty() && (if (change) current.isNotEmpty() else username.isNotBlank())
    val submit: () -> Unit = {
        if (ready && !model.state.busy) {
            focus.clearFocus()
            if (change) model.changePassword(current, password) else model.login(username.trim(), password)
            current = ""
            password = ""
        }
    }
    Panel(modifier) {
        PanelTitle(stringResource(if (change) R.string.change_password else R.string.sign_in))
        if (change) {
            Text(stringResource(R.string.change_hint), color = Palette.InkSoft, style = MaterialTheme.typography.bodyMedium)
            PasswordField(current, { current = it }, R.string.current_password, "password.current")
        } else {
            OutlinedTextField(
                value = username,
                onValueChange = { username = it },
                modifier = Modifier.fillMaxWidth().testTag("login.username").named(R.string.username),
                label = { FieldLabel(R.string.username) },
                singleLine = true,
                shape = MaterialTheme.shapes.medium,
                keyboardOptions = KeyboardOptions(autoCorrectEnabled = false, imeAction = ImeAction.Next),
            )
        }
        PasswordField(
            password, { password = it },
            if (change) R.string.new_password else R.string.password,
            if (change) "password.new" else "login.password",
            submit,
        )
        Button(
            onClick = submit,
            enabled = ready,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .testTag(if (change) "password.submit" else "login.submit"),
        ) {
            Text(stringResource(if (change) R.string.change_password else R.string.sign_in))
        }
        if (!change) {
            OutlinedButton(
                onClick = { focus.clearFocus(); model.checkConnection() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).testTag("login.check"),
            ) { Text(stringResource(R.string.check_connection)) }
            if (model.state.connectionChecked) {
                StatusLine(R.drawable.ic_check, stringResource(R.string.connection_ok), Modifier.testTag("login.connected"))
            }
        }
    }
}

@Composable
private fun PasswordField(
    value: String,
    onChange: (String) -> Unit,
    @StringRes label: Int,
    tag: String,
    submit: (() -> Unit)? = null,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        modifier = Modifier.fillMaxWidth().testTag(tag).named(label),
        label = { FieldLabel(label) },
        singleLine = true,
        shape = MaterialTheme.shapes.medium,
        visualTransformation = PasswordVisualTransformation(),
        keyboardOptions = KeyboardOptions(
            autoCorrectEnabled = false,
            keyboardType = KeyboardType.Password,
            imeAction = if (submit == null) ImeAction.Next else ImeAction.Done,
        ),
        keyboardActions = KeyboardActions(onDone = { submit?.invoke() }),
    )
}

@Composable
private fun LanguageBar(current: AppLanguage, onLanguage: (AppLanguage) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.End,
    ) {
        Surface(
            shape = RoundedCornerShape(50),
            color = Color.White,
            border = BorderStroke(1.dp, Palette.Line),
        ) {
            Row(Modifier.selectableGroup()) {
                LanguageChoice(R.string.language_english, "language.en", current == AppLanguage.English) {
                    onLanguage(AppLanguage.English)
                }
                LanguageChoice(R.string.language_chinese, "language.zh", current == AppLanguage.Chinese) {
                    onLanguage(AppLanguage.Chinese)
                }
            }
        }
    }
}

@Composable
private fun LanguageChoice(@StringRes name: Int, tag: String, selected: Boolean, onChoose: () -> Unit) {
    Text(
        text = stringResource(name),
        modifier = Modifier
            .testTag(tag)
            .clip(RoundedCornerShape(50))
            .background(if (selected) Palette.Ink else Color.Transparent)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onChoose)
            .heightIn(min = 48.dp)
            .wrapContentHeight()
            .padding(horizontal = 18.dp, vertical = 8.dp),
        color = if (selected) Color.White else Palette.Ink,
        style = MaterialTheme.typography.labelLarge,
    )
}

@Composable
private fun Hero() {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.extraLarge,
        color = Palette.Ink,
        contentColor = Color.White,
    ) {
        BoxWithConstraints(Modifier.padding(20.dp)) {
            val roomForPicture = maxWidth - 148.dp >= widthOf(MaterialTheme.typography.headlineMedium, letters = 5.4f)
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    DemoLabel(large = true, color = Palette.KraftLight)
                    PageTitle(stringResource(R.string.app_name))
                    Text(
                        text = stringResource(R.string.demo_promise),
                        color = Color.White.copy(alpha = 0.86f),
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
                if (roomForPicture) {
                    ParcelPicture(SAMPLE, Modifier.width(136.dp).markingCorners(Color.White.copy(alpha = 0.9f)))
                }
            }
        }
    }
}

/**
 * The room a word needs, in letters as wide as they are high. It has to start from the size of the letters:
 * Android enlarges small sizes more than large ones, so a width given in sp would hardly grow.
 */
@Composable
private fun widthOf(style: TextStyle, letters: Float): Dp =
    with(LocalDensity.current) { style.fontSize.toDp() } * letters

@Composable
private fun RoleCards(roles: Set<DemoRole>, onChoose: (DemoRole) -> Unit) {
    BoxWithConstraints {
        val full = maxWidth
        if (full >= 600.dp && roles.size == 2) {
            val half = (full - 16.dp) / 2
            // Both as high as the higher one
            Row(Modifier.height(IntrinsicSize.Max), Arrangement.spacedBy(16.dp)) {
                InspectorCard(Modifier.width(half).fillMaxHeight(), half, onChoose)
                ReviewerCard(Modifier.width(half).fillMaxHeight(), half, onChoose)
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (DemoRole.Inspector in roles) InspectorCard(Modifier.fillMaxWidth(), full, onChoose)
                if (DemoRole.Reviewer in roles) ReviewerCard(Modifier.fillMaxWidth(), full, onChoose)
            }
        }
    }
}

@Composable
private fun InspectorCard(modifier: Modifier, width: Dp, onChoose: (DemoRole) -> Unit) = RoleCard(
    role = DemoRole.Inspector,
    title = R.string.role_inspector,
    hint = R.string.role_inspector_hint,
    tag = "role.inspector",
    modifier = modifier,
    width = width,
    onChoose = onChoose,
) { size ->
    ParcelPicture(SAMPLE, size.framed(), marked = SamplePart)
}

@Composable
private fun ReviewerCard(modifier: Modifier, width: Dp, onChoose: (DemoRole) -> Unit) = RoleCard(
    role = DemoRole.Reviewer,
    title = R.string.role_reviewer,
    hint = R.string.role_reviewer_hint,
    tag = "role.reviewer",
    modifier = modifier,
    width = width,
    onChoose = onChoose,
) { size ->
    Row(size, Arrangement.spacedBy(6.dp), Alignment.CenterVertically) {
        ParcelPicture(SAMPLE, Modifier.weight(1f).framed())
        ParcelPicture(SAMPLE, Modifier.weight(1f).framed(), part = SamplePart)
    }
}

private fun Modifier.framed() = clip(RoundedCornerShape(12.dp)).background(Color.White)

/** A role explained by a picture. The picture moves above the words when large text needs the width. */
@Composable
private fun RoleCard(
    role: DemoRole,
    @StringRes title: Int,
    @StringRes hint: Int,
    tag: String,
    modifier: Modifier,
    width: Dp,
    onChoose: (DemoRole) -> Unit,
    picture: @Composable (Modifier) -> Unit,
) = DemoTheme(role) {
    // Said by the card itself, so that a screen reader knows it even while its words are still below the edge
    val spoken = stringResource(title) + ", " + stringResource(hint)
    Surface(
        onClick = { onChoose(role) },
        modifier = modifier.testTag(tag).semantics { contentDescription = spoken },
        shape = MaterialTheme.shapes.large,
        color = role.accentSoft,
        contentColor = Palette.Ink,
    ) {
        val room = width - 32.dp
        val pictureWidth = if (room < 300.dp) 104.dp else 140.dp
        val textWidth = widthOf(MaterialTheme.typography.titleLarge, letters = 5.4f)
        val words = @Composable {
            Text(
                text = stringResource(title),
                color = role.accent,
                fontWeight = FontWeight.Bold,
                style = MaterialTheme.typography.titleLarge,
            )
            Text(stringResource(hint), style = MaterialTheme.typography.bodyMedium)
        }
        if (room - pictureWidth - 12.dp >= textWidth) {
            Row(
                modifier = Modifier.padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                picture(Modifier.width(pictureWidth))
                Column { words() }
            }
        } else {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                picture(Modifier.width(pictureWidth))
                Column { words() }
            }
        }
    }
}
