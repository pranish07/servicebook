"""Administrative booking endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.cache import Cache
from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.dependencies import get_app_settings, get_cache
from app.core.pagination import Page, PageParams, page_params
from app.core.schemas import ERROR_RESPONSES
from app.core.time import inclusive_range
from app.db.session import get_db
from app.modules.auth.dependencies import require_roles
from app.modules.bookings import service
from app.modules.bookings.schemas import (
    AdminBookingOut,
    AdminStatsOut,
    BookingDetailOut,
    BookingOut,
    ReopenRequest,
    StatusUpdateRequest,
    booking_out,
)
from app.modules.bookings.state_machine import BookingStatus
from app.modules.users.models import User, UserRole
from app.realtime.events import EventPublisher
from app.realtime.hub import get_publisher

router = APIRouter(prefix="/admin", tags=["Admin"], responses=ERROR_RESPONSES)


@router.get(
    "/bookings",
    response_model=Page[AdminBookingOut],
    summary="List all bookings (admin)",
    description=(
        "Filters: repeatable status, business-timezone date range, service, customer "
        "and q over reference/customer name/email. Customer and service are joined to "
        "avoid N+1 queries."
    ),
)
def list_bookings(
    status_filter: list[BookingStatus] | None = Query(default=None, alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: uuid.UUID | None = None,
    customer_id: uuid.UUID | None = None,
    q: str | None = Query(default=None, max_length=200),
    sort_by: Literal["scheduled_start", "created_at", "status"] = "scheduled_start",
    sort_order: Literal["asc", "desc"] = "desc",
    page: PageParams = Depends(page_params),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Page[AdminBookingOut]:
    tz = ZoneInfo(settings.business_timezone)
    start, end = inclusive_range(date_from, date_to, tz)
    return service.admin_list_bookings(
        db,
        statuses=[item.value for item in status_filter] if status_filter else None,
        date_from=start,
        date_to=end,
        service_id=service_id,
        customer_id=customer_id,
        q=q,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
    )


@router.get(
    "/bookings/{booking_id}",
    response_model=BookingDetailOut,
    summary="Booking details with history and customer (admin)",
)
def get_booking(
    booking_id: uuid.UUID,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> BookingDetailOut:
    return service.admin_get_booking(db, booking_id)


@router.patch(
    "/bookings/{booking_id}/status",
    response_model=BookingOut,
    summary="Change booking status (admin)",
    description=(
        "Only legal transitions from the state machine are accepted. Cancelling requires "
        "a reason. PENDING is reachable only through reopen. expected_version enables "
        "optimistic concurrency."
    ),
)
def change_status(
    booking_id: uuid.UUID,
    payload: StatusUpdateRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    publisher: EventPublisher = Depends(get_publisher),
    cache: Cache = Depends(get_cache),
) -> BookingOut:
    mutation = service.admin_change_status(
        db,
        admin,
        booking_id,
        payload.status,
        reason=payload.reason,
        expected_version=payload.expected_version,
        clock=clock,
    )
    cache.invalidate()
    service.publish_events(mutation.events, publisher)
    return booking_out(mutation.booking)


@router.post(
    "/bookings/{booking_id}/reopen",
    response_model=BookingOut,
    summary="Reopen a cancelled booking (admin)",
    description=(
        "Only from CANCELLED. Requires a 10-500 character reason. Start must be in the "
        "future, service active, and capacity free under the same locked check as creation."
    ),
)
def reopen(
    booking_id: uuid.UUID,
    payload: ReopenRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    publisher: EventPublisher = Depends(get_publisher),
    cache: Cache = Depends(get_cache),
) -> BookingOut:
    mutation = service.reopen_booking(db, admin, booking_id, payload.reason, clock=clock)
    cache.invalidate()
    service.publish_events(mutation.events, publisher)
    return booking_out(mutation.booking)


@router.get(
    "/stats",
    response_model=AdminStatsOut,
    summary="Dashboard statistics (admin)",
    description="Counts, today, next 7 days, 30-day completed revenue, 14-day series, top services.",
)
def stats(
    response: Response,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    cache: Cache = Depends(get_cache),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> AdminStatsOut:
    result, cache_status = service.admin_stats(db, cache, clock, settings)
    response.headers["X-Cache"] = cache_status
    return result
