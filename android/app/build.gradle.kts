plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Version nur hier ändern. versionCode wird daraus berechnet und steigt so immer mit (0.6.0 -> 600).
val appVersion = "0.6.0"

android {
    namespace = "de.highlightdesk.training"
    compileSdk = 34

    defaultConfig {
        applicationId = "de.highlightdesk.training"
        minSdk = 26
        targetSdk = 34
        versionCode = appVersion.split(".").fold(0) { acc, p -> acc * 100 + p.toInt() }
        versionName = appVersion
    }

    // Fester Schlüssel für Releases, kommt im Workflow aus den GitHub Secrets (siehe README).
    // Ohne festen Schlüssel kann Android ein Update nicht über die alte App installieren.
    val keystore = System.getenv("HD_KEYSTORE")
    signingConfigs {
        create("release") {
            if (keystore != null) {
                storeFile = file(keystore)
                storePassword = System.getenv("HD_KEYSTORE_PASS")
                keyAlias = System.getenv("HD_KEY_ALIAS")
                keyPassword = System.getenv("HD_KEY_PASS")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            if (keystore != null) signingConfig = signingConfigs.getByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    lint {
        abortOnError = false
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.documentfile:documentfile:1.0.1")
    // Eigene UVC Anbindung fuer Capture Cards, die Android nicht als Kamera meldet
    implementation("com.herohan:UVCAndroid:1.0.10")
    val camerax = "1.3.4"
    implementation("androidx.camera:camera-core:$camerax")
    implementation("androidx.camera:camera-camera2:$camerax")
    implementation("androidx.camera:camera-lifecycle:$camerax")
    implementation("androidx.camera:camera-video:$camerax")
    implementation("androidx.camera:camera-view:$camerax")

    testImplementation("junit:junit:4.13.2")
    // Echtes org.json für die Unit-Tests (in Android ist es eingebaut)
    testImplementation("org.json:json:20240303")
}
