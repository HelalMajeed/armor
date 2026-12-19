package com.radiantiraq.armor

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.text.InputFilter
import android.text.InputType
import android.text.format.DateUtils
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.util.Locale

/** One screen: connect with the console's code, then see the last check and check again. Plain views, no libraries. */
class MainActivity : Activity() {
    private lateinit var root: LinearLayout
    private var busy = false
    private var message: String? = null

    private val lime = Color.parseColor("#C4FF00")
    private val paper = Color.parseColor("#ECECE7")
    private val red = Color.parseColor("#FF2B3A")
    private val amber = Color.parseColor("#FFB300")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(28), dp(20), dp(28)) }
        setContentView(ScrollView(this).apply { setBackgroundColor(paper); addView(root) })
        render()
        handle(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handle(intent)
    }

    override fun onResume() {
        super.onResume()
        if (!busy) render()
    }

    /** armor://pair?code=ABCD-2345, from "Open in the Armor app" in the console on this phone. */
    private fun handle(intent: Intent?) {
        val data = intent?.data ?: return
        if (data.scheme == "armor" && data.host == "pair") {
            val code = data.getQueryParameter("code") ?: return
            if (Runner.token(this) == null) connect(code)
        }
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun text(s: String, size: Float = 16f, bold: Boolean = false, color: Int = Color.BLACK): TextView = TextView(this).apply {
        text = s
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
        setPadding(0, dp(6), 0, dp(6))
        textAlignment = View.TEXT_ALIGNMENT_VIEW_START
    }

    private fun button(s: String, solid: Boolean, onClick: () -> Unit): Button = Button(this).apply {
        text = s
        isAllCaps = false
        setTextColor(Color.BLACK)
        setBackgroundColor(if (solid) lime else Color.WHITE)
        isEnabled = !busy
        setOnClickListener { onClick() }
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) }
    }

    private fun render() {
        root.removeAllViews()
        root.addView(text("ARMOR", 34f, true))
        root.addView(text(getString(R.string.tagline), 18f, true))
        val token = Runner.token(this)
        if (token == null) {
            root.addView(text(getString(R.string.what), 15f))
            root.addView(text(getString(R.string.code_label), 15f, true))
            val input = EditText(this).apply {
                hint = getString(R.string.code_hint)
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                filters = arrayOf(InputFilter.LengthFilter(12), InputFilter.AllCaps())
                textSize = 26f
                typeface = Typeface.MONOSPACE
                gravity = Gravity.CENTER
                setBackgroundColor(Color.WHITE)
                setPadding(dp(12), dp(12), dp(12), dp(12))
                textDirection = View.TEXT_DIRECTION_LTR
                contentDescription = getString(R.string.code_label)
            }
            root.addView(input)
            root.addView(button(if (busy) getString(R.string.connecting) else getString(R.string.connect), true) { connect(input.text.toString()) })
            root.addView(text(getString(R.string.never_commands), 13f, color = Color.DKGRAY))
        } else {
            root.addView(text(getString(R.string.connected), 16f))
            val at = Runner.lastAt(this)
            root.addView(text(getString(R.string.last_check, if (at > 0) DateUtils.getRelativeTimeSpanString(at).toString() else getString(R.string.never)), 15f))
            Runner.lastCounts(this)?.let { c ->
                root.addView(text(getString(R.string.counts, c[0], c[1], c[2]), 17f, true, if (c[0] > 0) red else Color.BLACK))
            }
            val findings = Runner.lastFindings(this)
            val ar = Locale.getDefault().language == "ar"
            for (i in 0 until findings.length()) {
                val f = findings.optJSONObject(i) ?: continue
                val title = f.optJSONObject("title") ?: JSONObject()
                val line = text((if (ar) title.optString("ar") else title.optString("en")).ifEmpty { title.optString("en") }, 15f)
                line.setPadding(dp(10), dp(8), dp(10), dp(8))
                line.setBackgroundColor(when (f.optString("level")) { "danger" -> red; "warn" -> amber; else -> Color.WHITE })
                (line.layoutParams as? LinearLayout.LayoutParams)?.topMargin = dp(4)
                root.addView(line)
            }
            root.addView(button(if (busy) getString(R.string.checking) else getString(R.string.check_now), true) { work { Runner.checkNow(this) } })
            root.addView(button(getString(R.string.open_console), false) { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(BuildConfig.CONSOLE))) })
            root.addView(button(getString(R.string.remove), false) { work { Runner.remove(this).also { message = getString(R.string.removed) } } })
        }
        message?.let { root.addView(text(it, 15f, true)) }
    }

    private fun connect(raw: String) {
        val code = raw.uppercase(Locale.ROOT).replace(Regex("[^A-Z0-9]"), "")
        if (code.length != 8) {
            message = getString(R.string.err_code)
            render()
            return
        }
        work { Runner.pair(this, code) }
    }

    private fun work(task: () -> Runner.Result) {
        if (busy) return
        busy = true
        message = null
        render()
        Thread {
            val r = task()
            runOnUiThread {
                busy = false
                if (!r.ok) message = when (r.error) {
                    "bad_code" -> getString(R.string.err_code)
                    "wrong_os" -> getString(R.string.err_os)
                    "network" -> getString(R.string.err_net)
                    "slow_down" -> getString(R.string.err_slow)
                    "removed" -> getString(R.string.removed)
                    else -> getString(R.string.err_other, r.error ?: "?")
                }
                render()
            }
        }.start()
    }
}
