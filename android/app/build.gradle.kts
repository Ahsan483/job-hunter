// The Android app: the same Python engine (bot.py, backend.py, cv.py, osutil.py from the repo root, run by
// Chaquopy) and the same React window (ui/dist, shown in a WebView). Build:
//   cd ui && npm ci && npm run build && cd ../android && gradle assembleRelease
// Signing: set JH_KEYSTORE, JH_KEYSTORE_PASSWORD, JH_KEY_ALIAS, JH_KEY_PASSWORD, or the debug key is used.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

val repo = rootDir.parentFile
val versionName = Regex("""^VERSION = "(.+)"""", RegexOption.MULTILINE)
    .find(repo.resolve("bot.py").readText())!!.groupValues[1]
val versionParts = versionName.split(".").map { it.toIntOrNull() ?: 0 } + listOf(0, 0, 0)

// The Python engine and the built window are copied in from the repo root, so there is one copy of each.
val pyDir = layout.buildDirectory.dir("jobhunter/python").get().asFile
val webDir = layout.buildDirectory.dir("jobhunter/assets").get().asFile
copy {
    from(repo) { include("bot.py", "backend.py", "cv.py", "osutil.py", "selftest.py") }
    into(pyDir)
}
check(repo.resolve("ui/dist/index.html").exists()) { "Build the window first: cd ui && npm ci && npm run build" }
delete(webDir)
copy {
    from(repo.resolve("ui/dist"))
    into(webDir.resolve("ui"))
}

android {
    namespace = "com.codeprojects.jobhunter"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.codeprojects.jobhunter"
        minSdk = 26
        targetSdk = 35
        this.versionName = versionName
        versionCode = versionParts[0] * 10000 + versionParts[1] * 100 + versionParts[2]
        // 64-bit phones (2017+) and emulators
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }

    val keystore = System.getenv("JH_KEYSTORE")
    signingConfigs {
        if (keystore != null) {
            create("release") {
                storeFile = file(keystore)
                storePassword = System.getenv("JH_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("JH_KEY_ALIAS")
                keyPassword = System.getenv("JH_KEY_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }
    sourceSets["main"].assets.srcDir(webDir)
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig { version = "3.12" }
    sourceSets { getByName("main") { srcDir(pyDir) } }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
}
