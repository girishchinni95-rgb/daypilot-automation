package com.daypilot.app

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

class MailNotificationListener : NotificationListenerService() {
    private val mailPackages = setOf(
        "com.google.android.gm",
        "com.microsoft.office.outlook",
        "com.yahoo.mobile.client.android.mail"
    )

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName !in mailPackages) return
        val extras = sbn.notification.extras ?: return
        val sender = extras.getString(Notification.EXTRA_TITLE) ?: return
        val snippet = extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString()
            ?: extras.getCharSequence(Notification.EXTRA_TEXT)?.toString()
            ?: ""

        val result = MailTriageEngine.classify(sender, "", snippet)
        DayPilotStore.addLog(this, "MAIL", result.category, sender, snippet)

        when (result.category) {
            "IMPORTANT" -> {
                DayPilotStore.notify(
                    this,
                    DayPilotStore.CH_IMPORTANT,
                    (System.currentTimeMillis() and 0xFFFF).toInt(),
                    "IMPORTANT MAIL: $sender",
                    snippet.ifBlank { "Open your inbox to review this urgent message." }
                )
            }
            "SPAM", "UNIMPORTANT" -> {
                // Dismiss low-priority/spam notification shade clutter (actual Gmail Trash runs via Apps Script/IMAP!)
                cancelNotification(sbn.key)
            }
        }
    }
}
