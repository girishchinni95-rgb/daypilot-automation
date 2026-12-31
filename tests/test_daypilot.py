"""Unit tests for DayPilot Python automation modules."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from caller_id import lookup_caller, normalize_number
from mail_triage import MailItem, classify_email
from sms_splitter import (
    CATEGORY_AMOUNT_CREDITED,
    CATEGORY_AMOUNT_PAID,
    CATEGORY_SPAM,
    CATEGORY_TRANSACTION,
    SmsMessage,
    classify_sms,
    split_messages,
)


class TestMailTriage(unittest.TestCase):
    def test_important_bank_alert_triggers_popup(self):
        mail = MailItem("1", "alerts@hdfcbank.net", "HDFC", "Security Alert: Statement Ready", "Your bank statement is ready.", "now")
        res = classify_email(mail, policy="safe_trash")
        self.assertEqual(res.category, "IMPORTANT")
        self.assertTrue(res.notify_popup)
        self.assertEqual(res.action, "POPUP_NOTIFY")

    def test_spam_safe_trash_vs_preview_vs_auto_clean(self):
        mail = MailItem("2", "win@scam.xyz", "Jackpot", "CONGRATULATIONS YOU WON LOTTERY", "Claim your prize click http://bit.ly/win", "now")
        self.assertEqual(classify_email(mail, policy="safe_trash").action, "MOVE_TO_TRASH")
        self.assertEqual(classify_email(mail, policy="preview").action, "PREVIEW_TRASH")
        self.assertEqual(classify_email(mail, policy="auto_clean").action, "DELETE_IMMEDIATELY")

    def test_unimportant_newsletter(self):
        mail = MailItem("3", "promo@shop-deals.in", "Deals", "Flash sale flat 60% off coupon code", "Unsubscribe anytime.", "now")
        self.assertEqual(classify_email(mail, policy="auto_clean").action, "ARCHIVE")


class TestCallerId(unittest.TestCase):
    def test_normalize_indian_mobile(self):
        self.assertEqual(normalize_number("98480 12345"), "+919848012345")
        self.assertEqual(normalize_number("09848012345"), "+919848012345")

    def test_directory_match(self):
        res = lookup_caller("+919848012345", use_external_api=False)
        self.assertEqual(res.source, "directory")
        self.assertIn("Hyderabad", res.place)

    def test_telemarketer_140(self):
        res = lookup_caller("+911401122334", use_external_api=False)
        self.assertEqual(res.line_type, "TELEMARKETER")
        self.assertEqual(res.spam_risk, "HIGH")

    def test_std_landline_hyderabad(self):
        res = lookup_caller("04023456789", use_external_api=False)
        self.assertEqual(res.line_type, "LANDLINE")
        self.assertIn("Hyderabad", res.place)

    def test_mobile_circle_lookup(self):
        res = lookup_caller("+919845112233", use_external_api=False)
        self.assertIn("Karnataka", res.place)


class TestSmsSplitter(unittest.TestCase):
    def test_amount_paid_extraction(self):
        msg = SmsMessage("1", "AD-HDFCBK", "Sent Rs.1,450.00 from HDFC Bank A/C *4821 to Swiggy via UPI Ref 123456789.", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_AMOUNT_PAID)
        self.assertEqual(res.amount, 1450.0)
        self.assertEqual(res.account_last4, "4821")
        self.assertEqual(res.mode, "UPI")

    def test_debited_and_credited_to_merchant_is_paid(self):
        msg = SmsMessage("2", "AX-AXISBK", "Your A/c XX3310 is debited for Rs 650.00 and credited to Metro Rail Hyd via UPI.", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_AMOUNT_PAID)
        self.assertEqual(res.amount, 650.0)

    def test_amount_credited_salary(self):
        msg = SmsMessage("3", "VK-ICICIB", "INR 72,500.00 credited to your A/c XX9042 by NEFT Salary from ACME TECH.", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_AMOUNT_CREDITED)
        self.assertEqual(res.amount, 72500.0)

    def test_scam_loan_credited_is_spam_not_credit(self):
        msg = SmsMessage("4", "JD-LOANSX", "Pre-approved instant loan Rs 5,00,000 credited! Click http://bit.ly/loan-now", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_SPAM)

    def test_otp_is_transaction_not_paid(self):
        msg = SmsMessage("5", "VM-SBIINB", "Your OTP for transaction of Rs. 2,999.00 at Amazon is 482913. Do not share OTP.", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_TRANSACTION)
        self.assertEqual(res.otp_code, "482913")

    def test_failed_txn_is_transaction(self):
        msg = SmsMessage("6", "VM-HDFCBK", "Alert: Transaction of Rs. 4,200.00 on HDFC Credit Card XX7712 failed.", "now")
        res = classify_sms(msg)
        self.assertEqual(res.category, CATEGORY_TRANSACTION)

    def test_summary_totals(self):
        msgs = [
            SmsMessage("a", "AD-HDFCBK", "Debited Rs 1,000.00 to Zomato via UPI.", "now"),
            SmsMessage("b", "VK-ICICIB", "Credited Rs 2,500.00 from Refund.", "now"),
        ]
        out = split_messages(msgs)
        self.assertEqual(out["summary"]["total_paid_inr"], 1000.0)
        self.assertEqual(out["summary"]["total_credited_inr"], 2500.0)
        self.assertEqual(out["summary"]["net_cashflow_inr"], 1500.0)


if __name__ == "__main__":
    unittest.main()
