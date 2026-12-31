"""Smart Email Triage & Policy Engine for DayPilot.

Supports 3 cleanup policies:
  - safe_trash : Move Spam & Unimportant mail to Trash (30-day recovery), alert on Important.
  - preview    : Dry-run queue; flag recommendations without deleting/moving anything.
  - auto_clean : Move Spam to Trash/Delete immediately, archive Unimportant, alert on Important.

Zero external dependencies (pure Python 3.12 stdlib).
"""
from __future__ import annotations

import email
import email.header
import imaplib
import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


DEFAULT_RULES: Dict[str, List[str]] = {
    "vip_senders": [
        "hr@",
        "boss@",
        "manager@",
        "ceo@",
        "alerts@hdfcbank",
        "alerts@icicibank",
        "alerts@sbi",
        "donotreply@incometax",
        "noreply@epfindia",
        "groww.in",
        "zerodha.com",
        "gov.in",
        "nic.in",
        "uidai",
        "razorpay",
    ],
    "important_keywords": [
        "urgent",
        "action required",
        "interview",
        "offer letter",
        "salary",
        "payslip",
        "invoice due",
        "payment due",
        "statement",
        "security alert",
        "password changed",
        "new sign-in",
        "tax",
        "itr",
        "otp",
        "flight ticket",
        "boarding pass",
        "booking confirmed",
        "medical",
        "hospital",
        "deadline",
        "approval needed",
        "bank alert",
        "kyc renewal",
    ],
    "spam_keywords": [
        "congratulations you won",
        "claim your prize",
        "lottery",
        "jackpot",
        "pre-approved loan",
        "instant loan",
        "zero collateral",
        "guaranteed return",
        "double your money",
        "crypto giveaway",
        "click here immediately",
        "account suspended click",
        "verify kyc now",
        "earn rs 50000 daily",
        "work from home earn",
        "casino",
        "rummy bonus",
        "betting",
        "viagra",
        "limited time offer 90% off",
        "bit.ly/",
        "tinyurl.com/",
    ],
    "unimportant_senders": [
        "newsletter@",
        "promo@",
        "promotions@",
        "marketing@",
        "offers@",
        "deals@",
        "updates@",
        "social@",
        "digest@",
        "notifications@facebook",
        "info@linkedin",
        "noreply@quora",
        "noreply@pinterest",
        "shop@",
        "sale@",
    ],
    "unimportant_keywords": [
        "unsubscribe",
        "flash sale",
        "mega sale",
        "flat 50% off",
        "flat 60% off",
        "coupon code",
        "weekend deal",
        "weekly digest",
        "top stories for you",
        "people you may know",
        "recommended for you",
        "special discount",
        "clearance sale",
    ],
}


@dataclass
class MailItem:
    id: str
    sender: str
    sender_name: str
    subject: str
    snippet: str
    received_at: str
    source: str = "demo"
    has_attachments: bool = False


@dataclass
class TriageResult:
    id: str
    sender: str
    sender_name: str
    subject: str
    snippet: str
    received_at: str
    category: str  # IMPORTANT | UNIMPORTANT | SPAM
    priority_score: int  # 0-100
    action: str  # POPUP_NOTIFY | MOVE_TO_TRASH | DELETE_IMMEDIATELY | ARCHIVE | PREVIEW_TRASH | PREVIEW_KEEP
    notify_popup: bool
    reasons: List[str] = field(default_factory=list)
    policy_used: str = "safe_trash"
    source: str = "demo"


def _decode_header(raw: Optional[str]) -> str:
    if not raw:
        return ""
    parts = email.header.decode_header(raw)
    decoded = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(str(chunk))
    return "".join(decoded).strip()


def _parse_sender(from_header: str) -> Tuple[str, str]:
    decoded = _decode_header(from_header)
    match = re.match(r'^"?([^"<]*)"?\s*<([^>]+)>$', decoded)
    if match:
        name = match.group(1).strip() or match.group(2).split("@")[0]
        addr = match.group(2).strip().lower()
        return name, addr
    addr = decoded.strip().lower()
    name = addr.split("@")[0].replace(".", " ").title() if "@" in addr else decoded
    return name, addr


def classify_email(
    item: MailItem,
    policy: str = "safe_trash",
    rules: Optional[Dict[str, List[str]]] = None,
) -> TriageResult:
    """Score and classify a single email and determine the policy action."""
    if policy not in {"safe_trash", "preview", "auto_clean"}:
        policy = "safe_trash"

    r = rules or DEFAULT_RULES
    sender_l = item.sender.lower()
    subject_l = item.subject.lower()
    snippet_l = item.snippet.lower()
    haystack = f"{subject_l} {snippet_l}"

    score = 50
    reasons: List[str] = []

    vip_hit = next((v for v in r.get("vip_senders", []) if v.lower() in sender_l), None)
    if vip_hit:
        score += 40
        reasons.append(f"VIP/trusted sender ({vip_hit})")

    imp_hits = [k for k in r.get("important_keywords", []) if k.lower() in haystack]
    if imp_hits:
        score += min(35, 18 * len(imp_hits))
        reasons.append(f"Important keyword: {', '.join(imp_hits[:3])}")

    if item.has_attachments and score >= 50:
        score += 10
        reasons.append("Has attachment")

    spam_hits = [k for k in r.get("spam_keywords", []) if k.lower() in haystack]
    if spam_hits:
        score -= min(70, 35 * len(spam_hits))
        reasons.append(f"Spam signal: {', '.join(spam_hits[:3])}")

    # Suspicious URL shorteners or excessive exclamation/caps in subject
    if re.search(r"(https?://(?:bit\.ly|tinyurl\.com|cutt\.ly|rb\.gy)/|\bwin\s+₹|\bclaim\s+₹)", haystack):
        score -= 30
        reasons.append("Suspicious promo/phishing link")

    if len(subject_l) > 8 and sum(1 for c in item.subject if c.isupper()) / max(1, sum(1 for c in item.subject if c.isalpha())) > 0.72:
        score -= 15
        reasons.append("All-caps subject")

    unimp_sender = next((u for u in r.get("unimportant_senders", []) if u.lower() in sender_l), None)
    if unimp_sender and not vip_hit:
        score -= 30
        reasons.append(f"Bulk/promo sender ({unimp_sender})")

    unimp_hits = [k for k in r.get("unimportant_keywords", []) if k.lower() in haystack]
    if unimp_hits and not vip_hit:
        score -= min(35, 15 * len(unimp_hits))
        reasons.append(f"Promotional/newsletter: {', '.join(unimp_hits[:2])}")

    score = max(0, min(100, score))

    # Category decision — scam/phishing signals trigger SPAM; normal newsletters stay UNIMPORTANT
    trusted_domain = any(d in sender_l for d in ("gov.in", "nic.in", "hdfcbank", "icicibank", "sbi.co.in", "groww.in"))
    has_suspicious_link = any("Suspicious promo/phishing link" in x for x in reasons)
    if (spam_hits or has_suspicious_link) and not trusted_domain:
        category = "SPAM"
    elif score >= 68 or vip_hit:
        category = "IMPORTANT"
    elif unimp_sender or unimp_hits or score < 68:
        category = "UNIMPORTANT"
    else:
        category = "UNIMPORTANT"

    # Policy action mapping
    notify_popup = False
    if category == "IMPORTANT":
        action = "POPUP_NOTIFY"
        notify_popup = True
    elif category == "SPAM":
        if policy == "preview":
            action = "PREVIEW_TRASH"
        elif policy == "auto_clean":
            action = "DELETE_IMMEDIATELY"
        else:
            action = "MOVE_TO_TRASH"
    else:  # UNIMPORTANT
        if policy == "preview":
            action = "PREVIEW_TRASH"
        elif policy == "auto_clean":
            action = "ARCHIVE"
        else:
            action = "MOVE_TO_TRASH"

    if not reasons:
        reasons.append("Standard inbox heuristics")

    return TriageResult(
        id=item.id,
        sender=item.sender,
        sender_name=item.sender_name,
        subject=item.subject,
        snippet=item.snippet,
        received_at=item.received_at,
        category=category,
        priority_score=score,
        action=action,
        notify_popup=notify_popup,
        reasons=reasons,
        policy_used=policy,
        source=item.source,
    )


def summarize_triage(results: List[TriageResult]) -> Dict[str, int]:
    return {
        "total": len(results),
        "important": sum(1 for r in results if r.category == "IMPORTANT"),
        "unimportant": sum(1 for r in results if r.category == "UNIMPORTANT"),
        "spam": sum(1 for r in results if r.category == "SPAM"),
        "popups_triggered": sum(1 for r in results if r.notify_popup),
        "trashed_or_deleted": sum(
            1 for r in results if r.action in {"MOVE_TO_TRASH", "DELETE_IMMEDIATELY"}
        ),
        "archived": sum(1 for r in results if r.action == "ARCHIVE"),
        "awaiting_preview": sum(1 for r in results if r.action == "PREVIEW_TRASH"),
    }


def fetch_and_triage_imap(
    gmail_user: str,
    gmail_app_password: str,
    policy: str = "safe_trash",
    limit: int = 25,
    apply_actions: bool = False,
) -> List[TriageResult]:
    """Fetch recent inbox emails via Gmail IMAP and triage them.

    Actions are only executed against Gmail when apply_actions=True and policy != 'preview'.
    """
    results: List[TriageResult] = []
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        mail.login(gmail_user, gmail_app_password)
        mail.select("INBOX")
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            status, data = mail.search(None, "ALL")
        ids = data[0].split()[-limit:] if data and data[0] else []

        for msg_id in reversed(ids):
            res, msg_data = mail.fetch(msg_id, "(RFC822.HEADER BODY.PEEK[TEXT]<0.600>)")
            if res != "OK" or not msg_data:
                continue
            raw_headers = b""
            raw_body = b""
            for part in msg_data:
                if isinstance(part, tuple):
                    if b"HEADER" in part[0]:
                        raw_headers += part[1]
                    else:
                        raw_body += part[1]
            parsed = email.message_from_bytes(raw_headers)
            sender_name, sender_addr = _parse_sender(parsed.get("From", ""))
            subject = _decode_header(parsed.get("Subject", "(No Subject)"))
            date_str = parsed.get("Date", datetime.now(timezone.utc).isoformat())
            snippet = re.sub(r"<[^>]+>", " ", raw_body.decode("utf-8", errors="replace"))
            snippet = re.sub(r"\s+", " ", snippet).strip()[:220]

            item = MailItem(
                id=msg_id.decode("utf-8", errors="replace"),
                sender=sender_addr,
                sender_name=sender_name,
                subject=subject,
                snippet=snippet,
                received_at=date_str,
                source="live_imap",
            )
            triage = classify_email(item, policy=policy)
            results.append(triage)

            if apply_actions and policy != "preview":
                if triage.action in {"MOVE_TO_TRASH", "DELETE_IMMEDIATELY"}:
                    mail.store(msg_id, "+X-GM-LABELS", "\\Trash")
                    mail.store(msg_id, "+FLAGS", "\\Deleted")
                elif triage.action == "ARCHIVE":
                    mail.store(msg_id, "+FLAGS", "\\Deleted")
        if apply_actions and policy != "preview":
            mail.expunge()
    finally:
        try:
            mail.logout()
        except Exception:
            pass
    return results


def send_telegram_alert(token: str, chat_id: str, results: List[TriageResult]) -> bool:
    """Send Telegram notification for important emails if credentials are provided."""
    important = [r for r in results if r.notify_popup]
    if not token or not chat_id or not important:
        return False
    lines = [f"DayPilot Important Mail Alerts ({len(important)}):"]
    for item in important[:8]:
        lines.append(f"• {item.sender_name}: {item.subject}")
    payload = urllib.parse.urlencode({"chat_id": chat_id, "text": "\n".join(lines)}).encode("utf-8")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


SAMPLE_EMAILS: List[MailItem] = [
    MailItem(
        id="m-101",
        sender="alerts@hdfcbank.net",
        sender_name="HDFC Bank Alerts",
        subject="Security Alert: New sign-in & monthly statement ready",
        snippet="Your HDFC savings account statement for Dec 2026 is ready. If you did not authorize a new sign-in from Hyderabad, contact us immediately.",
        received_at="2026-12-31T04:10:00Z",
        has_attachments=True,
    ),
    MailItem(
        id="m-102",
        sender="hr@acmetech.in",
        sender_name="Priya Sharma (HR)",
        subject="Urgent: Interview confirmation & Offer letter next steps",
        snippet="Hi Girish, please confirm your availability for the final round discussion tomorrow at 11:00 AM IST. Action required today.",
        received_at="2026-12-31T03:45:00Z",
    ),
    MailItem(
        id="m-103",
        sender="deals@megashop-offers.in",
        sender_name="MegaShop Flash Sale",
        subject="FLASH SALE: Flat 60% OFF on Winter Wear + Coupon Code!",
        snippet="Weekend deal ends midnight! Use code SAVE60 for special discount. Unsubscribe anytime.",
        received_at="2026-12-31T03:20:00Z",
    ),
    MailItem(
        id="m-104",
        sender="winner@prize-claim-fast.xyz",
        sender_name="Lucky Jackpot Center",
        subject="CONGRATULATIONS YOU WON ₹25,00,000 LOTTERY PRIZE!!!",
        snippet="Claim your prize now! Verify KYC now by clicking http://bit.ly/claim-fast2026 immediately.",
        received_at="2026-12-31T02:55:00Z",
    ),
    MailItem(
        id="m-105",
        sender="donotreply@incometax.gov.in",
        sender_name="Income Tax India",
        subject="ITR e-Verification Acknowledgement & Tax Filing Reminder",
        snippet="Your ITR acknowledgement receipt for AY 2026-27 is generated. Please review the attached statement.",
        received_at="2026-12-31T02:15:00Z",
        has_attachments=True,
    ),
    MailItem(
        id="m-106",
        sender="digest@socialupdates.net",
        sender_name="Social Weekly Digest",
        subject="Top stories for you & 12 people you may know",
        snippet="Here is your weekly digest of trending posts. Unsubscribe from digest emails in settings.",
        received_at="2026-12-31T01:40:00Z",
    ),
    MailItem(
        id="m-107",
        sender="loans@quickcash-india.top",
        sender_name="InstantCash Loans",
        subject="Pre-approved instant loan Rs 5,00,000 zero collateral",
        snippet="Double your money or get instant loan in 2 minutes! Click http://tinyurl.com/fastcash99 today.",
        received_at="2026-12-31T01:10:00Z",
    ),
    MailItem(
        id="m-108",
        sender="noreply@indigo.in",
        sender_name="IndiGo Airlines",
        subject="Booking confirmed: Flight ticket & boarding pass HYD → BLR",
        snippet="Your flight ticket 6E-512 departing 02 Jan 2027 is confirmed. Boarding pass attached.",
        received_at="2026-12-30T23:30:00Z",
        has_attachments=True,
    ),
    MailItem(
        id="m-109",
        sender="promotions@streamnow.in",
        sender_name="StreamNow Deals",
        subject="Recommended for you: Weekend binge special discount",
        snippet="Upgrade your plan for 30% off. Unsubscribe from promotional offers at any time.",
        received_at="2026-12-30T22:05:00Z",
    ),
]


def run_demo_triage(policy: str = "safe_trash") -> Dict[str, object]:
    results = [classify_email(m, policy=policy) for m in SAMPLE_EMAILS]
    return {
        "mode": "demo",
        "policy": policy,
        "summary": summarize_triage(results),
        "emails": [asdict(r) for r in results],
    }


if __name__ == "__main__":
    print(json.dumps(run_demo_triage(os.getenv("DAYPILOT_MAIL_POLICY", "safe_trash")), indent=2))
