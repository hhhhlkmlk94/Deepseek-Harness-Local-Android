package app.dsh.mobile.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ExtensionOperationCoordinatorTest {
    @Test
    fun duplicateBeginIsRejectedUntilOwnerEnds() {
        val id = "unit-duplicate-${System.nanoTime()}"
        val token = ExtensionOperationCoordinator.begin(id, "linux", "v1")
        assertNotNull(token)
        assertTrue(ExtensionOperationCoordinator.isRunning(id))
        assertNull(ExtensionOperationCoordinator.begin(id, "linux", "v1"))

        // A different owner token must not release the running operation.
        ExtensionOperationCoordinator.end(id, "wrong-token")
        assertTrue(ExtensionOperationCoordinator.isRunning(id))

        ExtensionOperationCoordinator.end(id, token)
        assertFalse(ExtensionOperationCoordinator.isRunning(id))
        assertEquals(0, ExtensionOperationCoordinator.snapshot().keys.count { it == id })
    }

    @Test
    fun updateStoresOnlyOwnerLine() {
        val id = "unit-update-${System.nanoTime()}"
        val token = ExtensionOperationCoordinator.begin(id, "linux")!!
        ExtensionOperationCoordinator.update(id, "first", token)
        ExtensionOperationCoordinator.update(id, "wrong", "not-the-token")
        assertEquals("first", ExtensionOperationCoordinator.snapshot()[id]?.lastLine)
        ExtensionOperationCoordinator.end(id, token)
    }
}
