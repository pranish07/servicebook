"""Service catalogue use cases, availability, and cache orchestration."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import cast
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cache import Cache, CacheLookup
from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams, build_page
from app.modules.bookings.repository import active_intervals_for_service
from app.modules.services import repository
from app.modules.services.availability import (
    build_slots,
    local_day_bounds,
    validate_start,
)
from app.modules.services.models import Service
from app.modules.services.schemas import (
    AvailabilityOut,
    AvailabilitySlotOut,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)
from app.modules.users.models import User, UserRole

SERVICE_CACHE_TTL_SECONDS = 60
STATS_CACHE_TTL_SECONDS = 30


def list_services(
    db: Session,
    user: User,
    *,
    q: str | None,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
    page: PageParams,
    cache: Cache,
) -> tuple[Page[ServiceOut], str]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise UnprocessableError(
            "VALIDATION_ERROR",
            "min_price must be less than or equal to max_price.",
            [{"field": "min_price", "message": "must not exceed max_price"}],
        )
    is_admin = user.role == UserRole.ADMIN.value
    if not is_admin and is_active not in (None, True):
        raise ForbiddenError("FORBIDDEN", "Only admins may filter inactive services.")
    effective_active = is_active if is_admin else True
    scope = "admin" if is_admin else "customer"
    params = {
        "q": q,
        "category": category,
        "min_price": min_price,
        "max_price": max_price,
        "is_active": effective_active,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "page": page.page,
        "page_size": page.page_size,
    }

    def load() -> dict[str, object]:
        rows, total = repository.list_services(
            db,
            q=q,
            category=category,
            min_price=min_price,
            max_price=max_price,
            is_active=effective_active,
            sort_by=sort_by,
            sort_order=sort_order,
            offset=page.offset,
            limit=page.page_size,
        )
        result = build_page([ServiceOut.model_validate(row) for row in rows], total, page)
        return result.model_dump(mode="json")

    lookup: CacheLookup = cache.load(
        scope=scope,
        route="services.list",
        params=params,
        ttl_seconds=SERVICE_CACHE_TTL_SECONDS,
        loader=load,
    )
    return Page[ServiceOut].model_validate(lookup.value), lookup.status


def list_categories(db: Session, user: User, cache: Cache) -> tuple[list[str], str]:
    is_admin = user.role == UserRole.ADMIN.value
    scope = "admin" if is_admin else "customer"

    def load() -> list[str]:
        return repository.categories(db, active_only=not is_admin)

    lookup = cache.load(
        scope=scope,
        route="services.categories",
        params={},
        ttl_seconds=SERVICE_CACHE_TTL_SECONDS,
        loader=load,
    )
    return list(cast(list[str], lookup.value)), lookup.status


def get_service(
    db: Session, user: User, service_id: uuid.UUID, cache: Cache
) -> tuple[ServiceOut, str]:
    is_admin = user.role == UserRole.ADMIN.value
    scope = "admin" if is_admin else "customer"

    def load() -> dict[str, object]:
        service = repository.get_by_id(db, service_id)
        if service is None or (not is_admin and not service.is_active):
            raise NotFoundError("SERVICE_NOT_FOUND", "Service not found.")
        return ServiceOut.model_validate(service).model_dump(mode="json")

    lookup = cache.load(
        scope=scope,
        route="services.detail",
        params={"service_id": service_id},
        ttl_seconds=SERVICE_CACHE_TTL_SECONDS,
        loader=load,
    )
    return ServiceOut.model_validate(lookup.value), lookup.status


def create_service(db: Session, payload: ServiceCreate, cache: Cache) -> ServiceOut:
    if repository.get_by_name(db, payload.name) is not None:
        raise ConflictError("SERVICE_NAME_TAKEN", "A service with this name already exists.")
    service = Service(
        name=payload.name,
        description=payload.description,
        category=payload.category,
        price=payload.price,
        duration_minutes=payload.duration_minutes,
        slot_interval_minutes=payload.slot_interval_minutes,
        capacity=payload.capacity,
        opening_time=payload.opening_time,
        closing_time=payload.closing_time,
        available_weekdays=payload.available_weekdays,
        is_active=payload.is_active,
    )
    try:
        repository.add(db, service)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "SERVICE_NAME_TAKEN", "A service with this name already exists."
        ) from exc
    cache.invalidate()
    db.refresh(service)
    return ServiceOut.model_validate(service)


def update_service(
    db: Session, service_id: uuid.UUID, payload: ServiceUpdate, cache: Cache
) -> ServiceOut:
    service = repository.get_by_id(db, service_id)
    if service is None:
        raise NotFoundError("SERVICE_NOT_FOUND", "Service not found.")
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        existing = repository.get_by_name(db, str(changes["name"]))
        if existing is not None and existing.id != service.id:
            raise ConflictError("SERVICE_NAME_TAKEN", "A service with this name already exists.")
    opening = changes.get("opening_time", service.opening_time)
    closing = changes.get("closing_time", service.closing_time)
    duration = changes.get("duration_minutes", service.duration_minutes)
    _validate_hours(opening, closing, duration)
    for field, value in changes.items():
        setattr(service, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "SERVICE_NAME_TAKEN", "A service with this name already exists."
        ) from exc
    cache.invalidate()
    db.refresh(service)
    return ServiceOut.model_validate(service)


def delete_service(db: Session, service_id: uuid.UUID, cache: Cache) -> None:
    service = repository.get_by_id(db, service_id)
    if service is None:
        raise NotFoundError("SERVICE_NOT_FOUND", "Service not found.")
    if repository.count_bookings(db, service_id) > 0:
        raise ConflictError(
            "SERVICE_HAS_BOOKINGS",
            "This service has bookings and cannot be deleted. Deactivate it instead.",
        )
    try:
        db.delete(service)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "SERVICE_HAS_BOOKINGS",
            "This service has bookings and cannot be deleted. Deactivate it instead.",
        ) from exc
    cache.invalidate()


def availability(
    db: Session,
    service_id: uuid.UUID,
    day: date,
    clock: Clock,
    settings: Settings,
) -> AvailabilityOut:
    service = repository.get_by_id(db, service_id)
    if service is None or not service.is_active:
        raise NotFoundError("SERVICE_NOT_FOUND", "Service not found.")

    tz = ZoneInfo(settings.business_timezone)
    now = clock.now()
    today = now.astimezone(tz).date()
    horizon = today + timedelta(days=settings.booking_max_advance_days)
    if day > horizon:
        raise UnprocessableError(
            "VALIDATION_ERROR",
            f"Availability can only be requested up to {settings.booking_max_advance_days} days ahead.",
            [{"field": "date", "message": f"must be on or before {horizon.isoformat()}"}],
        )

    day_start, day_end = local_day_bounds(day, tz)
    existing = active_intervals_for_service(db, service_id, day_start, day_end)
    slots = build_slots(
        service,
        day,
        existing,
        now,
        tz,
        lead_time_minutes=settings.booking_lead_time_minutes,
    )
    return AvailabilityOut(
        date=day,
        timezone=settings.business_timezone,
        service_id=service.id,
        duration_minutes=service.duration_minutes,
        slots=[
            AvailabilitySlotOut(
                start=slot.start,
                end=slot.end,
                remaining=slot.remaining,
                available=slot.available,
                reason=slot.reason.value if slot.reason else None,
            )
            for slot in slots
        ],
    )


def validate_requested_start(
    service: Service,
    start: datetime,
    clock: Clock,
    settings: Settings,
) -> None:
    tz = ZoneInfo(settings.business_timezone)
    reason = validate_start(
        start,
        service,
        clock.now(),
        tz,
        lead_time_minutes=settings.booking_lead_time_minutes,
        max_advance_days=settings.booking_max_advance_days,
    )
    if reason is not None:
        raise UnprocessableError(
            "INVALID_BOOKING_TIME",
            "The requested booking time is not available.",
            {"reason": reason.value},
        )


def _validate_hours(opening: time, closing: time, duration_minutes: int) -> None:
    opening_minutes = opening.hour * 60 + opening.minute
    closing_minutes = closing.hour * 60 + closing.minute
    if closing_minutes <= opening_minutes or duration_minutes > closing_minutes - opening_minutes:
        raise UnprocessableError(
            "SERVICE_HOURS_INVALID",
            "The service duration must fit between opening and closing time.",
            {"opening_time": opening.isoformat(), "closing_time": closing.isoformat()},
        )
