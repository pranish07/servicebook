"""SQL for the service catalogue."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.modules.services.models import Service

SORT_COLUMNS = {
    "name": Service.name,
    "price": Service.price,
    "duration_minutes": Service.duration_minutes,
    "created_at": Service.created_at,
}


def list_services(
    db: Session,
    *,
    q: str | None,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
    offset: int,
    limit: int,
) -> tuple[list[Service], int]:
    statement: Select[tuple[Service]] = select(Service)
    count_statement = select(func.count()).select_from(Service)
    conditions = _conditions(q, category, min_price, max_price, is_active)
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    column = SORT_COLUMNS[sort_by]
    ordering = column.desc() if sort_order == "desc" else column.asc()
    statement = statement.order_by(ordering, Service.id).offset(offset).limit(limit)
    total = db.scalar(count_statement) or 0
    return list(db.scalars(statement)), total


def _conditions(
    q: str | None,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    is_active: bool | None,
) -> list[Any]:
    conditions: list[Any] = []
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        conditions.append(
            Service.name.ilike(pattern, escape="\\")
            | Service.description.ilike(pattern, escape="\\")
        )
    if category:
        conditions.append(Service.category == category)
    if min_price is not None:
        conditions.append(Service.price >= min_price)
    if max_price is not None:
        conditions.append(Service.price <= max_price)
    if is_active is not None:
        conditions.append(Service.is_active == is_active)
    return conditions


def categories(db: Session, *, active_only: bool) -> list[str]:
    statement = select(Service.category).distinct().order_by(Service.category)
    if active_only:
        statement = statement.where(Service.is_active.is_(True))
    return list(db.scalars(statement))


def get_by_id(db: Session, service_id: uuid.UUID) -> Service | None:
    return db.get(Service, service_id)


def get_by_id_for_update(db: Session, service_id: uuid.UUID) -> Service | None:
    return db.scalar(select(Service).where(Service.id == service_id).with_for_update())


def get_by_name(db: Session, name: str) -> Service | None:
    return db.scalar(select(Service).where(func.lower(Service.name) == name.lower()))


def add(db: Session, service: Service) -> Service:
    db.add(service)
    db.flush()
    return service


def count_active_bookings(db: Session, service_id: uuid.UUID) -> int:
    from app.modules.bookings.models import Booking

    return (
        db.scalar(select(func.count()).select_from(Booking).where(Booking.service_id == service_id))
        or 0
    )


def count_bookings(db: Session, service_id: uuid.UUID) -> int:
    from app.modules.bookings.models import Booking

    return (
        db.scalar(select(func.count()).select_from(Booking).where(Booking.service_id == service_id))
        or 0
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
