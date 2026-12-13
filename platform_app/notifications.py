"""Email notifications for the authenticated platform.

Delivery uses only the standard-library SMTP client and configuration from the
app (``SMTP_HOST``, ``SMTP_PORT``, ``SMTP_USER``, ``SMTP_PASSWORD``,
``SMTP_FROM``). It is a no-op unless ``SMTP_HOST`` is explicitly configured, so
a default install never sends real external email. For local verification use
the Mailpit compose file bound to loopback (``compose.platform-mailpit.yml``).
"""

from __future__ import annotations

import smtplib
from collections.abc import Iterable
from email.message import EmailMessage

from flask import current_app

from .extensions import db
from .models import NotificationPreference, User

VALID_PREFERENCES = frozenset({"email_incident", "email_deployment", "email_task", "in_app"})


def _recipients(recipients: str | Iterable[str]) -> list[str]:
    if isinstance(recipients, str):
        return [recipients]
    return [str(address) for address in recipients]


def send_email(subject: str, body: str, recipients: str | Iterable[str]) -> bool:
    """Send one plain-text email. Returns True only on successful handoff.

    When SMTP_HOST is unset this is a deliberate no-op with a clear log line.
    No exception is raised: notifications must never break a user action.
    """
    host = current_app.config.get("SMTP_HOST")
    if not host:
        current_app.logger.warning("email_skipped", extra={"reason": "SMTP_HOST is not configured"})
        return False

    addresses = _recipients(recipients)
    if not addresses:
        return False

    port = int(current_app.config.get("SMTP_PORT") or 587)
    user = current_app.config.get("SMTP_USER")
    password = current_app.config.get("SMTP_PASSWORD")
    sender = current_app.config.get("SMTP_FROM") or user or "platform@localhost"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(addresses)
    message.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if user and password:
                smtp.starttls()
                smtp.login(user, password)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        # Log the failure class only - never credentials, headers or bodies.
        current_app.logger.error(
            "email_failed",
            extra={"reason": type(exc).__name__},
        )
        return False

    current_app.logger.info("email_sent", extra={"count": len(addresses)})
    return True


def send_pref_email(user_id: int, preference: str, subject: str, body: str) -> bool:
    """Send email only when the user's notification preference allows it."""
    if preference not in VALID_PREFERENCES:
        raise ValueError(f"Unknown notification preference: {preference}")
    if not current_app.config.get("SMTP_HOST"):
        # Avoid a database query in the common unconfigured case.
        return send_email(subject, body, [])

    prefs = db.session.get(NotificationPreference, user_id)
    if prefs is None or not getattr(prefs, preference):
        return False
    user = db.session.get(User, user_id)
    if user is None or not user.is_active or not user.email:
        return False
    return send_email(subject, body, [user.email])
