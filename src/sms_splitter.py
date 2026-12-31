"""Smart 4-Way SMS / Messenger Splitter for DayPilot.

Splits every incoming message into exactly one of:
  - SPAM             : Scam, phishing, KYC fraud, lottery, instant loan spam, betting/promo
  - AMOUNT_PAID      : Debited, spent, paid, UPI sent, auto-debit, EMI, bill paid
  - AMOUNT_CREDITED  : Credited, received, deposited, salary, refund, cashback, interest
  - TRANSACTION      : OTPs, login/security alerts, failed txns, mandates, balance/order alerts

Extracts INR amount, counterparty/merchant, bank name, account last 4 digits, payment mode,
reference ID, and OTP code automatically.
Zero external dependencies (pure Python 3.12 stdlib).
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional


CATEGORY_SPAM = "SPAM"
CATEGORY_TRANSACTION = "TRANSACTION"
CATEGORY_AMOUNT_PAID = "AMOUNT_PAID"
CATEGORY_AMOUNT_CREDITED = "AMOUNT_CREDITED"


@dataclass
class SmsMessage:
    id: str
    sender: str
    body: str
    received_at: str


@dataclass
class SplitSmsResult:
    id: str
    sender: str
    body: str
    received_at: str
    category: str  # SPAM | TRANSACTION | AMOUNT_PAID | AMOUNT_CREDITED
    amount: Optional[float] = None
    counterparty: Optional[str] = None
    bank: Optional[str] = None
    account_last4: Optional[str] = None
    mode: Optional[str] = None
    ref_id: Optional[str] = None
    otp_code: Optional[str] = None
    confidence: float = 0.85
    reason: str = ""


AMOUNT_RE = re.compile(
    r"(?:INR|RS\.?|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)
ACCOUNT_RE = re.compile(
    r"(?:A/C|ACCT|ACCOUNT|CARD)\s*(?:NO\.?|ENDING|NUMBER|XX+|\*+|X+)?\s*[*X]{0,6}(\d{3,4})\b",
    re.IGNORECASE,
)
REF_RE = re.compile(
    r"(?:UPI\s*REF|REF(?:\s*NO\.?)?|TXN\s*ID|IMPS\s*REF|RRN)[:\s#-]*([A-Z0-9]{6,22})",
    re.IGNORECASE,
)
OTP_RE = re.compile(r"\b(\d{4,8})\b")

BANK_PATTERNS = {
    "HDFC Bank": r"\bHDFC\b",
    "ICICI Bank": r"\bICICI\b",
    "State Bank of India": r"\bSBI\b",
    "Axis Bank": r"\bAXIS\b",
    "Kotak Bank": r"\bKOTAK\b",
    "IndusInd Bank": r"\bINDUSIND\b",
    "Yes Bank": r"\bYES\s*BANK\b",
    "PNB": r"\bPNB\b",
    "Bank of Baroda": r"\bBOB\b|BANK OF BARODA",
    "Canara Bank": r"\bCANARA\b",
    "Paytm": r"\bPAYTM\b",
    "PhonePe": r"\bPHONEPE\b",
    "Google Pay": r"\bGPAY\b|GOOGLE\s*PAY",
    "Amazon Pay": r"\bAMAZON\s*PAY\b",
}

MODE_PATTERNS = {
    "UPI": r"\bUPI\b",
    "IMPS": r"\bIMPS\b",
    "NEFT": r"\bNEFT\b",
    "RTGS": r"\bRTGS\b",
    "Card": r"\b(?:DEBIT|CREDIT)\s*CARD\b|\bPOS\b",
    "ATM": r"\bATM\b|\bWITHDRAWN\b",
    "Auto-Debit": r"\bAUTO[- ]?DEBIT\b|\bNACH\b|\bECS\b|\bMANDATE\b",
}

SPAM_PATTERNS = [
    r"\b(?:won|winner|jackpot|lottery|prize|lucky\s+draw)\b",
    r"\b(?:instant|pre[- ]?approved)\s+(?:personal\s+)?loan\b",
    r"\b(?:click\s+here|claim\s+now|apply\s+now|tap\s+link)\b",
    r"\b(?:bit\.ly|tinyurl\.com|cutt\.ly|rb\.gy|shorturl\.at|is\.gd)\b",
    r"\b(?:kyc\s+(?:blocked|suspended|expired|update).{0,35}(?:http|click|link|verify))\b",
    r"\b(?:rummy|casino|betting|bonus\s+rs|free\s+spins)\b",
    r"\b(?:flat\s+\d+%\s+off|mega\s+sale|flash\s+sale|use\s+code|coupon)\b",
    r"\b(?:earn\s+(?:rs\.?|₹|inr)?\s*\d+[\d,]*\s*(?:daily|per\s+day|weekly))\b",
    r"\b(?:guaranteed\s+returns?|double\s+your\s+money|work\s+from\s+home)\b",
]

OTP_SECURITY_PATTERNS = [
    r"\botp\b",
    r"\bone[- ]time\s+password\b",
    r"\bverification\s+code\b",
    r"\bdo\s+not\s+share\b",
    r"\blogin\s+alert\b",
    r"\bfailed\b",
    r"\bdeclined\b",
    r"\binsufficient\s+balance\b",
    r"\bunsuccessful\b",
    r"\bmandate\s+(?:created|registered|modified|revoked)\b",
    r"\bautopay\s+(?:created|registered|set)\b",
    r"\bcard\s+limit\b",
    r"\bstatement\s+(?:generated|ready)\b",
    r"\bbill\s+generated\b",
    r"\bdue\s+on\b",
]

PAID_PATTERNS = [
    r"\b(?:is|has\s+been|was)?\s*debited\b",
    r"\bpaid\s+(?:to|via|at|rs\.?|inr|₹)",
    r"\bsent\s+(?:rs\.?|inr|₹)",
    r"\bspent\b",
    r"\bwithdrawn\b",
    r"\bpurchased?\b",
    r"\bdeducted\b",
    r"\bcharged\b",
    r"\bpayment\s+(?:of|to|made)\b",
    r"\btransferred\s+to\b",
]

CREDITED_PATTERNS = [
    r"\b(?:is|has\s+been|was)?\s*credited\b",
    r"\breceived\s+(?:rs\.?|inr|₹|payment|a\s+credit)",
    r"\bdeposited\b",
    r"\brefund(?:ed)?\b",
    r"\bcashback\b",
    r"\bsalary\b",
    r"\bdividend\b",
    r"\breversed\b",
    r"\binterest\s+credited\b",
    r"\bcredit\s+of\b",
]


def _extract_amount(text: str) -> Optional[float]:
    m = AMOUNT_RE.search(text)
    if not m:
        return None
    try:
        return round(float(m.group(1).replace(",", "")), 2)
    except ValueError:
        return None


def _extract_counterparty(text: str, category: str) -> Optional[str]:
    if category == CATEGORY_AMOUNT_PAID:
        patterns = [
            r"(?:paid\s+to|sent\s+to|transferred\s+to|credited\s+to|to\s+vpa|to)\s+([A-Za-z0-9@._&' -]{2,34}?)(?:\s+on\b|\s+via\b|\s+ref\b|\s+upi\b|\s+avl\b|[.,;]|$)",
            r"(?:at|for)\s+([A-Za-z0-9&'._ -]{2,30}?)(?:\s+on\b|\s+via\b|\s+ref\b|\s+avl\b|[.,;]|$)",
        ]
    elif category == CATEGORY_AMOUNT_CREDITED:
        patterns = [
            r"(?:from|by)\s+([A-Za-z0-9@._&' -]{2,34}?)(?:\s+on\b|\s+via\b|\s+ref\b|\s+upi\b|\s+avl\b|[.,;]|$)",
            r"(refund|cashback|salary|dividend|interest)",
        ]
    else:
        return None

    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            candidate = re.sub(r"\s+", " ", m.group(1)).strip(" -.,:")
            if len(candidate) >= 2 and candidate.lower() not in {"your", "a/c", "account", "bank", "the", "inr", "rs"}:
                return candidate
    return None


def _extract_bank(sender: str, body: str) -> Optional[str]:
    combined = f"{sender} {body}"
    for bank_name, pat in BANK_PATTERNS.items():
        if re.search(pat, combined, re.IGNORECASE):
            return bank_name
    return None


def _extract_mode(body: str) -> Optional[str]:
    for mode_name, pat in MODE_PATTERNS.items():
        if re.search(pat, body, re.IGNORECASE):
            return mode_name
    return None


def classify_sms(msg: SmsMessage) -> SplitSmsResult:
    body = (msg.body or "").strip()
    body_l = body.lower()
    sender = (msg.sender or "UNKNOWN").strip()

    bank = _extract_bank(sender, body)
    mode = _extract_mode(body)
    acct_m = ACCOUNT_RE.search(body)
    account_last4 = acct_m.group(1) if acct_m else None
    ref_m = REF_RE.search(body)
    ref_id = ref_m.group(1) if ref_m else None
    amount = _extract_amount(body)

    # 1. Check Spam FIRST (prevents scam "loan credited" / "won Rs 25,000" from polluting Credits!)
    spam_hits = [p for p in SPAM_PATTERNS if re.search(p, body_l)]
    has_suspicious_url = bool(re.search(r"https?://\S+", body_l)) and not bool(bank)
    if spam_hits and (not bank or len(spam_hits) >= 2 or has_suspicious_url or "bit.ly" in body_l or "tinyurl" in body_l):
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_SPAM,
            amount=None,
            bank=None,
            confidence=0.95 if len(spam_hits) >= 2 else 0.88,
            reason="Matched spam/phishing/promotional pattern",
        )

    # 2. Check OTP / security / failed txn / mandate alerts -> TRANSACTION (before paid/credited!)
    otp_hits = [p for p in OTP_SECURITY_PATTERNS if re.search(p, body_l)]
    if otp_hits:
        otp_code = None
        if re.search(r"\b(?:otp|code|password)\b", body_l):
            code_m = re.search(r"(?:otp|code|password)\D{0,18}(\d{4,8})\b", body_l)
            if code_m:
                otp_code = code_m.group(1)
            else:
                alt = OTP_RE.search(body)
                otp_code = alt.group(1) if alt else None
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_TRANSACTION,
            amount=amount,
            bank=bank,
            account_last4=account_last4,
            mode=mode,
            ref_id=ref_id,
            otp_code=otp_code,
            confidence=0.94,
            reason="OTP, security, failed, or mandate transaction alert",
        )

    # 3. Check Paid/Debited FIRST when a sentence mentions BOTH ("your a/c debited ... credited to merchant")
    paid_match = any(re.search(p, body_l) for p in PAID_PATTERNS)
    credited_match = any(re.search(p, body_l) for p in CREDITED_PATTERNS)

    if paid_match:
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_AMOUNT_PAID,
            amount=amount,
            counterparty=_extract_counterparty(body, CATEGORY_AMOUNT_PAID),
            bank=bank,
            account_last4=account_last4,
            mode=mode,
            ref_id=ref_id,
            confidence=0.93,
            reason="Debit / payment outgoing transaction",
        )

    if credited_match:
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_AMOUNT_CREDITED,
            amount=amount,
            counterparty=_extract_counterparty(body, CATEGORY_AMOUNT_CREDITED),
            bank=bank,
            account_last4=account_last4,
            mode=mode,
            ref_id=ref_id,
            confidence=0.93,
            reason="Credit / incoming funds transaction",
        )

    # 4. General financial / order / bank update -> TRANSACTION
    if bank or amount is not None or re.search(r"\b(?:order|delivered|txn|transaction|balance|avl\s*bal)\b", body_l):
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_TRANSACTION,
            amount=amount,
            bank=bank,
            account_last4=account_last4,
            mode=mode,
            ref_id=ref_id,
            confidence=0.80,
            reason="General transaction / banking update",
        )

    # 5. Default fallback for unsolicited promotional messages
    if any(w in body_l for w in ("offer", "sale", "discount", "free", "win", "http://", "https://")):
        return SplitSmsResult(
            id=msg.id,
            sender=sender,
            body=body,
            received_at=msg.received_at,
            category=CATEGORY_SPAM,
            confidence=0.76,
            reason="Promotional / unsolicited message",
        )

    return SplitSmsResult(
        id=msg.id,
        sender=sender,
        body=body,
        received_at=msg.received_at,
        category=CATEGORY_TRANSACTION,
        confidence=0.60,
        reason="Unclassified informational message",
    )


def split_messages(messages: List[SmsMessage]) -> Dict[str, object]:
    results = [classify_sms(m) for m in messages]
    paid_total = round(sum(r.amount or 0.0 for r in results if r.category == CATEGORY_AMOUNT_PAID), 2)
    credited_total = round(sum(r.amount or 0.0 for r in results if r.category == CATEGORY_AMOUNT_CREDITED), 2)

    return {
        "summary": {
            "total": len(results),
            "spam": sum(1 for r in results if r.category == CATEGORY_SPAM),
            "transaction": sum(1 for r in results if r.category == CATEGORY_TRANSACTION),
            "amount_paid": sum(1 for r in results if r.category == CATEGORY_AMOUNT_PAID),
            "amount_credited": sum(1 for r in results if r.category == CATEGORY_AMOUNT_CREDITED),
            "total_paid_inr": paid_total,
            "total_credited_inr": credited_total,
            "net_cashflow_inr": round(credited_total - paid_total, 2),
        },
        "messages": [asdict(r) for r in results],
    }


SAMPLE_MESSAGES: List[SmsMessage] = [
    SmsMessage(
        id="s-201",
        sender="AD-HDFCBK",
        body="Sent Rs.1,450.00 from HDFC Bank A/C *4821 to Swiggy on 31-12-26 via UPI. UPI Ref 636512994411.",
        received_at="2026-12-31T04:02:00Z",
    ),
    SmsMessage(
        id="s-202",
        sender="VK-ICICIB",
        body="Dear Customer, INR 72,500.00 credited to your A/c XX9042 on 31-12-26 by NEFT Salary from ACME TECH PVT LTD. Ref NEFT99882211.",
        received_at="2026-12-31T03:30:00Z",
    ),
    SmsMessage(
        id="s-203",
        sender="VM-SBIINB",
        body="Your OTP for online transaction of Rs. 2,999.00 at Amazon is 482913. Do not share OTP with anyone.",
        received_at="2026-12-31T03:15:00Z",
    ),
    SmsMessage(
        id="s-204",
        sender="JD-LOANSX",
        body="CONGRATS! Pre-approved instant loan of Rs 5,00,000 credited in 5 mins! Click http://bit.ly/loan-now99 to claim now.",
        received_at="2026-12-31T02:50:00Z",
    ),
    SmsMessage(
        id="s-205",
        sender="AX-AXISBK",
        body="Your A/c XX3310 is debited for Rs 650.00 on 30-12-26 and credited to Metro Rail Hyd via UPI Ref 776611220033.",
        received_at="2026-12-30T21:18:00Z",
    ),
    SmsMessage(
        id="s-206",
        sender="BP-PAYTMB",
        body="Refund of Rs.899.00 received from Flipkart into your Bank A/c XX4821 via UPI. Ref 441122889900.",
        received_at="2026-12-30T19:45:00Z",
    ),
    SmsMessage(
        id="s-207",
        sender="TX-WINRMY",
        body="Play Rummy Bonus Rs 10,000 FREE! Limited jackpot offer. Tap link https://tinyurl.com/rummy-bonus-in",
        received_at="2026-12-30T18:22:00Z",
    ),
    SmsMessage(
        id="s-208",
        sender="VM-HDFCBK",
        body="Alert: Transaction of Rs. 4,200.00 on HDFC Credit Card XX7712 failed due to insufficient balance.",
        received_at="2026-12-30T17:10:00Z",
    ),
    SmsMessage(
        id="s-209",
        sender="AD-SBIBNK",
        body="Your SBI A/C XX6102 debited by Rs 12,000.00 on 30-12-26 transfer to Home Rent via IMPS. Ref IMPS55443322.",
        received_at="2026-12-30T15:00:00Z",
    ),
    SmsMessage(
        id="s-210",
        sender="JD-KYCSEC",
        body="URGENT: Your bank KYC blocked today! Update immediately at http://bit.ly/kyc-verify-now or account suspended.",
        received_at="2026-12-30T13:45:00Z",
    ),
    SmsMessage(
        id="s-211",
        sender="VK-KOTAKB",
        body="Cashback Rs.250.00 credited to Kotak A/c XX2209 from PhonePe Rewards on 30-12-26.",
        received_at="2026-12-30T12:12:00Z",
    ),
    SmsMessage(
        id="s-212",
        sender="AD-ICICIB",
        body="UPI AutoPay mandate created for Netflix Rs 649.00 monthly on A/c XX9042.",
        received_at="2026-12-30T10:30:00Z",
    ),
]


def run_demo_sms_split() -> Dict[str, object]:
    return split_messages(SAMPLE_MESSAGES)


if __name__ == "__main__":
    print(json.dumps(run_demo_sms_split(), indent=2))
