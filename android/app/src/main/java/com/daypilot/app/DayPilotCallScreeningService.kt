package com.daypilot.app

import android.telecom.Call
import android.telecom.CallScreeningService

class DayPilotCallScreeningService : CallScreeningService() {
    override fun onScreenCall(callDetails: Call.Details) {
        val number = callDetails.handle?.schemeSpecificPart ?: "Unknown"
        val info = CallerIdLookup.lookup(this, number)
        val riskLabel = if (info.spamRisk == "HIGH") " [LIKELY SPAM]" else ""

        DayPilotStore.addLog(
            this,
            "CALL",
            info.spamRisk,
            "${info.name}$riskLabel",
            "${info.number} • ${info.place} (${info.operator})"
        )

        DayPilotStore.notify(
            this,
            DayPilotStore.CH_CALLER,
            2001,
            "Incoming: ${info.name}$riskLabel",
            "Place: ${info.place}\nNumber: ${info.number} • ${info.operator}"
        )

        // Never block calls automatically unless user enables it; allow with notification popup
        val response = CallResponse.Builder()
            .setDisallowCall(false)
            .setRejectCall(false)
            .setSkipCallLog(false)
            .setSkipNotification(false)
            .build()
        respondToCall(callDetails, response)
    }
}
