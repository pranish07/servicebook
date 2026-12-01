"""SQL for notifications."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification


def add(db: Session, notification: Notification) -> Notification:
    db.add(notification)
    db.flush()
    return notification


def list_for_user(
    db: Session,
    user_id: uuid.UUID,
    *,
    unread_only: bool,
    offset: int,
    limit: int,
) -> tuple[list[Notification], int]:
    statement = select(Notification).where(Notification.user_id == user_id)
    count_statement = (
        select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
    )
    if unread_only:
        statement = statement.where(Notification.is_read.is_(False))
        count_statement = count_statement.where(Notification.is_read.is_(False))
    statement = (
        statement.order_by(Notification.created_at.desc(), Notification.id)
        .offset(offset)
        .limit(limit)
    )
    total = db.scalar(count_statement) or 0
    return list(db.scalars(statement)), total


def unread_count(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        )
        or 0
    )


def get_for_user(
    db: Session, notification_id: uuid.UUID, user_id: uuid.UUID
) -> Notification | None:
    return db.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
    )


def mark_all_read(db: Session, user_id: uuid.UUID, now: datetime) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=now)
    )
    return int(getattr(result, "rowcount", 0) or 0)
