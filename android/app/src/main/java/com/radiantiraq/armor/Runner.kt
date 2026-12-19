package com.radiantiraq.armor

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** Talks to Armor and keeps this phone's key. Every call here runs off the main thread. */
object Runner {
    private const val PREFS = "armor"
    private const val JOB_ID = 4201

    data class Result(val ok: Boolean, val error: String? = null, val counts: IntArray? = null)

    private fun prefs(ctx: Context) = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    fun token(ctx: Context): String? = prefs(ctx).getString("token", null)
    fun lastAt(ctx: Context): Long = prefs(ctx).getLong("last_at", 0)
    fun lastCounts(ctx: Context): IntArray? = prefs(ctx).getString("last_counts", null)?.split(',')?.mapNotNull { it.toIntOrNull() }?.toIntArray()?.takeIf { it.size == 3 }
    fun lastFindings(ctx: Context): JSONArray = try {
        JSONArray(prefs(ctx).getString("last_findings", "[]"))
    } catch (e: Exception) {
        JSONArray()
    }

    private fun call(method: String, path: String, token: String?, body: JSONObject?): Pair<Int, JSONObject?> {
        val c = URL(BuildConfig.API + path).openConnection() as HttpURLConnection
        try {
            c.requestMethod = method
            c.connectTimeout = 15_000
            c.readTimeout = 60_000
            c.setRequestProperty("Accept", "application/json")
            if (token != null) c.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val status = c.responseCode
            val text = (if (status >= 400) c.errorStream else c.inputStream)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            return status to (try { JSONObject(text) } catch (e: Exception) { null })
        } finally {
            c.disconnect()
        }
    }

    /** The code from the console turns into this phone's own key, then the first check runs. */
    fun pair(ctx: Context, code: String): Result = try {
        val body = JSONObject().put("code", code).put("os", "android").put("name", "${Build.MANUFACTURER} ${Build.MODEL}".take(60))
            .put("os_version", "Android ${Build.VERSION.RELEASE}").put("helper", BuildConfig.VERSION_NAME).put("admin", false)
        val (status, json) = call("POST", "/helper/pair", null, body)
        if (status != 201 || json == null) Result(false, json?.optString("error") ?: "http_$status")
        else {
            val token = json.getString("token")
            prefs(ctx).edit().putString("token", token).apply()
            schedule(ctx)
            runJob(ctx, token, json.getJSONObject("job"))
        }
    } catch (e: IOException) {
        Result(false, "network")
    }

    fun runJob(ctx: Context, token: String, job: JSONObject): Result {
        val checks = job.optJSONArray("checks")?.let { a -> (0 until a.length()).map { a.getString(it) } } ?: Checks.ALL
        val report = Checks.collect(ctx, checks)
        val (status, json) = call("POST", "/helper/report", token, JSONObject().put("job", job.getString("id")).put("report", report))
        if (status == 401) {
            forget(ctx)
            return Result(false, "removed")
        }
        if (status != 200 || json == null) return Result(false, json?.optString("error") ?: "http_$status")
        val c = json.getJSONObject("counts")
        val counts = intArrayOf(c.optInt("danger"), c.optInt("warn"), c.optInt("info"))
        prefs(ctx).edit().putLong("last_at", System.currentTimeMillis()).putString("last_counts", counts.joinToString(","))
            .putString("last_findings", (json.optJSONArray("findings") ?: JSONArray()).toString()).apply()
        return Result(true, counts = counts)
    }

    /** What the scheduled job does: ask Armor whether there is a check to run. */
    fun poll(ctx: Context): Result {
        val token = token(ctx) ?: return Result(false, "not_paired")
        return try {
            val (status, json) = call("GET", "/helper/job", token, null)
            when {
                status == 401 -> { forget(ctx); Result(false, "removed") }
                status != 200 || json == null -> Result(false, "http_$status")
                json.isNull("job") -> Result(true)
                else -> runJob(ctx, token, json.getJSONObject("job"))
            }
        } catch (e: IOException) {
            Result(false, "network")
        }
    }

    /** "Check now" on the phone. */
    fun checkNow(ctx: Context): Result {
        val token = token(ctx) ?: return Result(false, "not_paired")
        return try {
            val (status, json) = call("POST", "/helper/check", token, JSONObject())
            when {
                status == 401 -> { forget(ctx); Result(false, "removed") }
                status != 201 || json == null -> Result(false, json?.optString("error") ?: "http_$status")
                else -> runJob(ctx, token, json.getJSONObject("job"))
            }
        } catch (e: IOException) {
            Result(false, "network")
        }
    }

    fun remove(ctx: Context): Result {
        val token = token(ctx)
        try {
            if (token != null) call("POST", "/helper/bye", token, JSONObject())
        } catch (_: IOException) {
        }
        forget(ctx)
        return Result(true)
    }

    private fun forget(ctx: Context) {
        prefs(ctx).edit().clear().apply()
        (ctx.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler).cancel(JOB_ID)
    }

    /** Every 30 minutes, with a network, the phone asks Armor for work (a daily check, or one asked from the console). */
    fun schedule(ctx: Context) {
        val js = ctx.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler
        val info = JobInfo.Builder(JOB_ID, ComponentName(ctx, CheckJob::class.java))
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setPeriodic(30 * 60 * 1000L)
            .setPersisted(true)
            .build()
        js.schedule(info)
    }
}
