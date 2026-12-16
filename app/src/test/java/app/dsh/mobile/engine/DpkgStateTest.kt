package app.dsh.mobile.engine

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DpkgStateTest {
    @Test
    fun detectsAllIncompleteDpkgStates() {
        listOf(
            "half-installed", "unpacked", "half-configured",
            "triggers-awaited", "triggers-pending",
        ).forEach { state ->
            assertTrue(
                "expected pending: $state",
                DpkgState.isPendingStatusLine("Status: install ok $state"),
            )
        }
    }

    @Test
    fun ignoresHealthyRemovedAbsentAndMetadataLines() {
        assertFalse(DpkgState.isPendingStatusLine("Status: install ok installed"))
        assertFalse(DpkgState.isPendingStatusLine("Status: deinstall ok config-files"))
        assertFalse(DpkgState.isPendingStatusLine("Status: unknown ok not-installed"))
        assertFalse(DpkgState.isPendingStatusLine("Package: python3"))
        assertFalse(DpkgState.isPendingStatusLine("Version: 1.0"))
        assertFalse(DpkgState.hasPending(sequenceOf("Package: x", "Status: install ok installed")))
    }

    @Test
    fun hasPendingStreamsUntilFirstBrokenPackage() {
        val lines = sequenceOf(
            "Package: a", "Status: install ok installed", "",
            "Package: b", "Status: install ok half-configured",
        )
        assertTrue(DpkgState.hasPending(lines))
    }
}
