"""Cancellation window arithmetic, kept pure for exhaustive boundary tests."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum


class CancellationDenial(StrEnum):
    ALREADY_STARTED = "ALREADY_STARTED"
    WINDOW_CLOSED = "WINDOW_CLOSED"
    NOT_CANCELLABLE = "NOT_CANCELLABLE"


def customer_cancellation_denial(
    status: str,
    scheduled_start: datetime,
    now: datetime,
    window_hours: int,
) -> CancellationDenial | None:
    """Return why a customer may not cancel, or None when cancellation is allowed.

    PENDING can be cancelled any time before the start. CONFIRMED can be
    cancelled while at least ``window_hours`` remain; exactly at the boundary is
    allowed. Other statuses use the admin lifecycle.
    """
    if status == "PENDING":
        return None if scheduled_start > now else CancellationDenial.ALREADY_STARTED
    if status == "CONFIRMED":
        if scheduled_start <= now:
            return CancellationDenial.ALREADY_STARTED
        if scheduled_start - now < timedelta(hours=window_hours):
            return CancellationDenial.WINDOW_CLOSED
        return None
    return CancellationDenial.NOT_CANCELLABLE
