"""
outreach_automation.py — Task 7: Outreach execution automation layer.

EMAIL AUTOMATION:
  Primary:   Gmail SMTP (free, uses App Passwords)
  Secondary: Brevo (formerly Sendinblue) — free tier: 300 emails/day
  Tertiary:  SendGrid free tier: 100 emails/day

INSTAGRAM DM AUTOMATION:
  Option A: Instagrapi (Python library, unofficial)
            pip install instagrapi
  Option B: Meta Graph API (official, requires Business account)
  Option C: Apify Instagram DM actor (free tier available)

This module implements:
  1. Email sending via Gmail SMTP + Brevo API
  2. DM queue management (rate-limited, respectful)
  3. Outreach tracking + deduplication
"""

import sys
import os
import json
import time
import csv
import smtplib
import urllib.request
import urllib.parse
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

# ── Config ────────────────────────────────────────────────────────────────────
GMAIL_USER     = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASSWORD", "")  # NOT your Gmail password
BREVO_API_KEY  = os.getenv("BREVO_API_KEY", "")
SENDER_NAME    = os.getenv("SENDER_NAME", "Partnerships Team")

OUTREACH_LOG   = Path(__file__).parent.parent / "output" / "outreach_log.csv"
RATE_LIMIT_SEC = 30   # seconds between DM sends to avoid platform bans


# ── Email sending ─────────────────────────────────────────────────────────────

def send_email_gmail_smtp(
    to_email: str,
    subject: str,
    body: str,
    brand_name: str,
) -> Dict[str, Any]:
    """
    Send email via Gmail SMTP using App Password.

    SETUP REQUIRED:
      1. Enable 2FA on Gmail account
      2. Generate App Password at myaccount.google.com/apppasswords
      3. Set GMAIL_USER and GMAIL_APP_PASSWORD environment variables

    Cost: Zero (uses your Gmail quota: 500 emails/day)
    """
    if not GMAIL_USER or not GMAIL_APP_PASS:
        return {
            "status":  "skipped",
            "method":  "gmail_smtp",
            "reason":  "GMAIL_USER or GMAIL_APP_PASSWORD not configured",
            "to":      to_email,
        }

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"{SENDER_NAME} <{GMAIL_USER}>"
    msg["To"]      = to_email

    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
            server.login(GMAIL_USER, GMAIL_APP_PASS)
            server.sendmail(GMAIL_USER, to_email, msg.as_string())
        return {"status": "sent", "method": "gmail_smtp", "to": to_email, "timestamp": datetime.now().isoformat()}
    except Exception as e:
        return {"status": "failed", "method": "gmail_smtp", "error": str(e), "to": to_email}


def send_email_brevo(
    to_email: str,
    to_name: str,
    subject: str,
    body: str,
    brand_name: str,
) -> Dict[str, Any]:
    """
    Send email via Brevo (Sendinblue) API.
    Free tier: 300 emails/day, no credit card required.

    SETUP: Set BREVO_API_KEY environment variable.
    Get key at: app.brevo.com → Settings → API Keys
    """
    if not BREVO_API_KEY:
        return {
            "status": "skipped",
            "method": "brevo",
            "reason": "BREVO_API_KEY not configured",
            "to":     to_email,
        }

    payload = json.dumps({
        "sender":      {"name": brand_name, "email": GMAIL_USER or "noreply@brand.com"},
        "to":          [{"email": to_email, "name": to_name}],
        "subject":     subject,
        "textContent": body,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        headers={
            "api-key":      BREVO_API_KEY,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read())
            return {"status": "sent", "method": "brevo", "to": to_email, "message_id": result.get("messageId"), "timestamp": datetime.now().isoformat()}
    except Exception as e:
        return {"status": "failed", "method": "brevo", "error": str(e), "to": to_email}


def send_email(
    to_email: str,
    to_name: str,
    subject: str,
    body: str,
    brand_name: str,
) -> Dict[str, Any]:
    """
    Send email using best available method.
    Priority: Brevo → Gmail SMTP → Log only (no API configured)
    """
    if BREVO_API_KEY:
        return send_email_brevo(to_email, to_name, subject, body, brand_name)
    elif GMAIL_USER and GMAIL_APP_PASS:
        return send_email_gmail_smtp(to_email, subject, body, brand_name)
    else:
        # Log-only mode for demo
        return {
            "status":    "logged_only",
            "method":    "none_configured",
            "to":        to_email,
            "subject":   subject,
            "body_preview": body[:80] + "...",
            "note":      "Set GMAIL_USER/GMAIL_APP_PASSWORD or BREVO_API_KEY to enable sending",
        }


# ── Instagram DM automation ───────────────────────────────────────────────────

def send_instagram_dm_instagrapi(
    username: str,
    message: str,
) -> Dict[str, Any]:
    """
    Send Instagram DM via Instagrapi (unofficial Python library).

    SETUP:
      pip install instagrapi
      Set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD environment variables.

    IMPORTANT NOTES:
      - Use a dedicated business/creator account, not personal
      - Keep to < 20 DMs/hour to avoid restrictions
      - Instagrapi handles session persistence and 2FA

    RATE LIMITS:
      Instagram allows ~30–50 DMs/day from new accounts
      Established accounts: up to 100–150 DMs/day safely
    """
    ig_user = os.getenv("INSTAGRAM_USERNAME", "")
    ig_pass = os.getenv("INSTAGRAM_PASSWORD", "")

    if not ig_user or not ig_pass:
        return {
            "status":   "skipped",
            "method":   "instagrapi",
            "reason":   "INSTAGRAM_USERNAME/PASSWORD not configured",
            "to":       username,
        }

    try:
        from instagrapi import Client  # type: ignore
        cl = Client()
        cl.login(ig_user, ig_pass)
        user_id = cl.user_id_from_username(username)
        cl.direct_send(message, [user_id])
        time.sleep(RATE_LIMIT_SEC)   # respectful rate limiting
        return {"status": "sent", "method": "instagrapi", "to": username, "timestamp": datetime.now().isoformat()}
    except ImportError:
        return {
            "status": "skipped",
            "method": "instagrapi",
            "reason": "instagrapi not installed (pip install instagrapi)",
            "to":     username,
        }
    except Exception as e:
        return {"status": "failed", "method": "instagrapi", "error": str(e), "to": username}


def send_instagram_dm_graph_api(
    instagram_user_id: str,
    message: str,
    access_token: str,
) -> Dict[str, Any]:
    """
    Send DM via Meta Graph API (official).
    Requires: Instagram Business account + Messenger permission.
    """
    if not access_token:
        return {"status": "skipped", "method": "graph_api", "reason": "No access token"}

    payload = json.dumps({
        "recipient": {"id": instagram_user_id},
        "message":   {"text": message},
    }).encode("utf-8")

    params = {"access_token": access_token}
    url = f"https://graph.facebook.com/v18.0/me/messages?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(url, data=payload,
                                  headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read())
            return {"status": "sent", "method": "graph_api", "to": instagram_user_id, "result": result}
    except Exception as e:
        return {"status": "failed", "method": "graph_api", "error": str(e), "to": instagram_user_id}


# ── Outreach tracking ─────────────────────────────────────────────────────────

def log_outreach_result(
    creator: Dict[str, Any],
    email_result: Dict[str, Any],
    dm_result: Dict[str, Any],
    brand_name: str,
) -> None:
    """Append outreach result to CSV log for tracking and deduplication."""
    OUTREACH_LOG.parent.mkdir(parents=True, exist_ok=True)

    file_exists = OUTREACH_LOG.exists()
    with open(OUTREACH_LOG, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow([
                "timestamp", "brand", "creator_name", "platform",
                "profile_link", "email", "email_status",
                "dm_username", "dm_status", "fit_score",
            ])
        writer.writerow([
            datetime.now().isoformat(),
            brand_name,
            creator.get("name", ""),
            creator.get("platform", ""),
            creator.get("profile_link", ""),
            creator.get("contact_email", ""),
            email_result.get("status", ""),
            creator.get("username", ""),
            dm_result.get("status", ""),
            creator.get("brand_fit", {}).get("total_score", ""),
        ])


def execute_outreach_batch(
    creators: List[Dict[str, Any]],
    brand_name: str,
    brand_description: str,
    brand_industry: str,
    dry_run: bool = True,
) -> List[Dict[str, Any]]:
    """
    Execute outreach for a batch of enriched creators.
    dry_run=True: logs what would be sent, does not actually send.
    """
    results = []

    for creator in creators:
        name     = creator.get("name", "Creator")
        email    = creator.get("contact_email")
        username = creator.get("username", "")
        outreach = creator.get("outreach", {})

        email_result = {"status": "no_email_found"}
        dm_result    = {"status": "no_username"}

        subject = f"Collaboration opportunity — {brand_name} × {name}"

        if not dry_run:
            # Live email
            if email and outreach.get("email_pitch"):
                email_result = send_email(
                    email, name, subject,
                    outreach["email_pitch"], brand_name
                )
            # Live DM
            if username and outreach.get("dm_pitch"):
                dm_result = send_instagram_dm_instagrapi(username, outreach["dm_pitch"])
        else:
            # Dry run: simulate
            email_result = {
                "status":        "dry_run",
                "to":            email or "(no email found)",
                "subject":       subject,
                "body_preview":  outreach.get("email_pitch", "")[:100],
            }
            dm_result = {
                "status":   "dry_run",
                "to":       username or "(no username)",
                "message":  outreach.get("dm_pitch", ""),
            }

        log_outreach_result(creator, email_result, dm_result, brand_name)

        results.append({
            "creator":      name,
            "email_result": email_result,
            "dm_result":    dm_result,
        })

    return results