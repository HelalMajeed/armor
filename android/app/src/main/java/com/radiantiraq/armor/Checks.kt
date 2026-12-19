package com.radiantiraq.armor

import android.app.KeyguardManager
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.provider.Settings
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.Socket
import java.util.Collections
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * The phone's checks. Each one reads settings and lists and returns facts; Armor's server turns them
 * into findings with fixes. Nothing here reads messages, photos, files or passwords, or changes anything.
 * Only names on this list run: the server can ask for checks, never send code.
 */
object Checks {
    val ALL = listOf("system", "lock", "devopts", "apps", "accessibility", "admins", "notifications", "root", "vpn", "network", "lan")
    private val STORES = setOf(
        "com.android.vending", "com.sec.android.app.samsungapps", "com.huawei.appmarket", "com.xiaomi.market", "com.xiaomi.mipicks",
        "com.oppo.market", "com.heytap.market", "com.bbk.appstore", "com.vivo.appstore", "com.amazon.venezia", "com.transsion.phonemaster",
    )
    private val LAN_PORTS = intArrayOf(21, 22, 23, 80, 443, 445, 554, 3389, 5555, 5900, 7547, 8000, 8080, 8291, 8443, 9100, 34567, 37777)

    fun collect(ctx: Context, checks: List<String>): JSONObject {
        val started = System.currentTimeMillis()
        val out = JSONObject()
        val skipped = JSONObject()
        for (c in checks) {
            if (c !in ALL) continue
            try {
                out.put(c, run(ctx, c, skipped))
            } catch (e: Exception) {
                skipped.put(c, (e.javaClass.simpleName).take(40))
            }
        }
        return JSONObject()
            .put("v", 1).put("helper", BuildConfig.VERSION_NAME).put("os", "android").put("admin", false)
            .put("checks", out).put("skipped", skipped).put("tools", JSONObject())
            .put("took_ms", System.currentTimeMillis() - started)
    }

    private fun run(ctx: Context, c: String, skipped: JSONObject): JSONObject = when (c) {
        "system" -> JSONObject()
            .put("name", "Android ${Build.VERSION.RELEASE}").put("version", Build.VERSION.RELEASE).put("sdk", Build.VERSION.SDK_INT)
            .put("patch", Build.VERSION.SECURITY_PATCH ?: "").put("model", "${Build.MANUFACTURER} ${Build.MODEL}").put("host", Build.MODEL)
        "lock" -> JSONObject().put("secure", (ctx.getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager).isDeviceSecure)
        "devopts" -> JSONObject()
            .put("dev", Settings.Global.getInt(ctx.contentResolver, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, 0) == 1)
            .put("adb", Settings.Global.getInt(ctx.contentResolver, Settings.Global.ADB_ENABLED, 0) == 1)
        "apps" -> apps(ctx)
        "accessibility" -> JSONObject().put("services", components(ctx, Settings.Secure.getString(ctx.contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES)))
        "notifications" -> notifications(ctx, skipped)
        "admins" -> {
            val dpm = ctx.getSystemService(Context.DEVICE_POLICY_SERVICE) as DevicePolicyManager
            JSONObject().put("apps", labelled(ctx, (dpm.activeAdmins ?: emptyList()).map { it.packageName }.distinct()))
        }
        "root" -> {
            val signs = listOf("/system/bin/su", "/system/xbin/su", "/sbin/su", "/system/app/Superuser.apk", "/data/adb/magisk", "/system/bin/magisk").filter { File(it).exists() }.toMutableList()
            if ((Build.TAGS ?: "").contains("test-keys")) signs.add("test-keys build")
            JSONObject().put("likely", signs.isNotEmpty()).put("signs", JSONArray(signs))
        }
        "vpn" -> {
            val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            JSONObject().put("on", cm.getNetworkCapabilities(cm.activeNetwork)?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true)
        }
        "network" -> network(ctx)
        "lan" -> lan(ctx)
        else -> JSONObject()
    }

    private fun label(pm: PackageManager, pkg: String): String = try {
        pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString()
    } catch (e: Exception) {
        pkg
    }

    private fun labelled(ctx: Context, pkgs: List<String>): JSONArray {
        val pm = ctx.packageManager
        return JSONArray(pkgs.take(30).map { JSONObject().put("pkg", it).put("label", label(pm, it)) })
    }

    private fun components(ctx: Context, setting: String?): JSONArray =
        labelled(ctx, (setting ?: "").split(':').mapNotNull { ComponentName.unflattenFromString(it)?.packageName }.distinct())

    private fun installerOf(pm: PackageManager, pkg: String): String? = try {
        if (Build.VERSION.SDK_INT >= 30) pm.getInstallSourceInfo(pkg).installingPackageName
        else @Suppress("DEPRECATION") pm.getInstallerPackageName(pkg)
    } catch (e: Exception) {
        null
    }

    private fun apps(ctx: Context): JSONObject {
        val pm = ctx.packageManager
        @Suppress("DEPRECATION")
        val all = pm.getInstalledApplications(0)
        val user = all.filter { it.flags and (ApplicationInfo.FLAG_SYSTEM or ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0 && it.packageName != ctx.packageName }
        val side = user.mapNotNull { a ->
            val inst = installerOf(pm, a.packageName)
            if (inst != null && inst in STORES) null
            else JSONObject().put("pkg", a.packageName).put("label", pm.getApplicationLabel(a).toString()).put("installer", inst ?: "")
        }
        return JSONObject().put("total_user_apps", user.size).put("sideloaded", JSONArray(side.take(100)))
    }

    /** Which apps may read notifications. Newer Android hides this list from other apps; then it is said so. */
    private fun notifications(ctx: Context, skipped: JSONObject): JSONObject = try {
        val v = Settings.Secure.getString(ctx.contentResolver, "enabled_notification_listeners")
        JSONObject().put("readable", true).put("apps", components(ctx, v))
    } catch (e: SecurityException) {
        skipped.put("notifications", "hidden_by_android")
        JSONObject().put("readable", false).put("apps", JSONArray())
    }

    private fun network(ctx: Context): JSONObject {
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val lp = cm.getLinkProperties(cm.activeNetwork)
        val gw = lp?.routes?.firstOrNull { it.isDefaultRoute && it.gateway is Inet4Address }?.gateway?.hostAddress ?: ""
        val o = JSONObject().put("gateway", gw).put("dns", JSONArray(lp?.dnsServers?.mapNotNull { it.hostAddress }?.take(6) ?: emptyList<String>())).put("hosts", JSONArray())
        if (Build.VERSION.SDK_INT >= 28 && lp != null) o.put("private_dns", lp.isPrivateDnsActive).put("private_dns_name", lp.privateDnsServerName ?: "")
        return o
    }

    /**
     * The devices on this Wi-Fi: every address of the phone's own /24 is tried on the ports that say
     * what a device is (cameras, routers, ADB, Telnet). Only private networks, never anyone else's.
     */
    private fun lan(ctx: Context): JSONObject {
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val lp = cm.getLinkProperties(cm.activeNetwork)
        val me = lp?.linkAddresses?.map { it.address }?.firstOrNull { it is Inet4Address }?.hostAddress ?: ""
        val gw = lp?.routes?.firstOrNull { it.isDefaultRoute && it.gateway is Inet4Address }?.gateway?.hostAddress ?: ""
        val private = Regex("^(10\\.|192\\.168\\.|172\\.(1[6-9]|2\\d|3[01])\\.)").containsMatchIn(me)
        if (!private) return JSONObject().put("tool", "none").put("subnet", "").put("devices", JSONArray()).put("skipped", "not_private")
        val prefix = me.substringBeforeLast('.')
        val open = Collections.synchronizedMap(HashMap<String, MutableList<Int>>())
        val pool = Executors.newFixedThreadPool(64)
        for (i in 1..254) {
            val host = "$prefix.$i"
            if (host == me) continue
            for (p in LAN_PORTS) pool.execute {
                try {
                    Socket().use { s -> s.connect(InetSocketAddress(host, p), 350); synchronized(open) { open.getOrPut(host) { mutableListOf() }.add(p) } }
                } catch (_: Exception) {
                }
            }
        }
        pool.shutdown()
        pool.awaitTermination(90, TimeUnit.SECONDS)
        val hosts = (open.keys + listOf(gw).filter { it.startsWith("$prefix.") }).distinct().sortedBy { it.substringAfterLast('.').toIntOrNull() ?: 0 }
        val devices = JSONArray()
        devices.put(JSONObject().put("ip", me).put("mac", "").put("ports", JSONArray()).put("gateway", false).put("self", true))
        for (h in hosts) devices.put(JSONObject().put("ip", h).put("mac", "").put("ports", JSONArray((open[h] ?: mutableListOf()).sorted())).put("gateway", h == gw).put("self", false))
        return JSONObject().put("tool", "native").put("subnet", "$prefix.0/24").put("devices", devices)
    }
}
