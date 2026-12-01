"""Event envelopes shared by booking services and the WebSocket hub.

Events are hints: clients invalidate query keys and refetch. Correctness never
depends on delivery, so publishing is best-effort and happens after commit.
"""

from __future__ import annotations

from typing import Any, Protocol

from app.modules.bookings.models import Booking
from app.modules.notifications.models import Notification


class EventPublisher(Protocol):
    def publish(self, event: dict[str, Any]) -> None: ...


class NoopPublisher:
    def publish(self, event: dict[str, Any]) -> None:
        return None


def booking_payload(booking: Booking) -> dict[str, Any]:
    return {
        "id": str(booking.id),
        "reference": booking.reference,
        "status": booking.status,
        "service_id": str(booking.service_id),
        "service_name": booking.service_name_snapshot,
        "scheduled_start": booking.scheduled_start.isoformat(),
        "scheduled_end": booking.scheduled_end.isoformat(),
        "version": booking.version,
    }


def booking_created_event(booking: Booking, admin_ids: list[str]) -> dict[str, Any]:
    return {
        "type": "booking.created",
        "roles": ["ADMIN"],
        "user_ids": admin_ids,
        "payload": booking_payload(booking),
    }


def booking_updated_event(
    booking: Booking, customer_id: str, admin_ids: list[str]
) -> dict[str, Any]:
    return {
        "type": "booking.updated",
        "roles": ["ADMIN"],
        "user_ids": [customer_id, *admin_ids],
        "payload": booking_payload(booking),
    }


def notification_event(notification: Notification) -> dict[str, Any]:
    return {
        "type": "notification.created",
        "roles": [],
        "user_ids": [str(notification.user_id)],
        "payload": {
            "id": str(notification.id),
            "booking_id": str(notification.booking_id) if notification.booking_id else None,
            "type": notification.type,
            "title": notification.title,
            "body": notification.body,
            "data": notification.data,
            "is_read": notification.is_read,
            "created_at": notification.created_at.isoformat(),
        },
    }
