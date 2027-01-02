import java.net.URI
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

val apiOrigin = providers.gradleProperty("apiOrigin").orElse("https://localhost").get().removeSuffix("/")
val privateSite = providers.gradleProperty("customerSite").orNull
require(privateSite == null || (privateSite.matches(Regex("[0-9a-f]{32}")) &&
    apiOrigin.matches(Regex("https://[a-z0-9.-]+[.][a-z]{2,63}")))) { "Invalid customer profile" }

val origin = runCatching { URI(apiOrigin) }.getOrNull()
require(
    origin != null && origin.scheme == "https" && !origin.host.isNullOrEmpty() &&
        origin.rawUserInfo == null && origin.rawPath.isEmpty() &&
        origin.rawQuery == null && origin.rawFragment == null &&
        !apiOrigin.endsWith(':') && (origin.port == -1 || origin.port in 1..65535)
) { "apiOrigin must be an HTTPS origin with an optional port, without credentials, path, query or fragment." }

android {
    namespace = "com.example.inspectiondemo"
    compileSdk = 36
    bundle { language { enableSplit = false } }

    defaultConfig {
        applicationId = "work.shippilot.mobile" + (privateSite?.let { ".c$it" } ?: "")
        buildConfigField("boolean", "PRIVATE_SITE", (privateSite != null).toString())
        minSdk = 26
        targetSdk = 36
        versionCode = 20600
        versionName = "2.6.0"
        buildConfigField("String", "API_ORIGIN", "\"$apiOrigin\"")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // A throwaway test certificate is valid only in the loopback debug variant.
    if (apiOrigin == "https://localhost:16443") {
        sourceSets.getByName("debug") {
            manifest.srcFile("../qa/AndroidManifest.xml")
            res.srcDir("../qa/res")
        }
    }
    buildFeatures {
        buildConfig = true
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // Leaves out the encrypted list of libraries that is meant for the Play Store.
    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.foundation)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation("org.chromium.net:cronet-bundled:500.1.0")
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.startup) // only to switch one of its entries off, see AndroidManifest.xml
    constraints {
        implementation(libs.tracing)
    }

    testImplementation(libs.junit)
    testImplementation(libs.json)

    androidTestImplementation(platform(libs.compose.bom))
    androidTestImplementation(libs.compose.ui.test)
    androidTestImplementation(libs.test.core)
    androidTestImplementation(libs.test.runner)
    androidTestImplementation(libs.test.ext)
}
