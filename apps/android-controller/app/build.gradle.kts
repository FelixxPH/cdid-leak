plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "id.lixlabs.cdidfreecam"
    compileSdk = 34

    defaultConfig {
        applicationId = "id.lixlabs.cdidfreecam"
        minSdk = 24
        targetSdk = 34
        versionCode = 4
        versionName = "1.0.3"
    }

    signingConfigs {
        create("release") {
            val ksPath = project.findProperty("CDID_KEYSTORE_PATH") as String?
            if (!ksPath.isNullOrBlank()) {
                storeFile = file(ksPath)
                storePassword = (project.findProperty("CDID_KEYSTORE_PASS") as String?) ?: "cdidfreecam-local"
                keyAlias = (project.findProperty("CDID_KEY_ALIAS") as String?) ?: "cdidfreecam"
                keyPassword = (project.findProperty("CDID_KEY_PASS") as String?) ?: "cdidfreecam-local"
                enableV2Signing = true
                enableV3Signing = true
            }
        }
    }

    buildTypes {
        release {
            val ksPath = project.findProperty("CDID_KEYSTORE_PATH") as String?
            signingConfig = if (!ksPath.isNullOrBlank()) {
                signingConfigs.getByName("release")
            } else {
                signingConfigs.getByName("debug")
            }
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        viewBinding = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
}
