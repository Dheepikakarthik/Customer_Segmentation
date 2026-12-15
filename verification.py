"""Email one-time codes (OTP) used to confirm a person's email address at their first sign-in.

Safe by design: the code is random, stored only as a salted hash, works once, expires after 10 minutes,
allows 5 wrong tries, and cannot be re-sent more than once a minute.
"""
import hmac
import os
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage

import streamlit as st

from auth import EMAIL_RULE, connect, mark_verified

CODE_LENGTH = 6
VALID_FOR = 10 * 60      # seconds
MAX_TRIES = 5
RESEND_WAIT = 60         # seconds


# ------------------------------------------------------------------ settings

def _setting(name: str, default: str = "") -> str:
    """Read from .streamlit/secrets.toml [email] first, then from environment variables (SMTP_HOST ...)."""
    try:
        value = st.secrets["email"].get(name)
    except Exception:
        value = None
    if value in (None, ""):
        value = os.environ.get(f"SMTP_{name.upper()}", default)
    return str(value) if value is not None else default


def dev_mode() -> bool:
    """Testing only: show the code on screen instead of emailing it."""
    try:
        flag = st.secrets["email"].get("dev_mode")
    except Exception:
        flag = None
    return str(flag if flag is not None else os.environ.get("OTP_DEV_MODE", "")).strip().lower() in ("1", "true", "yes")


def email_ready() -> bool:
    return bool(_setting("host") and _setting("user") and _setting("password"))


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:1]}{'•' * max(len(name) - 1, 2)}@{domain}"


# ------------------------------------------------------------------ sending

def send_email(to: str, subject: str, text: str, html: str = "") -> tuple[bool, str]:
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, to
    msg["From"] = _setting("sender") or _setting("user")
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    host, port = _setting("host"), int(_setting("port", "587") or 587)
    try:
        context = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=20) as server:
                server.login(_setting("user"), _setting("password"))
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as server:
                server.starttls(context=context)
                server.login(_setting("user"), _setting("password"))
                server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        return False, "The email account details are wrong, so the code could not be sent. Please tell the shop."
    except (smtplib.SMTPException, OSError):
        return False, "We could not send the email right now. Please try again in a moment."
    return True, "Sent."


def _email_body(code: str) -> tuple[str, str]:
    minutes = VALID_FOR // 60
    text = (f"Your verification code is {code}\n\nIt works for {minutes} minutes. "
            "If you did not ask for it, you can ignore this email.")
    html = (f'<div style="font-family:Arial,sans-serif;max-width:420px;margin:auto;padding:24px;border:1px solid #e7dffa;'
            f'border-radius:14px"><h2 style="color:#1d1456;margin:0 0 8px">Confirm your email</h2>'
            f'<p style="color:#4a447a">Enter this code to finish signing in:</p>'
            f'<p style="font-size:34px;letter-spacing:8px;font-weight:700;color:#6d3fd0;margin:12px 0">{code}</p>'
            f'<p style="color:#7a74a3;font-size:13px">It works for {minutes} minutes. '
            f'If you did not ask for it, you can ignore this email.</p></div>')
    return text, html


# ------------------------------------------------------------------ the code itself

def _digest(salt: str, username: str, code: str) -> str:
    return hmac.new(salt.encode(), f"{username}:{code}".encode(), "sha256").hexdigest()


def issue_otp(username: str, email: str) -> dict:
    """Make a new code and email it. Returns {'ok', 'message'} (plus 'dev_code' in test mode)."""
    email = email.strip().lower()
    if not EMAIL_RULE.match(email):
        return {"ok": False, "message": "Please enter a valid email address."}
    if not dev_mode() and not email_ready():
        return {"ok": False, "message": "Email sending isn't set up yet. The administrator needs to add the email "
                                        "settings (see the README)."}
    now = int(time.time())
    with connect() as conn:
        row = conn.execute("SELECT last_sent FROM email_otps WHERE username = ?", (username,)).fetchone()
        if row and now - row[0] < RESEND_WAIT:
            return {"ok": False, "message": f"Please wait {RESEND_WAIT - (now - row[0])} seconds before asking for a new code."}
        if conn.execute("SELECT 1 FROM users WHERE lower(email) = ? AND verified = 1 AND username <> ?",
                        (email, username)).fetchone():
            return {"ok": False, "message": "That email is already used by another account."}
        code = "".join(secrets.choice("0123456789") for _ in range(CODE_LENGTH))
        salt = secrets.token_hex(8)
        conn.execute("INSERT OR REPLACE INTO email_otps (username, email, code_hash, salt, expires_at, attempts, last_sent) "
                     "VALUES (?, ?, ?, ?, ?, 0, ?)", (username, email, _digest(salt, username, code), salt, now + VALID_FOR, now))
    if dev_mode():
        return {"ok": True, "message": "Test mode: no email was sent.", "dev_code": code}
    sent, problem = send_email(email, f"Your verification code: {code}", *_email_body(code))
    if not sent:
        with connect() as conn:
            conn.execute("DELETE FROM email_otps WHERE username = ?", (username,))
        return {"ok": False, "message": problem}
    return {"ok": True, "message": f"We sent a 6-digit code to {mask_email(email)}."}


def check_otp(username: str, code: str) -> tuple[bool, str]:
    """True (and the account is marked verified) when the code is right, unused and not expired."""
    code = re.sub(r"\D", "", code or "")
    now = int(time.time())
    with connect() as conn:
        row = conn.execute("SELECT email, code_hash, salt, expires_at, attempts FROM email_otps WHERE username = ?",
                           (username,)).fetchone()
        if not row:
            return False, "No code has been sent yet. Please ask for a new one."
        email, stored, salt, expires, attempts = row
        if now > expires:
            conn.execute("DELETE FROM email_otps WHERE username = ?", (username,))
            return False, "That code has expired. Please ask for a new one."
        if not hmac.compare_digest(_digest(salt, username, code), stored):
            if attempts + 1 >= MAX_TRIES:
                conn.execute("DELETE FROM email_otps WHERE username = ?", (username,))
                return False, "Too many wrong tries. Please ask for a new code."
            conn.execute("UPDATE email_otps SET attempts = attempts + 1 WHERE username = ?", (username,))
            return False, f"That code isn't right. {MAX_TRIES - attempts - 1} tries left."
        conn.execute("DELETE FROM email_otps WHERE username = ?", (username,))   # a code works only once
    return mark_verified(username, email)
