"""Notification inbox endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.pagination import Page, PageParams, page_params
from app.core.schemas import ERROR_RESPONSES
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.notifications import service
from app.modules.notifications.schemas import (
    MarkAllReadOut,
    NotificationOut,
    UnreadCountOut,
)
from app.modules.users.models import User

router = APIRouter(prefix="/notifications", tags=["Notifications"], responses=ERROR_RESPONSES)


@router.get("", response_model=Page[NotificationOut], summary="List my notifications")
def list_notifications(
    unread_only: bool = False,
    page: PageParams = Depends(page_params),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[NotificationOut]:
    return service.list_notifications(db, user, unread_only=unread_only, page=page)


@router.get(
    "/unread-count",
    response_model=UnreadCountOut,
    summary="Unread notification count",
)
def unread_count(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> UnreadCountOut:
    return UnreadCountOut(count=service.unread_count(db, user))


@router.post(
    "/{notification_id}/read",
    response_model=NotificationOut,
    summary="Mark one notification as read",
)
def mark_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> NotificationOut:
    return service.mark_read(db, user, notification_id, clock.now())


@router.post(
    "/read-all",
    response_model=MarkAllReadOut,
    summary="Mark all my notifications as read",
)
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> MarkAllReadOut:
    return MarkAllReadOut(updated=service.mark_all_read(db, user, clock.now()))
