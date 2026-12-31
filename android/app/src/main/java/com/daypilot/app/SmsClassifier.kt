package com.daypilot.app

import java.util.Locale

data class SmsSplitResult(
    val sender: String,
    val body: String,
    val category: String, // SPAM | TRANSACTION | AMOUNT_PAID | AMOUNT_CREDITED
    val amount: Double? = null,
    val bank: String? = null
)

object SmsClassifier {
    const val SPAM = "SPAM"
    const val TRANSACTION = "TRANSACTION"
    const val AMOUNT_PAID = "AMOUNT_PAID"
    const val AMOUNT_CREDITED = "AMOUNT_CREDITED"

    private val amountRegex = Regex("(?:INR|RS\\.?|₹)\\s*([0-9][0-9,]*(?:\\.[0-9]{1,2})?)", RegexOption.IGNORE_CASE)
    private val spamRegexes = listOf(
        Regex("\\b(?:won|winner|jackpot|lottery|prize)\\b", RegexOption.IGNORE_CASE),
        Regex("\\b(?:instant|pre[- ]?approved)\\s+(?:personal\\s+)?loan\\b", RegexOption.IGNORE_CASE),
        Regex("\\b(?:click\\s+here|claim\\s+now|tap\\s+link)\\b", RegexOption.IGNORE_CASE),
        Regex("\\b(?:bit\\.ly|tinyurl\\.com|cutt\\.ly|rb\\.gy)\\b", RegexOption.IGNORE_CASE),
        Regex("kyc\\s+(?:blocked|suspended|expired).{0,35}(?:http|click|verify)", RegexOption.IGNORE_CASE),
        Regex("\\b(?:rummy|casino|betting|bonus\\s+rs|flash\\s+sale|mega\\s+sale|coupon)\\b", RegexOption.IGNORE_CASE)
    )
    private val otpRegex = Regex(
        "\\b(?:otp|one[- ]time\\s+password|do\\s+not\\s+share|failed|declined|insufficient\\s+balance|mandate\\s+(?:created|registered)|autopay\\s+created|card\\s+limit)\\b",
        RegexOption.IGNORE_CASE
    )
    private val paidRegex = Regex(
        "\\b(?:debited|paid\\s+(?:to|via|at|rs|inr|₹)|sent\\s+(?:rs|inr|₹)|spent|withdrawn|purchased?|deducted|charged|transfer\\s+to|transferred\\s+to)\\b",
        RegexOption.IGNORE_CASE
    )
    private val creditedRegex = Regex(
        "\\b(?:credited|received\\s+(?:rs|inr|₹|payment)|deposited|refund(?:ed)?|cashback|salary|dividend|reversed)\\b",
        RegexOption.IGNORE_CASE
    )
    private val bankRegexes = listOf(
        "HDFC Bank" to Regex("\\bHDFC\\b", RegexOption.IGNORE_CASE),
        "ICICI Bank" to Regex("\\bICICI\\b", RegexOption.IGNORE_CASE),
        "SBI" to Regex("\\bSBI\\b", RegexOption.IGNORE_CASE),
        "Axis Bank" to Regex("\\bAXIS\\b", RegexOption.IGNORE_CASE),
        "Kotak Bank" to Regex("\\bKOTAK\\b", RegexOption.IGNORE_CASE),
        "Paytm" to Regex("\\bPAYTM\\b", RegexOption.IGNORE_CASE),
        "PhonePe" to Regex("\\bPHONEPE\\b", RegexOption.IGNORE_CASE)
    )

    fun classify(sender: String, body: String): SmsSplitResult {
        val text = body.trim()
        val combined = "$sender $text"
        val bank = bankRegexes.firstOrNull { it.second.containsMatchIn(combined) }?.first
        val amount = amountRegex.find(text)?.groupValues?.getOrNull(1)?.replace(",", "")?.toDoubleOrNull()
        val spamHits = spamRegexes.count { it.containsMatchIn(text) }
        val lower = text.lowercase(Locale.ROOT)

        if (spamHits > 0 && (bank == null || spamHits >= 2 || lower.contains("bit.ly") || lower.contains("tinyurl"))) {
            return SmsSplitResult(sender, text, SPAM, null, null)
        }
        if (otpRegex.containsMatchIn(text)) {
            return SmsSplitResult(sender, text, TRANSACTION, amount, bank)
        }
        if (paidRegex.containsMatchIn(text)) {
            return SmsSplitResult(sender, text, AMOUNT_PAID, amount, bank)
        }
        if (creditedRegex.containsMatchIn(text)) {
            return SmsSplitResult(sender, text, AMOUNT_CREDITED, amount, bank)
        }
        return if (bank != null || amount != null) {
            SmsSplitResult(sender, text, TRANSACTION, amount, bank)
        } else if (Regex("offer|sale|discount|free|http", RegexOption.IGNORE_CASE).containsMatchIn(text)) {
            SmsSplitResult(sender, text, SPAM, null, null)
        } else {
            SmsSplitResult(sender, text, TRANSACTION, null, null)
        }
    }
}
