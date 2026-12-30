package com.example.inspectiondemo.data

import android.content.Context
import java.util.Locale

enum class AppLanguage(val tag: String) {
    English("en"),
    Chinese("zh-CN");

    val locale: Locale get() = Locale.forLanguageTag(tag)
}

/** Remembers the chosen language. Until somebody chooses, the app is in English on every phone. */
class LanguageStore(context: Context) {
    private val preferences = context.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    var current: AppLanguage
        get() {
            val saved = preferences.getString(KEY, null)
            return AppLanguage.entries.firstOrNull { it.tag == saved } ?: AppLanguage.English
        }
        set(value) = preferences.edit().putString(KEY, value.tag).apply()

    companion object {
        const val NAME = "language"
        private const val KEY = "tag"
    }
}
