package com.radiantiraq.armor

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Runs on an emulator in CI. The debug build talks to the stand-in API on the host (10.0.2.2:3199),
 * which keeps every report it gets for the host-side check (tests/agent/check-android.mjs).
 */
@RunWith(AndroidJUnit4::class)
class ArmorTest {
    private val ctx = InstrumentationRegistry.getInstrumentation().targetContext

    @Test
    fun everyCheckGivesItsFacts() {
        val r = Checks.collect(ctx, Checks.ALL + "not-a-check")
        val c = r.getJSONObject("checks")
        for (k in Checks.ALL) assertTrue("missing $k (skipped: ${r.getJSONObject("skipped")})", c.has(k) || r.getJSONObject("skipped").has(k))
        assertFalse(c.has("not-a-check"))
        assertEquals("android", r.getString("os"))
        assertTrue(c.getJSONObject("system").getString("patch").matches(Regex("\\d{4}-\\d{2}-\\d{2}")))
        assertTrue(c.getJSONObject("lock").has("secure"))
        assertTrue(c.getJSONObject("apps").getInt("total_user_apps") >= 0)
        val lan = c.getJSONObject("lan")
        assertEquals("10.0.2.0/24", lan.getString("subnet"))
        // The emulator's gateway is the host machine, where the stand-in API and the pretend router page listen.
        val devices = lan.getJSONArray("devices")
        val gw = (0 until devices.length()).map { devices.getJSONObject(it) }.firstOrNull { it.getBoolean("gateway") }
        assertNotNull("the gateway was not found: $lan", gw)
        assertEquals("10.0.2.2", gw!!.getString("ip"))
    }

    @Test
    fun pairCheckAgainAndRemove() {
        Runner.remove(ctx)
        assertEquals("bad_code", Runner.pair(ctx, "SHORT").error)
        val r = Runner.pair(ctx, "TEST-CODE")
        assertTrue("pairing failed: ${r.error}", r.ok)
        assertNotNull(Runner.token(ctx))
        assertEquals(1, Runner.lastCounts(ctx)!![0])
        assertTrue(Runner.lastFindings(ctx).length() > 0)
        val again = Runner.checkNow(ctx)
        assertTrue("check now failed: ${again.error}", again.ok)
        assertTrue(Runner.poll(ctx).ok)
        Runner.remove(ctx)
        assertNull(Runner.token(ctx))
    }
}
