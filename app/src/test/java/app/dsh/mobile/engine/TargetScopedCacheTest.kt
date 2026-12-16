package app.dsh.mobile.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TargetScopedCacheTest {
    @Test
    fun cachesByTargetAndExpires() {
        var now = 1_000L
        val cache = TargetScopedCache<String, String>(ttlMs = 100L, clock = { now })
        cache.put("alpine", "a")
        cache.put("ubuntu", "u")

        assertEquals("a", cache.get("alpine"))
        assertEquals("u", cache.get("ubuntu"))

        now += 99L
        assertEquals("a", cache.get("alpine"))
        now += 1L
        assertNull(cache.get("alpine"))
        assertNull(cache.get("ubuntu"))
    }

    @Test
    fun invalidationOnlyTouchesOneTarget() {
        val cache = TargetScopedCache<String, String>(ttlMs = 60_000L)
        cache.put("alpine", "a")
        cache.put("ubuntu", "u")
        cache.remove("alpine")
        assertNull(cache.get("alpine"))
        assertEquals("u", cache.get("ubuntu"))
    }
}
