"""SQL for bookings and status history. No commits in this module."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.modules.bookings.capacity import Interval
from app.modules.bookings.models import Booking, BookingStatusHistory

ACTIVE = ("PENDING", "CONFIRMED", "IN_PROGRESS")


def active_intervals_for_service(
    db: Session,
    service_id: uuid.UUID,
    window_start: datetime,
    window_end: datetime,
) -> list[Interval]:
    rows = db.execute(
        select(Booking.scheduled_start, Booking.scheduled_end).where(
            Booking.service_id == service_id,
            Booking.status.in_(ACTIVE),
            Booking.scheduled_start < window_end,
            Booking.scheduled_end > window_start,
        )
    )
    return [(row[0], row[1]) for row in rows]


def get_by_id(db: Session, booking_id: uuid.UUID) -> Booking | None:
    return db.get(Booking, booking_id)


def get_detail(
    db: Session, booking_id: uuid.UUID, *, customer_id: uuid.UUID | None
) -> Booking | None:
    statement = (
        select(Booking)
        .where(Booking.id == booking_id)
        .options(
            joinedload(Booking.service),
            joinedload(Booking.customer),
            selectinload(Booking.history),
        )
    )
    if customer_id is not None:
        statement = statement.where(Booking.customer_id == customer_id)
    return db.scalar(statement)


def get_for_update(db: Session, booking_id: uuid.UUID) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.id == booking_id).with_for_update())


def get_by_idempotency(db: Session, customer_id: uuid.UUID, key: str) -> Booking | None:
    return db.scalar(
        select(Booking).where(Booking.customer_id == customer_id, Booking.idempotency_key == key)
    )


def find_duplicate(
    db: Session,
    customer_id: uuid.UUID,
    service_id: uuid.UUID,
    scheduled_start: datetime,
) -> Booking | None:
    return db.scalar(
        select(Booking).where(
            Booking.customer_id == customer_id,
            Booking.service_id == service_id,
            Booking.scheduled_start == scheduled_start,
            Booking.status.in_(ACTIVE),
        )
    )


def add(db: Session, booking: Booking) -> Booking:
    db.add(booking)
    db.flush()
    return booking


def add_history(db: Session, history: BookingStatusHistory) -> None:
    db.add(history)
    db.flush()


def reference_exists(db: Session, reference: str) -> bool:
    return db.scalar(select(Booking.id).where(Booking.reference == reference)) is not None


def list_for_customer(
    db: Session,
    customer_id: uuid.UUID,
    *,
    statuses: list[str] | None,
    date_from: datetime | None,
    date_to: datetime | None,
    service_id: uuid.UUID | None,
    sort_by: str,
    sort_order: str,
    offset: int,
    limit: int,
) -> tuple[list[Booking], int]:
    statement: Select[tuple[Booking]] = (
        select(Booking)
        .where(Booking.customer_id == customer_id)
        .options(joinedload(Booking.service))
    )
    count_statement = (
        select(func.count()).select_from(Booking).where(Booking.customer_id == customer_id)
    )
    if statuses:
        statement = statement.where(Booking.status.in_(statuses))
        count_statement = count_statement.where(Booking.status.in_(statuses))
    if date_from is not None:
        statement = statement.where(Booking.scheduled_start >= date_from)
        count_statement = count_statement.where(Booking.scheduled_start >= date_from)
    if date_to is not None:
        statement = statement.where(Booking.scheduled_start < date_to)
        count_statement = count_statement.where(Booking.scheduled_start < date_to)
    if service_id is not None:
        statement = statement.where(Booking.service_id == service_id)
        count_statement = count_statement.where(Booking.service_id == service_id)
    column = {
        "scheduled_start": Booking.scheduled_start,
        "created_at": Booking.created_at,
        "status": Booking.status,
    }[sort_by]
    ordering = column.desc() if sort_order == "desc" else column.asc()
    statement = statement.order_by(ordering, Booking.id).offset(offset).limit(limit)
    total = db.scalar(count_statement) or 0
    return list(db.scalars(statement)), total


def summary_counts(db: Session, customer_id: uuid.UUID) -> list[tuple[str, int]]:
    rows = db.execute(
        select(Booking.status, func.count())
        .where(Booking.customer_id == customer_id)
        .group_by(Booking.status)
    )
    return [(row[0], row[1]) for row in rows]


def upcoming(db: Session, customer_id: uuid.UUID, now: datetime, limit: int = 3) -> list[Booking]:
    return list(
        db.scalars(
            select(Booking)
            .where(
                Booking.customer_id == customer_id,
                Booking.scheduled_start >= now,
                Booking.status.in_(ACTIVE),
            )
            .options(joinedload(Booking.service))
            .order_by(Booking.scheduled_start.asc())
            .limit(limit)
        )
    )


def admin_list(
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
    offset: int,
    limit: int,
) -> tuple[list[Booking], int]:
    from app.modules.users.models import User

    statement: Select[tuple[Booking]] = select(Booking).options(
        joinedload(Booking.customer), joinedload(Booking.service)
    )
    count_statement = select(func.count()).select_from(Booking)
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        statement = statement.join(User, User.id == Booking.customer_id)
        count_statement = count_statement.join(User, User.id == Booking.customer_id)
        condition = or_(
            Booking.reference.ilike(pattern, escape="\\"),
            User.full_name.ilike(pattern, escape="\\"),
            User.email.ilike(pattern, escape="\\"),
        )
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)
    if statuses:
        statement = statement.where(Booking.status.in_(statuses))
        count_statement = count_statement.where(Booking.status.in_(statuses))
    if date_from is not None:
        statement = statement.where(Booking.scheduled_start >= date_from)
        count_statement = count_statement.where(Booking.scheduled_start >= date_from)
    if date_to is not None:
        statement = statement.where(Booking.scheduled_start < date_to)
        count_statement = count_statement.where(Booking.scheduled_start < date_to)
    if service_id is not None:
        statement = statement.where(Booking.service_id == service_id)
        count_statement = count_statement.where(Booking.service_id == service_id)
    if customer_id is not None:
        statement = statement.where(Booking.customer_id == customer_id)
        count_statement = count_statement.where(Booking.customer_id == customer_id)
    column = {
        "scheduled_start": Booking.scheduled_start,
        "created_at": Booking.created_at,
        "status": Booking.status,
    }[sort_by]
    ordering = column.desc() if sort_order == "desc" else column.asc()
    statement = statement.order_by(ordering, Booking.id).offset(offset).limit(limit)
    total = db.scalar(count_statement) or 0
    return list(db.scalars(statement)), total


def stats_counts(db: Session) -> dict[str, int]:
    rows = db.execute(select(Booking.status, func.count()).group_by(Booking.status))
    return {row[0]: row[1] for row in rows}


def bookings_between(db: Session, start: datetime, end: datetime) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Booking)
            .where(Booking.scheduled_start >= start, Booking.scheduled_start < end)
        )
        or 0
    )


def completed_revenue(db: Session, start: datetime, end: datetime) -> Any:
    return db.scalar(
        select(func.coalesce(func.sum(Booking.price_snapshot), 0)).where(
            Booking.status == "COMPLETED",
            Booking.scheduled_start >= start,
            Booking.scheduled_start < end,
        )
    )


def per_day(
    db: Session, start: datetime, end: datetime, timezone_name: str
) -> list[tuple[date, int]]:
    local_day = func.date(func.timezone(timezone_name, Booking.scheduled_start))
    rows = db.execute(
        select(local_day, func.count())
        .where(Booking.scheduled_start >= start, Booking.scheduled_start < end)
        .group_by(local_day)
        .order_by(local_day)
    )
    return [(row[0], row[1]) for row in rows]


def top_services(
    db: Session, start: datetime, end: datetime, limit: int = 5
) -> list[tuple[Any, str, int]]:
    from app.modules.services.models import Service

    rows = db.execute(
        select(Service.id, Service.name, func.count(Booking.id))
        .join(Booking, Booking.service_id == Service.id)
        .where(Booking.created_at >= start, Booking.created_at < end)
        .group_by(Service.id, Service.name)
        .order_by(func.count(Booking.id).desc(), Service.name.asc())
        .limit(limit)
    )
    return [(row[0], row[1], row[2]) for row in rows]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
