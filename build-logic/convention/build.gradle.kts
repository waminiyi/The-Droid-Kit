plugins {
    `kotlin-dsl`
}

dependencies {
    implementation(libs.detekt.gradlePlugin)
    compileOnly(libs.android.gradlePlugin) // AGP is already on the build classpath of an Android project
}

gradlePlugin {
    plugins {
        register("quality") {
            id = "agentic.quality"
            implementationClass = "QualityConventionPlugin"
        }
    }
}
