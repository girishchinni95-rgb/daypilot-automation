package com.daypilot.app

import java.util.Locale

data class MailAlert(
    val sender: String,
    val subject: String,
    val snippet: String,
    val category: String // IMPORTANT | UNIMPORTANT | SPAM
)

object MailTriageEngine {
    private val vipSenders = listOf("hr", "bank", "hdfc", "icici", "sbi", "income tax", "incometax", "groww", "zerodha", "gov.in")
    private val importantKeywords = listOf("urgent", "action required", "interview", "offer", "salary", "payslip", "invoice", "statement", "security alert", "otp", "flight", "boarding", "tax", "itr", "deadline")
    private val spamKeywords = listOf("won", "lottery", "jackpot", "prize", "instant loan", "pre-approved loan", "verify kyc now", "bit.ly", "tinyurl", "rummy", "casino")

    fun classify(sender: String, subject: String, snippet: String): MailAlert {
        val hay = "$sender $subject $snippet".lowercase(Locale.ROOT)
        val hasSpam = spamKeywords.any { hay.contains(it) }
        val isVip = vipSenders.any { sender.lowercase(Locale.ROOT).contains(it) }
        val isImp = importantKeywords.any { hay.contains(it) }

        val category = when {
            hasSpam && !isVip -> "SPAM"
            isVip || isImp -> "IMPORTANT"
            else -> "UNIMPORTANT"
        }
        return MailAlert(sender, subject, snippet, category)
    }
}
