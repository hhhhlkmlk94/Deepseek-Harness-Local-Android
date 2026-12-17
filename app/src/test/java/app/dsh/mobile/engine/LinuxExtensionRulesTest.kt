package app.dsh.mobile.engine

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class LinuxExtensionRulesTest {
    private val ubuntu = LinuxRootfsCatalog.Family.UBUNTU

    private fun rv(
        id: String,
        label: String,
        packages: List<String>,
        unavailable: String? = null,
        install: List<String> = emptyList(),
        verify: List<String> = emptyList(),
    ) = LinuxExtensionBridge.RecipeVersion(id, label, packages, install, verify, unavailable)

    private fun rc(
        id: String,
        packages: List<String>,
        versions: List<LinuxExtensionBridge.RecipeVersion> = emptyList(),
        partial: List<String> = emptyList(),
        unavailable: String? = null,
        install: List<String> = emptyList(),
        verify: List<String> = emptyList(),
        bins: List<String> = emptyList(),
        requires: List<String> = emptyList(),
        version: String = "",
        remove: List<String> = emptyList(),
    ) = LinuxExtensionBridge.Recipe(id, packages, requires, versions, install, verify, bins, partial, unavailable, version, remove)

    private fun ext(
        id: String,
        packages: List<String> = emptyList(),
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

    @Before
    fun loadFixture() {
        LinuxExtensionBridge.installTestRecipes(
            mapOf(
                "openjdk-17" to rc(
                    "openjdk-17", listOf("openjdk-17-jdk"),
                    versions = listOf(
                        rv("openjdk8", "OpenJDK 8", listOf("openjdk-8-jdk"),
                            install = listOf("apt-get -d install openjdk-8-jdk"),
                            verify = listOf("dpkg-query openjdk-8-jdk")),
                        rv("openjdk11", "OpenJDK 11", listOf("openjdk-11-jdk")),
                        rv("openjdk17", "OpenJDK 17", listOf("openjdk-17-jdk")),
                        rv("openjdk21", "OpenJDK 21", listOf("openjdk-21-jdk")),
                    ),
                    install = listOf("apt-get -d install openjdk-17-jdk"),
                    verify = listOf("dpkg-query openjdk-17-jdk"),
                ),
                "php" to rc(
                    "php", listOf("php"),
                    versions = listOf(
                        rv("php82", "PHP 8.2", emptyList(), "PHP 8.2 is not packaged by Ubuntu 24.04"),
                        rv("php83", "PHP 8.3", listOf("php8.3"),
                            install = listOf("apt-get -d install php8.3"),
                            verify = listOf("dpkg-query php8.3")),
                        rv("php84", "PHP 8.4", emptyList(), "PHP 8.4 is not packaged by Ubuntu 24.04"),
                    ),
                    install = listOf("apt-get -d install php"),
                    verify = listOf("dpkg-query php"),
                ),
                "clang" to rc(
                    "clang", listOf("clang", "make", "libc6-dev"),
                    versions = listOf(
                        rv("clang18", "Clang 18", listOf("clang-18", "lld-18"),
                            install = listOf("apt-get -d install clang-18 lld-18"),
                            verify = listOf("dpkg-query clang-18 lld-18")),
                    ),
                    install = listOf("apt-get -d install clang make libc6-dev"),
                    verify = listOf("dpkg-query clang make libc6-dev"),
                ),
                "android-buildtools" to rc(
                    "android-buildtools", listOf("aapt", "apksigner", "gradle"),
                    partial = listOf("aapt2", "d8"),
                    install = listOf("apt-get -d install aapt apksigner gradle"),
                    verify = listOf("dpkg-query aapt apksigner gradle"),
                    bins = listOf("aapt", "apksigner", "gradle"),
                ),
                "jadx" to rc(
                    "jadx", listOf("dsh-script:jadx"),
                    requires = listOf("curl", "unzip"),
                    install = listOf("curl -fsSL -o /opt/jadx.zip URL"),
                    verify = listOf("command -v jadx"),
                    remove = listOf("rm -rf /opt/jadx"),
                    bins = listOf("jadx"),
                    version = "1.5.7",
                ),
                "zig" to rc("zig", emptyList(), unavailable = "not packaged in Ubuntu 24.04"),
            )
        )
    }
    @After fun clearFixture() = LinuxExtensionBridge.clearTestRecipes()

    @Test
    fun versionPackagesComeFromUbuntuRecipe() {
        val jdk = ext("openjdk-17", listOf("openjdk-17"))
        assertEquals(listOf("openjdk-17-jdk"), LinuxExtensionBridge.packagesOf(jdk, null, ubuntu))
        assertEquals(listOf("openjdk-8-jdk"), LinuxExtensionBridge.packagesOf(jdk, "openjdk8", ubuntu))
        assertEquals(listOf("openjdk-21-jdk"), LinuxExtensionBridge.packagesOf(jdk, "openjdk21", ubuntu))
        assertEquals(listOf("apt-get -d install openjdk-8-jdk"), LinuxExtensionBridge.installCommands(jdk, "openjdk8"))
        assertEquals(listOf("dpkg-query openjdk-8-jdk"), LinuxExtensionBridge.verifyCommands(jdk, "openjdk8"))
    }

    @Test
    fun unavailableVersionAndPartialEntryAreReported() {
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

        val build = ext("android-buildtools", listOf("aapt", "aapt2", "apksigner", "gradle", "d8"))
        assertEquals("aapt2, d8", LinuxExtensionBridge.partialNote(build, ubuntu))
        assertNotNull(LinuxExtensionBridge.unavailableReason(ext("zig"), ubuntu))
        assertNull(LinuxExtensionBridge.unavailableReason(build, ubuntu))
    }

    @Test
    fun healthUsesPartialVersionAndMissingBins() {
        val clang = ext(
            "clang", listOf("clang", "make", "libc6-dev"), bins = listOf("clang"),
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
    fun scriptRecipeExposesCommandMetadata() {
        val jadx = ext("jadx", listOf("dsh-script:jadx"), bins = listOf("jadx"))
        assertNull(LinuxExtensionBridge.unavailableReason(jadx, ubuntu))
        assertEquals(listOf("dsh-script:jadx"), LinuxExtensionBridge.resolvePackages(jadx, null, ubuntu))
        assertEquals(listOf("curl -fsSL -o /opt/jadx.zip URL"), LinuxExtensionBridge.installCommands(jadx))
        assertEquals(listOf("command -v jadx"), LinuxExtensionBridge.verifyCommands(jadx))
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
