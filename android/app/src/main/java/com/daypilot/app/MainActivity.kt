package com.daypilot.app

import android.Manifest
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat

class MainActivity : AppCompatActivity() {
    private lateinit var logContainer: LinearLayout
    private lateinit var lookupResult: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        DayPilotStore.ensureChannels(this)

        val rootScroll = ScrollView(this).apply {
            setBackgroundColor(Color.parseColor("#F4F6F9"))
        }
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 48, 40, 60)
        }

        val title = TextView(this).apply {
            text = "DayPilot Automation"
            textSize = 24f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.parseColor("#0F172A"))
        }
        val sub = TextView(this).apply {
            text = "Mail Popups • Unknown Caller Name & Place • 4-Way SMS Split"
            textSize = 13f
            setTextColor(Color.parseColor("#475569"))
            setPadding(0, 6, 0, 28)
        }
        col.addView(title)
        col.addView(sub)

        // Permissions Row
        val permBtn = makeButton("1. Grant SMS / Call / Popup Permissions", "#00B386") {
            val perms = mutableListOf(
                Manifest.permission.RECEIVE_SMS,
                Manifest.permission.READ_SMS,
                Manifest.permission.READ_PHONE_STATE,
                Manifest.permission.READ_CALL_LOG
            )
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                perms.add(Manifest.permission.POST_NOTIFICATIONS)
            }
            ActivityCompat.requestPermissions(this, perms.toTypedArray(), 101)
        }
        val notifAccessBtn = makeButton("2. Enable Gmail Notification Watcher", "#2563EB") {
            startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
        col.addView(permBtn)
        col.addView(spacer(16))
        col.addView(notifAccessBtn)
        col.addView(spacer(28))

        // Caller ID Lookup Card
        val lookupHeader = sectionLabel("Unknown Caller ID Lookup")
        val numberInput = EditText(this).apply {
            hint = "Enter number (+91 98480 12345, 040..., 140...)"
            setBackgroundColor(Color.WHITE)
            setPadding(28, 24, 28, 24)
        }
        lookupResult = TextView(this).apply {
            textSize = 13f
            setTextColor(Color.parseColor("#0F172A"))
            setPadding(12, 16, 12, 12)
        }
        val lookupBtn = makeButton("Identify Name & Place", "#0F172A") {
            val raw = numberInput.text.toString().trim()
            if (raw.isNotEmpty()) {
                val info = CallerIdLookup.lookup(this, raw)
                lookupResult.text = "${info.name} [${info.spamRisk}]\nPlace: ${info.place}\nOperator: ${info.operator}\nNumber: ${info.number}"
                DayPilotStore.addLog(this, "CALL", info.spamRisk, info.name, "${info.number} • ${info.place}")
                refreshLogs()
            }
        }
        col.addView(lookupHeader)
        col.addView(numberInput)
        col.addView(spacer(12))
        col.addView(lookupBtn)
        col.addView(lookupResult)
        col.addView(spacer(28))

        // Recent Activity Feed
        col.addView(sectionLabel("Recent Automation Events (Mail / Call / SMS)"))
        val refreshBtn = makeButton("Refresh Activity Feed", "#475569") { refreshLogs() }
        col.addView(refreshBtn)
        col.addView(spacer(14))

        logContainer = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(logContainer)

        rootScroll.addView(col)
        setContentView(rootScroll)
        refreshLogs()
    }

    override fun onResume() {
        super.onResume()
        refreshLogs()
    }

    private fun refreshLogs() {
        logContainer.removeAllViews()
        val logs = DayPilotStore.getLogs(this)
        if (logs.isEmpty()) {
            logContainer.addView(TextView(this).apply {
                text = "No events yet. Grant permissions above or run a Caller ID lookup to test."
                textSize = 13f
                setTextColor(Color.parseColor("#64748B"))
                gravity = Gravity.CENTER
                setPadding(16, 28, 16, 28)
            })
            return
        }
        for (item in logs.take(25)) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundColor(Color.WHITE)
                setPadding(28, 22, 28, 22)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { setMargins(0, 0, 0, 14) }
            }
            card.addView(TextView(this).apply {
                text = "[${item.optString("kind")} • ${item.optString("category")}] ${item.optString("title")}"
                textSize = 13.5f
                setTypeface(null, Typeface.BOLD)
                setTextColor(Color.parseColor("#0F172A"))
            })
            card.addView(TextView(this).apply {
                text = item.optString("detail")
                textSize = 12f
                setTextColor(Color.parseColor("#475569"))
                setPadding(0, 6, 0, 0)
            })
            logContainer.addView(card)
        }
    }

    private fun sectionLabel(label: String): TextView = TextView(this).apply {
        text = label
        textSize = 15f
        setTypeface(null, Typeface.BOLD)
        setTextColor(Color.parseColor("#0F172A"))
        setPadding(0, 0, 0, 12)
    }

    private fun makeButton(label: String, colorHex: String, onClick: () -> Unit): Button =
        Button(this).apply {
            text = label
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor(colorHex))
            setOnClickListener { onClick() }
        }

    private fun spacer(heightPx: Int): TextView = TextView(this).apply {
        height = heightPx
    }
}
