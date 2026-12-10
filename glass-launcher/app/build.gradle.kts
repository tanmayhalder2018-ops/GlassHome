plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.glasshome.launcher"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.glasshome.launcher"
        minSdk = 31
        targetSdk = 36
        versionCode = 15
        versionName = "2.0.1"
    }

    flavorDimensions += "device"
    productFlavors {
        create("tab") {
            dimension = "device"
            buildConfigField("boolean", "PHONE", "false")
        }
        create("phone") {
            dimension = "device"
            buildConfigField("boolean", "PHONE", "true")
        }
        // Realme 3 Pro runs Android 10, so this build also installs on Android 10 / 11.
        create("realme") {
            dimension = "device"
            minSdk = 29
            buildConfigField("boolean", "PHONE", "true")
        }
    }

    // One fixed key so every new build installs over the previous one.
    signingConfigs {
        create("shared") {
            storeFile = file("glass.keystore")
            storePassword = "android"
            keyAlias = "glass"
            keyPassword = "android"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.getByName("shared")
        }
        debug {
            signingConfig = signingConfigs.getByName("shared")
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
        // Catch any Android 12+ call that would crash on the Android 10 build.
        fatal += "NewApi"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")
}
