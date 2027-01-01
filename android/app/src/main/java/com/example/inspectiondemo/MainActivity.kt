package com.example.inspectiondemo

import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import android.content.Context
import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.inspectiondemo.data.AppLanguage
import com.example.inspectiondemo.data.LanguageStore
import com.example.inspectiondemo.ui.DemoApp

class MainActivity : ComponentActivity() {

    private val languages by lazy { LanguageStore(applicationContext) }

    private val model: DemoViewModel by viewModels {
        viewModelFactory {
            initializer {
                DemoViewModel().also { it.vault=DraftStore(applicationContext) }
            }
        }
    }

    /** Applies the language chosen in the app. Everything else, such as text size, still follows the phone. */
    override fun attachBaseContext(newBase: Context) {
        super.attachBaseContext(newBase)
        applyOverrideConfiguration(
            Configuration().apply {
                fontScale = 0f // 0 means "not set here"
                setLocale(languages.current.locale)
            },
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val darkIcons = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
        enableEdgeToEdge(statusBarStyle = darkIcons, navigationBarStyle = darkIcons)
        super.onCreate(savedInstanceState)
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        setContent {
            DemoApp(model = model, language = languages.current, onLanguage = ::changeLanguage)
        }
    }

    private var monitor: kotlinx.coroutines.Job? = null
    override fun onStart() {
        super.onStart()
        model.foreground()
        monitor = lifecycleScope.launch { model.observeLink() }
    }
    override fun onStop() {
        monitor?.cancel()
        if (!isChangingConfigurations) model.background()
        super.onStop()
    }

    private fun changeLanguage(chosen: AppLanguage) {
        if (chosen == languages.current) return
        languages.current = chosen
        recreate()
    }
}
