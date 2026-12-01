"""Notification creation (inside the booking transaction) and read endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.pagination import Page, PageParams, build_page
from app.modules.bookings.models import Booking
from app.modules.notifications import repository
from app.modules.notifications.models import EmailStatus, Notification, NotificationType
from app.modules.notifications.schemas import NotificationOut
from app.modules.users.models import User

TYPE_TITLES = {
    NotificationType.BOOKING_CREATED: "New booking",
    NotificationType.BOOKING_STATUS_CHANGED: "Booking updated",
    NotificationType.BOOKING_CANCELLED: "Booking cancelled",
    NotificationType.BOOKING_REOPENED: "Booking reopened",
}


def add_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    booking: Booking,
    notification_type: NotificationType,
    title: str,
    body: str,
    now: datetime,
    email_status: EmailStatus,
    extra: dict[str, Any] | None = None,
) -> Notification:
    data: dict[str, Any] = {
        "booking_id": str(booking.id),
        "reference": booking.reference,
        "status": booking.status,
        "service_name": booking.service_name_snapshot,
        "scheduled_start": booking.scheduled_start.isoformat(),
    }
    if extra:
        data.update(extra)
    notification = Notification(
        user_id=user_id,
        booking_id=booking.id,
        type=notification_type.value,
        title=title,
        body=body,
        data=data,
        email_status=email_status.value,
        next_attempt_at=now if email_status is EmailStatus.PENDING else None,
    )
    return repository.add(db, notification)


def notify_admins_booking_created(
    db: Session, booking: Booking, admins: list[User], now: datetime
) -> list[Notification]:
    created = []
    for admin in admins:
        created.append(
            add_notification(
                db,
                user_id=admin.id,
                booking=booking,
                notification_type=NotificationType.BOOKING_CREATED,
                title="New booking request",
                body=(
                    f"{booking.contact_name} booked {booking.service_name_snapshot} "
                    f"for {booking.scheduled_start.isoformat()}."
                ),
                now=now,
                email_status=EmailStatus.SKIPPED,
            )
        )
    return created


def notify_customer_status(
    db: Session,
    booking: Booking,
    *,
    now: datetime,
    notification_type: NotificationType,
    title: str,
    body: str,
) -> Notification:
    return add_notification(
        db,
        user_id=booking.customer_id,
        booking=booking,
        notification_type=notification_type,
        title=title,
        body=body,
        now=now,
        email_status=EmailStatus.PENDING,
    )


def notify_admins_customer_cancelled(
    db: Session, booking: Booking, admins: list[User], now: datetime
) -> list[Notification]:
    created = []
    for admin in admins:
        created.append(
            add_notification(
                db,
                user_id=admin.id,
                booking=booking,
                notification_type=NotificationType.BOOKING_CANCELLED,
                title="Booking cancelled by customer",
                body=(
                    f"{booking.reference} for {booking.service_name_snapshot} was cancelled "
                    "by the customer."
                ),
                now=now,
                email_status=EmailStatus.SKIPPED,
            )
        )
    return created


def list_notifications(
    db: Session, user: User, *, unread_only: bool, page: PageParams
) -> Page[NotificationOut]:
    rows, total = repository.list_for_user(
        db, user.id, unread_only=unread_only, offset=page.offset, limit=page.page_size
    )
    return build_page([NotificationOut.model_validate(row) for row in rows], total, page)


def unread_count(db: Session, user: User) -> int:
    return repository.unread_count(db, user.id)


def mark_read(
    db: Session, user: User, notification_id: uuid.UUID, now: datetime
) -> NotificationOut:
    notification = repository.get_for_user(db, notification_id, user.id)
    if notification is None:
        raise NotFoundError("NOTIFICATION_NOT_FOUND", "Notification not found.")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = now
        db.commit()
    return NotificationOut.model_validate(notification)


def mark_all_read(db: Session, user: User, now: datetime) -> int:
    updated = repository.mark_all_read(db, user.id, now)
    db.commit()
    return updated
