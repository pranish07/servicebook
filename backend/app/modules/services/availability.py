"""Availability rules and slot generation.

Pure functions only. "Today", "weekday" and "hours" are evaluated in the
business timezone (Asia/Kathmandu by default), never in UTC and never with a
fixed offset. ``zoneinfo`` handles any configured zone, including DST zones.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from app.modules.bookings.capacity import Interval, remaining_capacity
from app.modules.services.models import Service


class InvalidStartReason(StrEnum):
    NAIVE_DATETIME = "NAIVE_DATETIME"
    CLOSED_DAY = "CLOSED_DAY"
    OUTSIDE_HOURS = "OUTSIDE_HOURS"
    NOT_ON_GRID = "NOT_ON_GRID"
    TOO_SOON = "TOO_SOON"
    TOO_FAR = "TOO_FAR"


class SlotReason(StrEnum):
    PAST = "PAST"
    LEAD_TIME = "LEAD_TIME"
    FULL = "FULL"
    CLOSED_DAY = "CLOSED_DAY"


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    remaining: int
    available: bool
    reason: SlotReason | None


def _minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def _localise(day: date, value: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, value, tzinfo=tz)


def local_day_bounds(day: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=tz)
    return start, start + timedelta(days=1)


def generate_slot_starts(service: Service, day: date, tz: ZoneInfo) -> list[datetime]:
    """Start times on the service grid that finish by closing time."""
    duration = timedelta(minutes=service.duration_minutes)
    interval = timedelta(minutes=service.slot_interval_minutes)
    cursor = _localise(day, service.opening_time, tz)
    closing = _localise(day, service.closing_time, tz)
    starts: list[datetime] = []
    while cursor + duration <= closing:
        starts.append(cursor)
        cursor += interval
    return starts


def validate_start(
    start: datetime,
    service: Service,
    now: datetime,
    tz: ZoneInfo,
    *,
    lead_time_minutes: int,
    max_advance_days: int,
) -> InvalidStartReason | None:
    if start.tzinfo is None or start.utcoffset() is None:
        return InvalidStartReason.NAIVE_DATETIME

    local = start.astimezone(tz)
    if local.isoweekday() not in service.available_weekdays:
        return InvalidStartReason.CLOSED_DAY

    if local.second != 0 or local.microsecond != 0:
        return InvalidStartReason.NOT_ON_GRID

    start_minutes = _minutes(local.time())
    opening_minutes = _minutes(service.opening_time)
    closing_minutes = _minutes(service.closing_time)
    end_minutes = start_minutes + service.duration_minutes
    if start_minutes < opening_minutes or end_minutes > closing_minutes:
        return InvalidStartReason.OUTSIDE_HOURS

    if (start_minutes - opening_minutes) % service.slot_interval_minutes != 0:
        return InvalidStartReason.NOT_ON_GRID

    if start < now + timedelta(minutes=lead_time_minutes):
        return InvalidStartReason.TOO_SOON
    if start > now + timedelta(days=max_advance_days):
        return InvalidStartReason.TOO_FAR
    return None


def slot_state(
    start: datetime,
    service: Service,
    existing: list[Interval],
    now: datetime,
    tz: ZoneInfo,
    *,
    lead_time_minutes: int,
) -> Slot:
    end = start + timedelta(minutes=service.duration_minutes)
    local = start.astimezone(tz)
    if local.isoweekday() not in service.available_weekdays:
        return Slot(start, end, 0, False, SlotReason.CLOSED_DAY)
    remaining = remaining_capacity(existing, (start, end), service.capacity)
    if start < now:
        reason: SlotReason | None = SlotReason.PAST
        available = False
    elif start < now + timedelta(minutes=lead_time_minutes):
        reason = SlotReason.LEAD_TIME
        available = False
    elif remaining <= 0:
        reason = SlotReason.FULL
        available = False
    else:
        reason = None
        available = True
    return Slot(start, end, remaining, available, reason)


def build_slots(
    service: Service,
    day: date,
    existing: list[Interval],
    now: datetime,
    tz: ZoneInfo,
    *,
    lead_time_minutes: int,
) -> list[Slot]:
    return [
        slot_state(start, service, existing, now, tz, lead_time_minutes=lead_time_minutes)
        for start in generate_slot_starts(service, day, tz)
    ]
