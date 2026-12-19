plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The signing key comes from CI secrets. Without it the release build is left unsigned (pull requests).
val keystore: String? = System.getenv("ARMOR_KEYSTORE")

android {
    namespace = "com.radiantiraq.armor"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.radiantiraq.armor"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "API", "\"https://armor-api.radiant-iraq.com\"")
        buildConfigField("String", "CONSOLE", "\"https://armor.radiant-iraq.com/#devices\"")
    }
    buildFeatures { buildConfig = true }

    signingConfigs {
        if (keystore != null) {
            create("release") {
                storeFile = file(keystore)
                storeType = "pkcs12"
                storePassword = System.getenv("ARMOR_KEYSTORE_PASSWORD")
                keyAlias = "armor"
                keyPassword = System.getenv("ARMOR_KEYSTORE_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            if (keystore != null) signingConfig = signingConfigs.getByName("release")
        }
        debug {
            // The emulator in CI talks to a stand-in API on the host machine.
            buildConfigField("String", "API", "\"http://10.0.2.2:3199\"")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    lint {
        abortOnError = true
        checkReleaseBuilds = true
        // A security check must see every app: that is what QUERY_ALL_PACKAGES is for.
        disable += setOf("QueryAllPackagesPermission", "SetTextI18n", "OldTargetApi", "GradleDependency", "AndroidGradlePluginVersion", "NewerVersionAvailable")
    }
}

dependencies {
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("junit:junit:4.13.2")
}
