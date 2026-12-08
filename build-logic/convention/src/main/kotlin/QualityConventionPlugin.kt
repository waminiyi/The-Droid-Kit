import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.dsl.LibraryExtension
import com.android.build.api.dsl.Lint
import io.gitlab.arturbosch.detekt.Detekt
import io.gitlab.arturbosch.detekt.extensions.DetektExtension
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.artifacts.VersionCatalogsExtension
import org.gradle.kotlin.dsl.configure
import org.gradle.kotlin.dsl.dependencies
import org.gradle.kotlin.dsl.getByType
import org.gradle.kotlin.dsl.withType

/**
 * Applies the quality harness to a module: detekt + ktlint (detekt-formatting) + Compose rules
 * + design-system rules, and Android Lint on Android modules, with machine-readable reports parsed by `./ag check`.
 */
class QualityConventionPlugin : Plugin<Project> {

    override fun apply(target: Project) = with(target) {
        pluginManager.apply("io.gitlab.arturbosch.detekt")

        extensions.configure<DetektExtension> {
            buildUponDefaultConfig = true
            parallel = true
            autoCorrect = providers.gradleProperty("detektAutoCorrect").isPresent
            config.setFrom(
                rootProject.files(
                    "config/detekt/detekt.yml",
                    "config/detekt/design-system.generated.yml",
                ),
            )
            baseline = file("detekt-baseline.xml")
        }

        // The version catalog is only registered on the root project.
        val libs = rootProject.extensions.getByType<VersionCatalogsExtension>().named("libs")
        dependencies {
            add("detektPlugins", libs.findLibrary("detekt-formatting").get())
            add("detektPlugins", libs.findLibrary("compose-rules-detekt").get())
            if (path != ":detekt-rules") {
                add("detektPlugins", project(":detekt-rules"))
            }
        }

        pluginManager.withPlugin("com.android.application") {
            extensions.configure<ApplicationExtension> { lint { agenticDefaults(target) } }
        }
        pluginManager.withPlugin("com.android.library") {
            extensions.configure<LibraryExtension> { lint { agenticDefaults(target) } }
        }

        tasks.withType<Detekt>().configureEach {
            jvmTarget = "17"
            reports {
                xml.required.set(true) // parsed by ./ag check
                sarif.required.set(true) // GitHub code scanning
                html.required.set(false)
                txt.required.set(false)
                md.required.set(false)
            }
        }
    }
}

/** Lint tuned for `./ag check fast`: only the module itself, XML report, existing issues frozen in a baseline. */
private fun Lint.agenticDefaults(project: Project) {
    checkDependencies = false
    abortOnError = true
    xmlReport = true // parsed by ./ag check
    htmlReport = false
    baseline = project.file("lint-baseline.xml") // create/refresh: ./gradlew updateLintBaseline
}
