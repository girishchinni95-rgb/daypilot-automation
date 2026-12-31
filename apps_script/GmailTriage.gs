/**
 * DayPilot — Free Zero-Server Gmail Auto-Triage (Google Apps Script)
 *
 * Setup (2 minutes, 100% free):
 *   1. Open https://script.google.com and click "New Project".
 *   2. Paste this entire file and update CONFIG below.
 *   3. Click "Run" once on runDayPilotGmailTriage() to approve Gmail access.
 *   4. Go to Triggers (clock icon) -> Add Trigger -> runDayPilotGmailTriage -> Time-driven -> Every 5 minutes.
 */

var CONFIG = {
  // Policy: "safe_trash" | "preview" | "auto_clean"
  POLICY: "safe_trash",
  MAX_THREADS: 25,

  // Optional Telegram popup alert for Important mail (leave blank to skip)
  TELEGRAM_BOT_TOKEN: "",
  TELEGRAM_CHAT_ID: "",

  VIP_SENDERS: [
    "hr@", "boss@", "manager@", "alerts@hdfcbank", "alerts@icicibank",
    "alerts@sbi", "donotreply@incometax", "groww.in", "zerodha.com", "gov.in"
  ],
  IMPORTANT_KEYWORDS: [
    "urgent", "action required", "interview", "offer letter", "salary",
    "payslip", "invoice due", "statement", "security alert", "otp",
    "flight ticket", "boarding pass", "tax", "itr", "deadline"
  ],
  SPAM_KEYWORDS: [
    "congratulations you won", "claim your prize", "lottery", "jackpot",
    "pre-approved loan", "instant loan", "verify kyc now", "bit.ly/",
    "tinyurl.com/", "rummy bonus", "casino"
  ],
  UNIMPORTANT_SENDERS: [
    "newsletter@", "promo@", "promotions@", "marketing@", "offers@", "deals@", "digest@"
  ]
};

function runDayPilotGmailTriage() {
  var threads = GmailApp.search("in:inbox is:unread", 0, CONFIG.MAX_THREADS);
  var importantAlerts = [];
  var previewLabel = getOrCreateLabel_("DayPilot/ReviewTrash");
  var importantLabel = getOrCreateLabel_("DayPilot/Important");

  for (var i = 0; i < threads.length; i++) {
    var thread = threads[i];
    var msg = thread.getMessages()[thread.getMessageCount() - 1];
    var from = (msg.getFrom() || "").toLowerCase();
    var subject = msg.getSubject() || "";
    var snippet = (msg.getPlainBody() || "").substring(0, 500);
    var hay = (subject + " " + snippet).toLowerCase();

    var isVip = CONFIG.VIP_SENDERS.some(function(v) { return from.indexOf(v) !== -1; });
    var isImp = CONFIG.IMPORTANT_KEYWORDS.some(function(k) { return hay.indexOf(k) !== -1; });
    var isSpam = CONFIG.SPAM_KEYWORDS.some(function(k) { return hay.indexOf(k) !== -1; });
    var isPromo = CONFIG.UNIMPORTANT_SENDERS.some(function(u) { return from.indexOf(u) !== -1; }) || hay.indexOf("unsubscribe") !== -1;

    if (isSpam && !isVip) {
      if (CONFIG.POLICY === "preview") {
        thread.addLabel(previewLabel);
      } else {
        thread.moveToTrash();
      }
    } else if (isVip || isImp) {
      thread.addLabel(importantLabel);
      thread.markImportant();
      importantAlerts.push("• " + msg.getFrom() + ": " + subject);
    } else if (isPromo) {
      if (CONFIG.POLICY === "preview") {
        thread.addLabel(previewLabel);
      } else if (CONFIG.POLICY === "auto_clean") {
        thread.moveToArchive();
      } else {
        thread.moveToTrash();
      }
    }
  }

  if (importantAlerts.length > 0 && CONFIG.TELEGRAM_BOT_TOKEN && CONFIG.TELEGRAM_CHAT_ID) {
    sendTelegram_(
      "DayPilot Important Mail (" + importantAlerts.length + "):\n" + importantAlerts.join("\n")
    );
  }
}

function getOrCreateLabel_(name) {
  return GmailApp.getUserLabelByName(name) || GmailApp.createLabel(name);
}

function sendTelegram_(text) {
  var url = "https://api.telegram.org/bot" + CONFIG.TELEGRAM_BOT_TOKEN + "/sendMessage";
  UrlFetchApp.fetch(url, {
    method: "post",
    payload: { chat_id: CONFIG.TELEGRAM_CHAT_ID, text: text },
    muteHttpExceptions: true
  });
}
