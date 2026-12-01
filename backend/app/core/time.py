"""Business-timezone date helpers shared by list endpoints."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.errors import UnprocessableError


def day_start(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def day_end_exclusive(day: date, tz: ZoneInfo) -> datetime:
    return day_start(day, tz) + timedelta(days=1)


def inclusive_range(
    date_from: date | None, date_to: date | None, tz: ZoneInfo
) -> tuple[datetime | None, datetime | None]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise UnprocessableError(
            "VALIDATION_ERROR",
            "date_from must be on or before date_to.",
            [{"field": "date_from", "message": "must be on or before date_to"}],
        )
    start = day_start(date_from, tz) if date_from else None
    end = day_end_exclusive(date_to, tz) if date_to else None
    return start, end
