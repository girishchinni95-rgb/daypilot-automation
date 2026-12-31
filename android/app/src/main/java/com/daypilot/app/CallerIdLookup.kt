package com.daypilot.app

import android.content.Context

data class CallerInfo(
    val number: String,
    val name: String,
    val place: String,
    val operator: String,
    val spamRisk: String // LOW | MEDIUM | HIGH
)

object CallerIdLookup {
    private val stdCodes = mapOf(
        "011" to "New Delhi, Delhi NCR",
        "022" to "Mumbai, Maharashtra",
        "033" to "Kolkata, West Bengal",
        "044" to "Chennai, Tamil Nadu",
        "040" to "Hyderabad, Telangana",
        "080" to "Bengaluru, Karnataka",
        "020" to "Pune, Maharashtra",
        "079" to "Ahmedabad, Gujarat",
        "0120" to "Noida, Uttar Pradesh",
        "0124" to "Gurugram, Haryana",
        "0141" to "Jaipur, Rajasthan",
        "0172" to "Chandigarh",
        "0261" to "Surat, Gujarat",
        "0422" to "Coimbatore, Tamil Nadu",
        "0484" to "Kochi, Kerala",
        "0522" to "Lucknow, Uttar Pradesh",
        "0612" to "Patna, Bihar",
        "0674" to "Bhubaneswar, Odisha",
        "0712" to "Nagpur, Maharashtra",
        "0731" to "Indore, Madhya Pradesh",
        "0821" to "Mysuru, Karnataka",
        "0863" to "Guntur, Andhra Pradesh",
        "0866" to "Vijayawada, Andhra Pradesh",
        "0870" to "Warangal, Telangana",
        "0877" to "Tirupati, Andhra Pradesh",
        "0891" to "Visakhapatnam, Andhra Pradesh"
    )

    private val mobileCircles = mapOf(
        "9848" to ("AP & Telangana (Hyderabad)" to "Airtel"),
        "9849" to ("AP & Telangana (Hyderabad)" to "Airtel"),
        "9949" to ("AP & Telangana" to "Airtel"),
        "9701" to ("AP & Telangana" to "Airtel"),
        "9000" to ("AP & Telangana" to "Airtel"),
        "9440" to ("AP & Telangana" to "BSNL"),
        "9845" to ("Karnataka (Bengaluru)" to "Airtel"),
        "9900" to ("Karnataka (Bengaluru)" to "Airtel"),
        "9820" to ("Mumbai, Maharashtra" to "Vi"),
        "9821" to ("Mumbai, Maharashtra" to "Airtel"),
        "9822" to ("Maharashtra & Goa" to "Vi"),
        "9810" to ("Delhi NCR" to "Airtel"),
        "9811" to ("Delhi NCR" to "Vi"),
        "9840" to ("Chennai, Tamil Nadu" to "Airtel"),
        "9842" to ("Tamil Nadu" to "Airtel"),
        "9825" to ("Gujarat" to "Vi"),
        "9846" to ("Kerala" to "Vi"),
        "9830" to ("Kolkata, West Bengal" to "Vi"),
        "9829" to ("Rajasthan" to "Airtel"),
        "9814" to ("Punjab" to "Vi")
    )

    fun normalize(raw: String): String {
        val d = raw.replace(Regex("\\D+"), "")
        if (d.isEmpty()) return raw
        return when {
            d.startsWith("0091") && d.length == 14 -> "+91${d.substring(4)}"
            d.startsWith("91") && d.length == 12 -> "+$d"
            (d.startsWith("140") || d.startsWith("160")) && d.length == 10 -> "+91$d"
            d.length == 10 && d[0] in "6789" -> "+91$d"
            d.startsWith("0") && d.length == 11 && d[1] in "6789" -> "+91${d.substring(1)}"
            raw.trim().startsWith("+") -> "+$d"
            else -> d
        }
    }

    fun lookup(context: Context, raw: String): CallerInfo {
        val norm = normalize(raw)
        DayPilotStore.findCaller(context, norm)?.let { return it }

        val digits = norm.removePrefix("+")
        val national = if (digits.startsWith("91") && digits.length == 12) digits.substring(2) else digits

        if (national.startsWith("140")) {
            return CallerInfo(norm, "Suspected Telemarketer", "India (TRAI 140 Series)", "Telemarketer", "HIGH")
        }
        if (national.startsWith("160")) {
            return CallerInfo(norm, "Official Service Call", "India (TRAI 160 Service Series)", "Bank / Service", "LOW")
        }
        if (national.startsWith("1800") || national.startsWith("1860")) {
            return CallerInfo(norm, "Toll-Free Support", "India (National Toll-Free)", "Toll-Free", "LOW")
        }

        val stdCand = if (national.startsWith("0")) national else "0$national"
        for (len in listOf(4, 3)) {
            if (stdCand.length >= len) {
                stdCodes[stdCand.substring(0, len)]?.let { place ->
                    return CallerInfo(norm, "Unknown Landline (${place.substringBefore(",")})", place, "Landline", "LOW")
                }
            }
        }

        if (national.length == 10 && national[0] in "6789") {
            val pair = mobileCircles[national.substring(0, 4)] ?: ("India Mobile Circle" to "Airtel / Jio / Vi")
            val repeated = Regex("(\\d)\\1{4,}").containsMatchIn(national)
            return CallerInfo(
                norm,
                if (repeated) "Suspicious Pattern Caller" else "Unknown Caller",
                pair.first,
                pair.second,
                if (repeated) "MEDIUM" else "LOW"
            )
        }

        return CallerInfo(norm, "Unknown Caller", if (norm.startsWith("+") && !norm.startsWith("+91")) "International" else "Location Unavailable", "Unknown", "MEDIUM")
    }
}
