package app.dsh.mobile.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LinuxExtensionRulesTest {
    private val ubuntu = LinuxRootfsCatalog.Family.UBUNTU
    private val alpine = LinuxRootfsCatalog.Family.ALPINE

    private fun ext(
        id: String,
        packages: List<String>,
        versions: List<ExtensionManager.ExtVersion> = emptyList(),
        bins: List<String> = emptyList(),
    ) = ExtensionManager.Extension(
        id = id,
        name = id,
        category = "test",
        desc = "",
        bins = bins,
        packages = packages,
        versions = versions,
    )

    @Test
    fun ubuntuVersionNamesMapToNoblePackages() {
        assertEquals(listOf("openjdk-8-jdk"), LinuxExtensionBridge.packagesOf(listOf("openjdk8"), ubuntu))
        assertEquals(listOf("openjdk-11-jdk"), LinuxExtensionBridge.packagesOf(listOf("openjdk11"), ubuntu))
        assertEquals(listOf("openjdk-17-jdk"), LinuxExtensionBridge.packagesOf(listOf("openjdk17"), ubuntu))
        assertEquals(listOf("openjdk-21-jdk"), LinuxExtensionBridge.packagesOf(listOf("openjdk21"), ubuntu))
        assertEquals(listOf("clang-15"), LinuxExtensionBridge.packagesOf(listOf("clang15"), ubuntu))
        assertEquals(listOf("clang-18"), LinuxExtensionBridge.packagesOf(listOf("clang18"), ubuntu))
        assertEquals(listOf("php8.3"), LinuxExtensionBridge.packagesOf(listOf("php83"), ubuntu))
    }

    @Test
    fun alpineKeepsVersionedPackagesAndUbuntuMarksMissingVersions() {
        assertEquals(listOf("clang20", "php84"), LinuxExtensionBridge.packagesOf(listOf("clang20", "php84"), alpine))
        assertEquals(listOf("openjdk17"), LinuxExtensionBridge.packagesOf(listOf("openjdk17"), alpine))

        val php = ext(
            "php", listOf("php"),
            versions = listOf(
                ExtensionManager.ExtVersion("php82", "PHP 8.2", listOf("php82")),
                ExtensionManager.ExtVersion("php83", "PHP 8.3", listOf("php83")),
                ExtensionManager.ExtVersion("php84", "PHP 8.4", listOf("php84")),
            ),
        )
        assertNotNull(LinuxExtensionBridge.unavailableReason(php, ubuntu, "php82"))
        assertNull(LinuxExtensionBridge.unavailableReason(php, ubuntu, "php83"))
        assertNotNull(LinuxExtensionBridge.unavailableReason(php, ubuntu, "php84"))
        assertNull(LinuxExtensionBridge.unavailableReason(php, alpine, "php84"))
        assertEquals("php82", LinuxExtensionBridge.partialNote(
            ext("x", listOf("curl"), versions = listOf(ExtensionManager.ExtVersion("v", "v", listOf("php82", "curl")))),
            ubuntu, "v",
        ))
    }

    @Test
    fun healthUsesPartialVersionAndMissingBins() {
        val clang = ext(
            "clang", listOf("clang", "make"), bins = listOf("clang"),
            versions = listOf(ExtensionManager.ExtVersion("clang18", "Clang 18", listOf("clang-18", "lld-18"))),
        )
        val partial = LinuxExtensionBridge.health(
            listOf(clang), ubuntu,
            installed = mapOf("clang-18" to "1"),
        ).single()
        assertEquals(EntryState.PARTIAL, partial.entry)
        assertEquals("clang18", partial.repairVersionId)
        assertEquals(listOf("lld-18"), partial.missingPackages)
        assertFalse(partial.ok)

        // Complete by package DB but the declared executable is missing.
        val brokenBin = LinuxExtensionBridge.health(
            listOf(clang), ubuntu,
            installed = mapOf("clang-18" to "1", "lld-18" to "1"),
            missingBins = mapOf("clang" to listOf("clang-18")),
        ).single()
        assertEquals(EntryState.COMPLETE, brokenBin.entry)
        assertEquals(listOf("clang-18"), brokenBin.missingBins)
        assertFalse(brokenBin.ok)
    }

    @Test
    fun versionPlanPartialPrefersSelection() {
        val inv = listOf(
            VersionPresence(null, listOf("a", "b"), 0),
            VersionPresence("v1", listOf("a", "b", "c"), 3),
            VersionPresence("v2", listOf("d", "e"), 1),
            VersionPresence("v3", listOf("f", "g", "h"), 2),
        )
        assertEquals("v3", ExtensionVersionPlan.partial(inv)?.versionId)
        assertEquals("v2", ExtensionVersionPlan.partial(inv, "v2")?.versionId)
        assertEquals(listOf("c"), ExtensionVersionPlan.missingPackages(inv[1].packages, mapOf("a" to "", "b" to "")))
        assertTrue(ExtensionVersionPlan.switchBlocked(inv, listOf("x")))
        assertFalse(ExtensionVersionPlan.switchBlocked(inv, listOf("a", "b", "c")))
    }
}
