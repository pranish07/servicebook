"""Outbox delivery with SKIP LOCKED and exponential backoff.

Claiming, sending effects and the status update are committed together. A crash
after an external send but before commit can redeliver; delivery is therefore
at-least-once, which is the honest guarantee of this design.
"""

from __future__ import annotations

import smtplib
from datetime import timedelta
from email.message import EmailMessage
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.logging import get_logger
from app.modules.notifications.models import EmailStatus, Notification
from app.modules.users.models import User

logger = get_logger(__name__)
BATCH_SIZE = 20


class EmailBackend(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class ConsoleEmailBackend:
    def send(self, to: str, subject: str, body: str) -> None:
        logger.info(
            "email_console_delivery",
            extra={"to": to, "subject": subject, "body": body},
        )


class SMTPEmailBackend:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, to: str, subject: str, body: str) -> None:
        if not self.settings.smtp_host:
            raise RuntimeError("SMTP_HOST is not configured")
        message = EmailMessage()
        message["From"] = self.settings.smtp_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
            if self.settings.smtp_starttls:
                smtp.starttls()
            if self.settings.smtp_username:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password or "")
            smtp.send_message(message)


def build_email_backend(settings: Settings) -> EmailBackend:
    if settings.email_backend == "smtp":
        return SMTPEmailBackend(settings)
    return ConsoleEmailBackend()


def process_due_notifications(
    db: Session,
    backend: EmailBackend,
    settings: Settings,
    limit: int = BATCH_SIZE,
) -> int:
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(Notification)
            .where(
                Notification.email_status == EmailStatus.PENDING.value,
                Notification.next_attempt_at.is_not(None),
                Notification.next_attempt_at <= now,
            )
            .order_by(Notification.next_attempt_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    delivered = 0
    for notification in rows:
        user = db.get(User, notification.user_id)
        if user is None or not user.is_active:
            notification.email_status = EmailStatus.SKIPPED.value
            notification.next_attempt_at = None
            continue
        try:
            backend.send(
                to=user.email,
                subject=notification.title,
                body=notification.body,
            )
        except Exception as exc:
            notification.email_attempts += 1
            notification.email_last_error = str(exc)[:500]
            if notification.email_attempts >= settings.email_max_attempts:
                notification.email_status = EmailStatus.FAILED.value
                notification.next_attempt_at = None
            else:
                notification.next_attempt_at = now + timedelta(
                    minutes=min(2**notification.email_attempts, 60)
                )
            logger.warning(
                "email_delivery_failed",
                extra={"notification_id": str(notification.id)},
            )
        else:
            notification.email_status = EmailStatus.SENT.value
            notification.email_attempts += 1
            notification.email_last_error = None
            notification.next_attempt_at = None
            delivered += 1
    db.commit()
    return delivered


def cleanup_refresh_tokens(db: Session, before: object) -> int:
    from datetime import datetime

    from app.modules.users.repository import delete_expired_refresh_tokens

    if not isinstance(before, datetime):
        raise TypeError("cleanup cutoff must be a datetime")
    deleted = delete_expired_refresh_tokens(db, before)
    db.commit()
    return deleted
