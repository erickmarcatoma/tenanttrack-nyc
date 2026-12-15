"""Send alert notifications by email or SMS.

SMTP_URL format: smtp://user:password@host:587 (STARTTLS) or smtps://user:password@host:465.
Works with any SMTP provider (Resend, Brevo, Postmark, Gmail app passwords, ...).
"""

import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import unquote, urlsplit

from app.config import get_settings

log = logging.getLogger(__name__)


def _connect(smtp_url: str) -> smtplib.SMTP:
    url = urlsplit(smtp_url)
    if url.scheme not in ("smtp", "smtps"):
        raise ValueError("SMTP_URL must start with smtp:// or smtps://")
    host = url.hostname or "localhost"
    if url.scheme == "smtps":
        server: smtplib.SMTP = smtplib.SMTP_SSL(host, url.port or 465, timeout=20)
    else:
        server = smtplib.SMTP(host, url.port or 587, timeout=20)
        server.starttls()
    if url.username:
        server.login(unquote(url.username), unquote(url.password or ""))
    return server


def send_email(to: str, subject: str, body: str) -> bool:
    """Send a plain-text email. Returns False when email is not configured."""
    settings = get_settings()
    if not settings.smtp_url:
        log.info("SMTP not configured; skipping email.")
        return False
    sender = settings.alerts_from_email or unquote(urlsplit(settings.smtp_url).username or "")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with _connect(settings.smtp_url) as server:
        server.send_message(msg)
    log.info("Alert email sent", extra={"event": "alert_email_sent"})
    return True


def send_sms(to: str, body: str) -> bool:
    if not get_settings().sms_api_key:
        log.info("SMS not configured; skipping SMS.")
        return False
    # Not planned for v1: email only.
    raise NotImplementedError
