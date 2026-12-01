"""Customer booking endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.cache import Cache
from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.dependencies import get_app_settings, get_cache, get_rate_limiter
from app.core.pagination import Page, PageParams, page_params
from app.core.rate_limit import RateLimiter
from app.core.schemas import ERROR_RESPONSES
from app.core.time import inclusive_range
from app.db.session import get_db
from app.modules.auth.dependencies import require_roles
from app.modules.bookings import service
from app.modules.bookings.schemas import (
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingSummaryOut,
    CancelBookingRequest,
    booking_out,
)
from app.modules.bookings.state_machine import BookingStatus
from app.modules.users.models import User, UserRole
from app.realtime.events import EventPublisher
from app.realtime.hub import get_publisher

router = APIRouter(prefix="/bookings", tags=["Bookings"], responses=ERROR_RESPONSES)


@router.post(
    "",
    response_model=BookingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a booking",
    description=(
        "Creates a PENDING booking. Concurrency is serialised per service with a row "
        "lock and checked with a peak-concurrency sweep line. Supports Idempotency-Key."
    ),
)
def create_booking(
    payload: BookingCreate,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=64),
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
    publisher: EventPublisher = Depends(get_publisher),
    cache: Cache = Depends(get_cache),
) -> BookingOut:
    limiter.check(f"booking-create:{customer.id}", limit=20, window_seconds=60)
    mutation = service.create_booking(
        db,
        customer,
        payload,
        idempotency_key=idempotency_key,
        clock=clock,
        settings=settings,
    )
    cache.invalidate()
    if mutation.replayed:
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replay"] = "true"
    else:
        response.headers["Location"] = f"/api/v1/bookings/{mutation.booking.id}"
    service.publish_events(mutation.events, publisher)
    return booking_out(mutation.booking)


@router.get(
    "",
    response_model=Page[BookingOut],
    summary="List my bookings",
)
def list_my_bookings(
    status_filter: list[BookingStatus] | None = Query(default=None, alias="status"),
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: uuid.UUID | None = None,
    sort_by: Literal["scheduled_start", "created_at", "status"] = "scheduled_start",
    sort_order: Literal["asc", "desc"] = "desc",
    page: PageParams = Depends(page_params),
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Page[BookingOut]:
    tz = ZoneInfo(settings.business_timezone)
    start, end = inclusive_range(date_from, date_to, tz)
    return service.list_my_bookings(
        db,
        customer,
        statuses=[item.value for item in status_filter] if status_filter else None,
        date_from=start,
        date_to=end,
        service_id=service_id,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
    )


@router.get(
    "/summary",
    response_model=BookingSummaryOut,
    summary="My booking counts and next three upcoming",
)
def my_summary(
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> BookingSummaryOut:
    return service.summary(db, customer, clock)


@router.get(
    "/{booking_id}",
    response_model=BookingDetailOut,
    summary="Booking details with status history",
    description="Returns 404 when the booking belongs to another customer. ETag is the version.",
)
def get_booking(
    booking_id: uuid.UUID,
    request: Request,
    response: Response,
    _customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
) -> BookingDetailOut | Response:
    detail = service.get_booking_detail(db, _customer, booking_id)
    etag = f'"{detail.version}"'
    if request.headers.get("If-None-Match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={"ETag": etag})
    response.headers["ETag"] = etag
    return detail


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingOut,
    summary="Cancel my booking",
    description=(
        "PENDING may be cancelled before the start. CONFIRMED requires at least "
        "CANCELLATION_WINDOW_HOURS remaining. Other statuses are not customer-cancellable."
    ),
)
def cancel_booking(
    booking_id: uuid.UUID,
    payload: CancelBookingRequest | None = None,
    customer: User = Depends(require_roles(UserRole.CUSTOMER)),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
    publisher: EventPublisher = Depends(get_publisher),
    cache: Cache = Depends(get_cache),
) -> BookingOut:
    mutation = service.cancel_booking(
        db,
        customer,
        booking_id,
        payload.reason if payload else None,
        clock=clock,
        settings=settings,
    )
    cache.invalidate()
    if mutation.events:
        service.publish_events(mutation.events, publisher)
    return booking_out(mutation.booking)
