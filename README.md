# DayPilot — Day-to-Day Mail, Caller ID & SMS Automation Suite

An all-in-one, **100% free** automation suite combining a **Web Dashboard PWA**, **Zero-Server Python + GitHub Actions**, **Google Apps Script (Gmail)**, and a **Native Android App (Kotlin)**.

- **Live Web App (GitHub Pages):** https://girishchinni95-rgb.github.io/daypilot-automation/

## What It Automates

### 1. Smart Email Triage & Popup Notifications
- Scans incoming emails and scores priority using customizable VIP senders, important keywords, promo/newsletter signals, and spam/phishing detection.
- **Important Mail** → Triggers an instant popup notification (+ optional Telegram alert).
- **3 Cleanup Policies** for Unimportant & Spam mail:
  - `safe_trash` *(default)*: Moves to Gmail Trash (30-day recovery).
  - `preview`: Dry-run queue for manual approval before trashing.
  - `auto_clean`: Deletes Spam immediately and archives Unimportant mail silently.

### 2. Unknown Caller ID (Name & Place)
- **Offline Indian Database**: Maps STD landline codes (`040` Hyderabad, `080` Bengaluru, `022` Mumbai, `0866` Vijayawada, etc.) and mobile series prefixes to **Place / Telecom Circle & Operator**.
- **TRAI Spam Detection**: Flags `140` promotional telemarketers (`HIGH` risk), identifies `160` service calls and `1800` toll-free lines.
- **Saved Directory + Spam Reporting** persisted locally.
- **Optional Live API**: Plug in an AbstractAPI or Numverify key if desired.

### 3. 4-Way Messenger / SMS Splitter
Automatically splits every message into:
- **Spam** (phishing links, KYC scams, lottery, instant loan spam, promo offers)
- **Transaction** (OTPs, login alerts, failed/declined txns, mandates, bank notices)
- **Amount Paid** (Debited, UPI sent, card spend, IMPS/NEFT outgoing — extracts `₹` amount, merchant, bank, account last 4, mode & ref ID)
- **Amount Credited** (Credited, salary, refund, cashback, deposit — extracts `₹` amount, source, bank, mode & ref ID)

---

## Included Components

| Component | Path | Purpose |
|---|---|---|
| **Web Dashboard PWA** | `docs/index.html`, `docs/manifest.json` | Interactive dashboard, popup alerts, incoming call overlay simulator, bulk SMS paste analyzer, CSV/JSON export |
| **Python Automation Engine** | `src/mail_triage.py`, `src/caller_id.py`, `src/sms_splitter.py`, `src/run_daily.py` | Pure Python 3.12 stdlib engine with IMAP, Telegram, and JSON/Markdown snapshot generator |
| **Google Apps Script** | `apps_script/GmailTriage.gs` | Runs directly inside Gmail every 5 minutes (zero server, no App Password needed) |
| **Native Android App (Kotlin)** | `android/` | Real incoming call screening (`CallScreeningService`), SMS interceptor (`SmsBroadcastReceiver`), and Gmail notification watcher (`NotificationListenerService`) |
| **GitHub Actions** | `.github/workflows/` | Automated daily Python runs + cloud Android debug APK compiler |

## Quick Start

### Python Engine & Tests
```bash
python3 -m unittest discover -s tests -v
python3 src/run_daily.py
```

### Live Gmail Automation (Option A — Easiest: Google Apps Script)
1. Open https://script.google.com → **New Project**.
2. Paste `apps_script/GmailTriage.gs`, pick your policy (`safe_trash`, `preview`, or `auto_clean`).
3. Run once to authorize, then add a **5-minute time-driven trigger**.

### Live Gmail Automation (Option B — GitHub Actions IMAP)
Add optional secrets under **Repo Settings → Secrets and variables → Actions**:
- `GMAIL_USER`
- `GMAIL_APP_PASSWORD` *(16-character Google App Password)*
- `DAYPILOT_MAIL_POLICY` (`safe_trash` | `preview` | `auto_clean`)
- `APPLY_MAIL_ACTIONS` (`true` to execute, `false` for dry-run)
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` *(optional push alerts)*

### Android Companion App
Open `android/` in Android Studio — or trigger the **`Build Android Companion APK`** workflow in the GitHub **Actions** tab to download `daypilot-debug-apk`!
