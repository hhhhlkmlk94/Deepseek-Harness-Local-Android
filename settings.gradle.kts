pluginManagement {
    repositories {
        google()
        // GitHub Actions shares Maven Central egress IPs and intermittently
        // receives HTTP 429.  The Google-hosted Central mirror serves the same
        // coordinates without that rate limit.
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositories {
        google()
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
        // 真 PTY 终端（对齐 DSHA）：Termux 拆出的 terminal-view / terminal-emulator
        // （com.termux.termux-app，Apache 2.0）发布在 JitPack。
        maven { url = uri("https://jitpack.io") }
    }
}

rootProject.name = "dsh-android"
include(":app")
