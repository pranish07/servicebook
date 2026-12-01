"""SQL for users and refresh tokens. No commits here."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import ColumnElement, Select, delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.modules.users.models import RefreshToken, User


def get_by_email(db: Session, email: str, *, for_update: bool = False) -> User | None:
    statement = select(User).where(func.lower(User.email) == email.lower())
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def add_user(db: Session, user: User) -> User:
    db.add(user)
    db.flush()
    return user


def list_users(
    db: Session,
    *,
    q: str | None,
    role: str | None,
    is_active: bool | None,
    sort_column: InstrumentedAttribute[Any],
    descending: bool,
    offset: int,
    limit: int,
) -> tuple[list[User], int]:
    statement: Select[tuple[User]] = select(User)
    count_statement = select(func.count()).select_from(User)
    conditions: list[ColumnElement[bool]] = []
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        conditions.append(
            User.email.ilike(pattern, escape="\\") | User.full_name.ilike(pattern, escape="\\")
        )
    if role is not None:
        conditions.append(User.role == role)
    if is_active is not None:
        conditions.append(User.is_active == is_active)
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    ordering = sort_column.desc() if descending else sort_column.asc()
    # "Never logged in" should sort last in both directions, not first on DESC.
    statement = statement.order_by(ordering.nulls_last()).offset(offset).limit(limit)
    total = db.scalar(count_statement) or 0
    return list(db.scalars(statement)), total


def list_active_admins(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.role == "ADMIN", User.is_active.is_(True))))


def add_refresh_token(db: Session, token: RefreshToken) -> RefreshToken:
    db.add(token)
    db.flush()
    return token


def get_refresh_token(db: Session, token_hash: str) -> RefreshToken | None:
    return db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))


def get_refresh_token_for_update(db: Session, token_hash: str) -> RefreshToken | None:
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )


def revoke_family(db: Session, family_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def delete_expired_refresh_tokens(db: Session, before: datetime) -> int:
    result = cast(
        CursorResult[Any],
        db.execute(
            delete(RefreshToken).where(
                (RefreshToken.expires_at < before)
                | ((RefreshToken.revoked_at.is_not(None)) & (RefreshToken.revoked_at < before))
            )
        ),
    )
    return int(result.rowcount or 0)


def cleanup_cutoff(now: datetime) -> datetime:
    return now - timedelta(days=7)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
