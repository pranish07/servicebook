"""Booking use cases: creation with locking, lifecycle, lists and stats."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cache import Cache
from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.logging import get_logger
from app.core.pagination import Page, PageParams, build_page
from app.modules.bookings import repository
from app.modules.bookings.capacity import peak_concurrency
from app.modules.bookings.models import Booking, BookingStatusHistory
from app.modules.bookings.policy import customer_cancellation_denial
from app.modules.bookings.reference import generate_reference
from app.modules.bookings.schemas import (
    AdminBookingOut,
    AdminStatsOut,
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingSummaryOut,
    CustomerSummary,
    DailyCount,
    HistoryOut,
    TopService,
    booking_out,
)
from app.modules.bookings.state_machine import (
    BookingStatus,
    HistoryAction,
    assert_transition,
)
from app.modules.notifications import service as notification_service
from app.modules.notifications.models import NotificationType
from app.modules.services import repository as service_repository
from app.modules.services.models import Service
from app.modules.services.service import validate_requested_start
from app.modules.users import repository as user_repository
from app.modules.users.models import User, UserRole
from app.realtime.events import (
    EventPublisher,
    booking_created_event,
    booking_updated_event,
    notification_event,
)

IDEMPOTENCY_MIN_LENGTH = 8
IDEMPOTENCY_MAX_LENGTH = 64


@dataclass
class BookingMutation:
    booking: Booking
    created: bool = False
    replayed: bool = False
    events: list[dict[str, Any]] = field(default_factory=list)


def create_booking(
    db: Session,
    customer: User,
    payload: BookingCreate,
    *,
    idempotency_key: str | None,
    clock: Clock,
    settings: Settings,
) -> BookingMutation:
    _validate_idempotency_key(idempotency_key)
    if payload.scheduled_start.tzinfo is None or payload.scheduled_start.utcoffset() is None:
        raise UnprocessableError(
            "INVALID_BOOKING_TIME",
            "The requested booking time is not available.",
            {"reason": "NAIVE_DATETIME"},
        )
    fingerprint = _fingerprint(payload)
    now = clock.now()

    # Serialise every booking mutation for one service.
    service = service_repository.get_by_id_for_update(db, payload.service_id)
    if service is None:
        raise NotFoundError("SERVICE_NOT_FOUND", "Service not found.")
    if not service.is_active:
        raise ConflictError("SERVICE_INACTIVE", "This service is not accepting bookings.")

    if idempotency_key is not None:
        existing = repository.get_by_idempotency(db, customer.id, idempotency_key)
        if existing is not None:
            if existing.idempotency_fingerprint != fingerprint:
                raise UnprocessableError(
                    "IDEMPOTENCY_KEY_REUSED",
                    "This Idempotency-Key was already used with a different request payload.",
                    {"reason": "PAYLOAD_MISMATCH"},
                )
            db.commit()
            return BookingMutation(booking=existing, replayed=True)

    validate_requested_start(service, payload.scheduled_start, clock, settings)

    if repository.find_duplicate(db, customer.id, service.id, payload.scheduled_start) is not None:
        raise ConflictError(
            "DUPLICATE_BOOKING",
            "You already have an active booking for this service at this time.",
        )

    end = payload.scheduled_start + timedelta(minutes=service.duration_minutes)
    existing_intervals = repository.active_intervals_for_service(
        db, service.id, payload.scheduled_start, end
    )
    if peak_concurrency([*existing_intervals, (payload.scheduled_start, end)]) > service.capacity:
        raise ConflictError(
            "SLOT_UNAVAILABLE", "This slot is no longer available. Please pick another time."
        )

    booking, inserted = _insert_with_reference(
        db, service, customer, payload, fingerprint, idempotency_key
    )
    if not inserted:
        db.commit()
        return BookingMutation(booking=booking, replayed=True)

    repository.add_history(
        db,
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=None,
            to_status=BookingStatus.PENDING.value,
            action=HistoryAction.CREATED.value,
            changed_by_id=customer.id,
        ),
    )
    admins = user_repository.list_active_admins(db)
    admin_notifications = notification_service.notify_admins_booking_created(
        db, booking, admins, now
    )
    db.commit()

    events = [
        booking_created_event(booking, [str(admin.id) for admin in admins]),
        *[notification_event(item) for item in admin_notifications],
    ]
    return BookingMutation(booking=booking, created=True, events=events)


def _insert_with_reference(
    db: Session,
    service: Service,
    customer: User,
    payload: BookingCreate,
    fingerprint: str,
    idempotency_key: str | None,
) -> tuple[Booking, bool]:
    for _ in range(5):
        booking = Booking(
            reference=generate_reference(),
            customer_id=customer.id,
            service_id=service.id,
            status=BookingStatus.PENDING.value,
            scheduled_start=payload.scheduled_start,
            scheduled_end=payload.scheduled_start + timedelta(minutes=service.duration_minutes),
            service_name_snapshot=service.name,
            price_snapshot=service.price,
            contact_name=payload.contact_name,
            contact_phone=payload.contact_phone,
            service_address=payload.service_address,
            notes=payload.notes,
            idempotency_key=idempotency_key,
            idempotency_fingerprint=fingerprint if idempotency_key else None,
            version=1,
        )
        try:
            with db.begin_nested():
                db.add(booking)
                db.flush()
            return booking, True
        except IntegrityError as exc:
            if booking in db:
                db.expunge(booking)
            constraint = _constraint_name(exc)
            if constraint == "uq_bookings_reference":
                continue
            if constraint == "uq_bookings_customer_idempotency" and idempotency_key:
                existing = repository.get_by_idempotency(db, customer.id, idempotency_key)
                if existing is not None:
                    if existing.idempotency_fingerprint != fingerprint:
                        raise UnprocessableError(
                            "IDEMPOTENCY_KEY_REUSED",
                            "This Idempotency-Key was already used with a different payload.",
                            {"reason": "PAYLOAD_MISMATCH"},
                        ) from exc
                    return existing, False
            raise
    raise ConflictError(
        "REFERENCE_GENERATION_FAILED", "Could not allocate a booking reference; retry."
    )


def _constraint_name(exc: IntegrityError) -> str | None:
    original = exc.orig
    diag = getattr(original, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return str(name) if name else None


def _validate_idempotency_key(key: str | None) -> None:
    if key is None:
        return
    if not IDEMPOTENCY_MIN_LENGTH <= len(key) <= IDEMPOTENCY_MAX_LENGTH:
        raise UnprocessableError(
            "VALIDATION_ERROR",
            f"Idempotency-Key must be {IDEMPOTENCY_MIN_LENGTH}-{IDEMPOTENCY_MAX_LENGTH} characters.",
            [
                {
                    "field": "Idempotency-Key",
                    "message": f"length must be {IDEMPOTENCY_MIN_LENGTH}-{IDEMPOTENCY_MAX_LENGTH}",
                }
            ],
        )


def _fingerprint(payload: BookingCreate) -> str:
    canonical = json.dumps(
        {
            "service_id": str(payload.service_id),
            "scheduled_start": payload.scheduled_start.astimezone(UTC).isoformat(),
            "contact_name": payload.contact_name,
            "contact_phone": payload.contact_phone,
            "service_address": payload.service_address,
            "notes": payload.notes,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_booking_detail(db: Session, user: User, booking_id: uuid.UUID) -> BookingDetailOut:
    customer_id = user.id if user.role == UserRole.CUSTOMER.value else None
    booking = repository.get_detail(db, booking_id, customer_id=customer_id)
    if booking is None:
        raise NotFoundError("BOOKING_NOT_FOUND", "Booking not found.")
    detail = BookingDetailOut(
        **booking_out(booking).model_dump(),
        history=[HistoryOut.model_validate(item) for item in booking.history],
        customer=CustomerSummary.model_validate(booking.customer),
    )
    return detail


def list_my_bookings(
    db: Session,
    user: User,
    *,
    statuses: list[str] | None,
    date_from: datetime | None,
    date_to: datetime | None,
    service_id: uuid.UUID | None,
    sort_by: str,
    sort_order: str,
    page: PageParams,
) -> Page[BookingOut]:
    rows, total = repository.list_for_customer(
        db,
        user.id,
        statuses=statuses,
        date_from=date_from,
        date_to=date_to,
        service_id=service_id,
        sort_by=sort_by,
        sort_order=sort_order,
        offset=page.offset,
        limit=page.page_size,
    )
    return build_page([booking_out(row) for row in rows], total, page)


def summary(db: Session, user: User, clock: Clock) -> BookingSummaryOut:
    counts = {status.value: 0 for status in BookingStatus}
    for status, count in repository.summary_counts(db, user.id):
        counts[status] = count
    upcoming = repository.upcoming(db, user.id, clock.now(), limit=3)
    return BookingSummaryOut(counts=counts, upcoming=[booking_out(booking) for booking in upcoming])


def cancel_booking(
    db: Session,
    customer: User,
    booking_id: uuid.UUID,
    reason: str | None,
    *,
    clock: Clock,
    settings: Settings,
) -> BookingMutation:
    now = clock.now()
    booking = repository.get_for_update(db, booking_id)
    if booking is None or booking.customer_id != customer.id:
        raise NotFoundError("BOOKING_NOT_FOUND", "Booking not found.")

    assert_transition(booking.status, BookingStatus.CANCELLED, UserRole.CUSTOMER)
    denial = customer_cancellation_denial(
        booking.status, booking.scheduled_start, now, settings.cancellation_window_hours
    )
    if denial is not None:
        raise ConflictError(
            "CANCELLATION_NOT_ALLOWED",
            "This booking can no longer be cancelled online.",
            {"reason": denial.value},
        )

    previous = booking.status
    booking.status = BookingStatus.CANCELLED.value
    booking.cancelled_at = now
    booking.cancelled_by_id = customer.id
    booking.cancellation_reason = reason
    booking.version += 1
    repository.add_history(
        db,
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=previous,
            to_status=BookingStatus.CANCELLED.value,
            action=HistoryAction.CANCELLED_BY_CUSTOMER.value,
            changed_by_id=customer.id,
            reason=reason,
        ),
    )
    admins = user_repository.list_active_admins(db)
    admin_notifications = notification_service.notify_admins_customer_cancelled(
        db, booking, admins, now
    )
    db.commit()
    events = [
        booking_updated_event(booking, str(customer.id), [str(admin.id) for admin in admins]),
        *[notification_event(item) for item in admin_notifications],
    ]
    return BookingMutation(booking=booking, events=events)


def admin_change_status(
    db: Session,
    admin: User,
    booking_id: uuid.UUID,
    target: BookingStatus,
    *,
    reason: str | None,
    expected_version: int | None,
    clock: Clock,
) -> BookingMutation:
    now = clock.now()
    booking = repository.get_for_update(db, booking_id)
    if booking is None:
        raise NotFoundError("BOOKING_NOT_FOUND", "Booking not found.")
    if expected_version is not None and expected_version != booking.version:
        raise ConflictError(
            "VERSION_CONFLICT",
            "This booking changed since you loaded it. Refresh and try again.",
            {"current_version": booking.version, "expected_version": expected_version},
        )
    if target is BookingStatus.PENDING:
        raise ConflictError(
            "INVALID_STATUS_TRANSITION",
            "PENDING can only be reached through the reopen endpoint.",
            {
                "current": booking.status,
                "requested": target.value,
                "allowed": ["PENDING"],
            },
        )
    previous = booking.status
    assert_transition(previous, target, UserRole.ADMIN)

    if target is BookingStatus.CANCELLED:
        cleaned = (reason or "").strip()
        if len(cleaned) < 10:
            raise UnprocessableError(
                "VALIDATION_ERROR",
                "A cancellation reason of at least 10 characters is required.",
                [{"field": "reason", "message": "minimum length is 10"}],
            )
        booking.cancelled_at = now
        booking.cancelled_by_id = admin.id
        booking.cancellation_reason = cleaned
    booking.status = target.value
    booking.version += 1
    repository.add_history(
        db,
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=previous,
            to_status=target.value,
            action=HistoryAction.TRANSITION.value,
            changed_by_id=admin.id,
            reason=reason,
        ),
    )
    customer_notification = notification_service.notify_customer_status(
        db,
        booking,
        now=now,
        notification_type=NotificationType.BOOKING_STATUS_CHANGED,
        title="Booking updated",
        body=f"Your booking {booking.reference} is now {target.value.replace('_', ' ').title()}.",
    )
    admins = user_repository.list_active_admins(db)
    db.commit()
    events = [
        booking_updated_event(booking, str(booking.customer_id), [str(item.id) for item in admins]),
        notification_event(customer_notification),
    ]
    return BookingMutation(booking=booking, events=events)


def reopen_booking(
    db: Session,
    admin: User,
    booking_id: uuid.UUID,
    reason: str,
    *,
    clock: Clock,
) -> BookingMutation:
    now = clock.now()
    booking = repository.get_for_update(db, booking_id)
    if booking is None:
        raise NotFoundError("BOOKING_NOT_FOUND", "Booking not found.")
    if booking.status != BookingStatus.CANCELLED.value:
        raise ConflictError("BOOKING_NOT_REOPENABLE", "Only cancelled bookings can be reopened.")
    if booking.scheduled_start <= now:
        raise ConflictError(
            "BOOKING_NOT_REOPENABLE",
            "The booking start time has passed.",
            {"reason": "START_IN_PAST"},
        )

    service = service_repository.get_by_id_for_update(db, booking.service_id)
    if service is None or not service.is_active:
        raise ConflictError("SERVICE_INACTIVE", "This service is inactive.")

    existing_intervals = repository.active_intervals_for_service(
        db, service.id, booking.scheduled_start, booking.scheduled_end
    )
    if (
        peak_concurrency([*existing_intervals, (booking.scheduled_start, booking.scheduled_end)])
        > service.capacity
    ):
        raise ConflictError(
            "SLOT_UNAVAILABLE", "The slot is occupied; the booking cannot be reopened."
        )

    booking.status = BookingStatus.PENDING.value
    booking.cancelled_at = None
    booking.cancelled_by_id = None
    booking.cancellation_reason = None
    booking.version += 1
    repository.add_history(
        db,
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=BookingStatus.CANCELLED.value,
            to_status=BookingStatus.PENDING.value,
            action=HistoryAction.REOPENED.value,
            changed_by_id=admin.id,
            reason=reason,
        ),
    )
    customer_notification = notification_service.notify_customer_status(
        db,
        booking,
        now=now,
        notification_type=NotificationType.BOOKING_REOPENED,
        title="Booking reopened",
        body=f"Your booking {booking.reference} has been reopened and is awaiting confirmation.",
    )
    admins = user_repository.list_active_admins(db)
    db.commit()
    events = [
        booking_updated_event(booking, str(booking.customer_id), [str(item.id) for item in admins]),
        notification_event(customer_notification),
    ]
    return BookingMutation(booking=booking, events=events)


def admin_list_bookings(
    db: Session,
    *,
    statuses: list[str] | None,
    date_from: datetime | None,
    date_to: datetime | None,
    service_id: uuid.UUID | None,
    customer_id: uuid.UUID | None,
    q: str | None,
    sort_by: str,
    sort_order: str,
    page: PageParams,
) -> Page[AdminBookingOut]:
    rows, total = repository.admin_list(
        db,
        statuses=statuses,
        date_from=date_from,
        date_to=date_to,
        service_id=service_id,
        customer_id=customer_id,
        q=q,
        sort_by=sort_by,
        sort_order=sort_order,
        offset=page.offset,
        limit=page.page_size,
    )
    items = [
        AdminBookingOut(
            **booking_out(row).model_dump(),
            customer=CustomerSummary.model_validate(row.customer),
        )
        for row in rows
    ]
    return build_page(items, total, page)


def admin_get_booking(db: Session, booking_id: uuid.UUID) -> BookingDetailOut:
    booking = repository.get_detail(db, booking_id, customer_id=None)
    if booking is None:
        raise NotFoundError("BOOKING_NOT_FOUND", "Booking not found.")
    return BookingDetailOut(
        **booking_out(booking).model_dump(),
        history=[HistoryOut.model_validate(item) for item in booking.history],
        customer=CustomerSummary.model_validate(booking.customer),
    )


def admin_stats(
    db: Session, cache: Cache, clock: Clock, settings: Settings
) -> tuple[AdminStatsOut, str]:
    tz = ZoneInfo(settings.business_timezone)
    now = clock.now()
    today = now.astimezone(tz).date()

    def load() -> dict[str, Any]:
        day_start = datetime.combine(today, datetime.min.time(), tzinfo=tz)
        day_end = day_start + timedelta(days=1)
        counts = {status.value: 0 for status in BookingStatus}
        counts.update(repository.stats_counts(db))
        per_day_rows = dict(
            repository.per_day(
                db,
                day_start - timedelta(days=13),
                day_end,
                settings.business_timezone,
            )
        )
        days = [
            DailyCount(
                date=(today - timedelta(days=offset)).isoformat(),
                count=per_day_rows.get(today - timedelta(days=offset), 0),
            )
            for offset in range(13, -1, -1)
        ]
        revenue = repository.completed_revenue(db, day_start - timedelta(days=30), day_end)
        result = AdminStatsOut(
            counts_by_status=counts,
            today=repository.bookings_between(db, day_start, day_end),
            next_7_days=repository.bookings_between(db, day_end, day_start + timedelta(days=8)),
            completed_revenue_30d=Decimal(str(revenue or 0)),
            bookings_per_day=days,
            top_services=[
                TopService(service_id=row[0], name=row[1], bookings=row[2])
                for row in repository.top_services(db, day_start - timedelta(days=30), day_end)
            ],
            timezone=settings.business_timezone,
        )
        return result.model_dump(mode="json")

    lookup = cache.load(
        scope="admin",
        route="admin.stats",
        params={"date": today.isoformat()},
        ttl_seconds=30,
        loader=load,
    )
    return AdminStatsOut.model_validate(lookup.value), lookup.status


logger = get_logger(__name__)


def publish_events(events: list[dict[str, Any]], publisher: EventPublisher) -> None:
    for event in events:
        try:
            publisher.publish(event)
        except Exception:  # publishing is explicitly best-effort
            logger.warning("realtime_publish_failed", extra={"event_type": event.get("type")})


__all__ = [
    "BookingMutation",
    "admin_change_status",
    "admin_get_booking",
    "admin_list_bookings",
    "admin_stats",
    "cancel_booking",
    "create_booking",
    "get_booking_detail",
    "list_my_bookings",
    "publish_events",
    "reopen_booking",
    "summary",
]
