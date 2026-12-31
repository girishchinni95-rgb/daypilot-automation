package com.daypilot.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony

class SmsBroadcastReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return
        val messages = Telephony.Sms.Intents.getMessagesFromIntent(intent)
        if (messages.isNullOrEmpty()) return

        val sender = messages.first().originatingAddress ?: "UNKNOWN"
        val body = messages.joinToString("") { it.messageBody ?: "" }
        val res = SmsClassifier.classify(sender, body)

        val amountStr = res.amount?.let { " ₹%.2f".format(it) } ?: ""
        val label = res.category.replace("_", " ")
        DayPilotStore.addLog(context, "SMS", res.category, "$label$amountStr ($sender)", res.body)

        // Alert user on Important / Paid / Credited SMS (suppress noisy popup for Spam)
        if (res.category != SmsClassifier.SPAM) {
            DayPilotStore.notify(
                context,
                DayPilotStore.CH_SMS,
                (System.currentTimeMillis() and 0xFFFF).toInt(),
                "DayPilot SMS: $label$amountStr",
                "${res.bank ?: sender} — ${res.body.take(120)}"
            )
        }
    }
}
