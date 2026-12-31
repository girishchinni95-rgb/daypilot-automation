"""Daily Automation Runner for DayPilot.

Builds:
  - data/automation_data.json
  - docs/automation_data.json
  - reports/latest_report.md

Uses live Gmail IMAP when GMAIL_USER and GMAIL_APP_PASSWORD are set in env;
otherwise runs cleanly in demo mode.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from caller_id import DEFAULT_DIRECTORY, load_directory, run_demo_call_log
from mail_triage import (
    fetch_and_triage_imap,
    run_demo_triage,
    send_telegram_alert,
    summarize_triage,
)
from sms_splitter import run_demo_sms_split

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
REPORTS_DIR = ROOT / "reports"


def _fmt_inr(value: float) -> str:
    return f"₹{value:,.2f}"


def build_snapshot() -> Dict[str, object]:
    policy = os.getenv("DAYPILOT_MAIL_POLICY", "safe_trash").strip().lower()
    if policy not in {"safe_trash", "preview", "auto_clean"}:
        policy = "safe_trash"

    gmail_user = os.getenv("GMAIL_USER", "").strip()
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    apply_actions = os.getenv("APPLY_MAIL_ACTIONS", "false").strip().lower() == "true"

    if gmail_user and gmail_pass:
        triage_results = fetch_and_triage_imap(
            gmail_user=gmail_user,
            gmail_app_password=gmail_pass,
            policy=policy,
            limit=30,
            apply_actions=apply_actions,
        )
        mail_payload = {
            "mode": "live_imap",
            "policy": policy,
            "summary": summarize_triage(triage_results),
            "emails": [asdict(r) for r in triage_results],
        }
        tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if os.getenv("SEND_TELEGRAM", "false").lower() == "true" and tg_token and tg_chat:
            send_telegram_alert(tg_token, tg_chat, triage_results)
    else:
        mail_payload = run_demo_triage(policy=policy)

    directory_file = DATA_DIR / "caller_directory.json"
    if not directory_file.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        directory_file.write_text(json.dumps(DEFAULT_DIRECTORY, indent=2), encoding="utf-8")

    caller_payload = run_demo_call_log()
    caller_payload["directory"] = load_directory(directory_file)
    sms_payload = run_demo_sms_split()

    return {
        "app": "DayPilot",
        "version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mail": mail_payload,
        "caller_id": caller_payload,
        "sms": sms_payload,
    }


def write_markdown_report(snapshot: Dict[str, object], path: Path) -> None:
    ms = snapshot["mail"]["summary"]  # type: ignore[index]
    ss = snapshot["sms"]["summary"]  # type: ignore[index]
    cs = snapshot["caller_id"]  # type: ignore[index]

    lines: List[str] = [
        "# DayPilot Daily Automation Report",
        "",
        f"- **Generated (UTC):** `{snapshot['generated_at']}`",
        f"- **Mail Mode:** `{snapshot['mail']['mode']}` | **Policy:** `{snapshot['mail']['policy']}`",  # type: ignore[index]
        "",
        "## 1. Smart Mail Triage",
        f"- Total scanned: **{ms['total']}**",
        f"- Important (Popup Alert): **{ms['important']}**",
        f"- Unimportant: **{ms['unimportant']}**",
        f"- Spam: **{ms['spam']}**",
        f"- Trashed / Deleted: **{ms['trashed_or_deleted']}** | Archived: **{ms['archived']}** | Preview Queue: **{ms['awaiting_preview']}**",
        "",
        "## 2. Unknown Caller ID",
        f"- Calls checked: **{cs['total_calls']}** | High Spam Risk: **{cs['high_spam']}** | Verified Directory Hits: **{cs['verified']}**",  # type: ignore[index]
        "",
        "## 3. Messenger / SMS 4-Way Split",
        f"- Total messages: **{ss['total']}**",
        f"- **Spam:** {ss['spam']}",
        f"- **Transaction (OTP / Alerts):** {ss['transaction']}",
        f"- **Amount Paid:** {ss['amount_paid']} ({_fmt_inr(ss['total_paid_inr'])})",
        f"- **Amount Credited:** {ss['amount_credited']} ({_fmt_inr(ss['total_credited_inr'])})",
        f"- **Net Cashflow:** {_fmt_inr(ss['net_cashflow_inr'])}",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    snapshot = build_snapshot()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    payload_text = json.dumps(snapshot, indent=2)
    (DATA_DIR / "automation_data.json").write_text(payload_text, encoding="utf-8")
    (DOCS_DIR / "automation_data.json").write_text(payload_text, encoding="utf-8")
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    write_markdown_report(snapshot, REPORTS_DIR / "latest_report.md")
    print(f"DayPilot snapshot written -> {DOCS_DIR / 'automation_data.json'}")


if __name__ == "__main__":
    main()
