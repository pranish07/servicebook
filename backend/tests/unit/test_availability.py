"""Availability grid, timezone and business-rule boundaries."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from app.modules.services.availability import (
    InvalidStartReason,
    SlotReason,
    build_slots,
    generate_slot_starts,
    local_day_bounds,
    slot_state,
    validate_start,
)
from app.modules.services.models import Service

KATHMANDU = ZoneInfo("Asia/Kathmandu")
NEW_YORK = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 1, 3, 15, tzinfo=UTC)  # 09:00 in Kathmandu, Tuesday


def make_service(**overrides: object) -> Service:
    values: dict[str, object] = {
        "name": "Test Service",
        "description": "A sufficiently long description.",
        "category": "Home Cleaning",
        "price": Decimal("2500.00"),
        "duration_minutes": 120,
        "slot_interval_minutes": 30,
        "capacity": 2,
        "opening_time": time(9, 0),
        "closing_time": time(18, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6, 7],
        "is_active": True,
    }
    values.update(overrides)
    return Service(**values)


def test_slot_grid_stops_when_service_would_overrun_closing() -> None:
    service = make_service(opening_time=time(9, 0), closing_time=time(12, 0), duration_minutes=120)
    starts = generate_slot_starts(service, date(2026, 12, 2), KATHMANDU)
    assert [value.strftime("%H:%M") for value in starts] == ["09:00", "09:30", "10:00"]
    assert all(value.tzinfo == KATHMANDU for value in starts)


def test_local_day_bounds_use_the_business_timezone() -> None:
    start, end = local_day_bounds(date(2026, 12, 2), KATHMANDU)
    assert start.isoformat() == "2026-12-02T00:00:00+05:45"
    assert end.isoformat() == "2026-12-03T00:00:00+05:45"


def test_dst_transition_day_is_not_a_fixed_offset() -> None:
    start, end = local_day_bounds(date(2026, 3, 8), NEW_YORK)
    assert start.utcoffset() == timedelta(hours=-5)
    assert end.utcoffset() == timedelta(hours=-4)
    assert end.timestamp() - start.timestamp() == 23 * 3600


def at_kathmandu(hour: int, minute: int = 0, day: int = 2) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=KATHMANDU)


def test_valid_start_returns_none() -> None:
    assert (
        validate_start(
            at_kathmandu(10),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is None
    )


def test_naive_datetime_is_rejected() -> None:
    assert (
        validate_start(
            datetime(2026, 12, 2, 10, 0),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.NAIVE_DATETIME
    )


def test_closed_weekday_is_rejected() -> None:
    service = make_service(available_weekdays=[1, 2, 3, 4, 5, 6])
    assert (
        validate_start(
            at_kathmandu(10, day=6),
            service,
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.CLOSED_DAY
    )


@pytest.mark.parametrize(
    ("hour", "minute"),
    [(8, 30), (16, 30), (17, 0)],
)
def test_outside_opening_hours_is_rejected(hour: int, minute: int) -> None:
    assert (
        validate_start(
            at_kathmandu(hour, minute),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.OUTSIDE_HOURS
    )


def test_seconds_are_not_on_the_grid() -> None:
    assert (
        validate_start(
            at_kathmandu(10).replace(second=30),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.NOT_ON_GRID
    )


def test_off_grid_minutes_are_rejected() -> None:
    assert (
        validate_start(
            at_kathmandu(10, 10),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.NOT_ON_GRID
    )


def test_lead_time_boundary_is_inclusive() -> None:
    service = make_service()
    assert (
        validate_start(
            at_kathmandu(10, day=1),
            service,
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is None
    )
    assert (
        validate_start(
            at_kathmandu(9, 30, day=1),
            service,
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.TOO_SOON
    )


def test_max_advance_boundary() -> None:
    service = make_service()
    horizon = NOW + timedelta(days=90)
    assert (
        validate_start(
            horizon,
            service,
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is None
    )
    assert (
        validate_start(
            NOW + timedelta(days=91),
            service,
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is InvalidStartReason.TOO_FAR
    )


def test_utc_equivalent_of_a_valid_local_time_is_accepted() -> None:
    local = at_kathmandu(10)
    assert (
        validate_start(
            local.astimezone(UTC),
            make_service(),
            NOW,
            KATHMANDU,
            lead_time_minutes=60,
            max_advance_days=90,
        )
        is None
    )


def test_slot_states() -> None:
    service = make_service()
    assert slot_state(at_kathmandu(10), service, [], NOW, KATHMANDU, lead_time_minutes=60).available
    past = slot_state(at_kathmandu(8, day=1), service, [], NOW, KATHMANDU, lead_time_minutes=60)
    assert past.reason is SlotReason.PAST
    assert not past.available
    lead = slot_state(at_kathmandu(9, 30, day=1), service, [], NOW, KATHMANDU, lead_time_minutes=60)
    assert lead.reason is SlotReason.LEAD_TIME
    assert not lead.available
    full = slot_state(
        at_kathmandu(10),
        make_service(capacity=1),
        [(at_kathmandu(10), at_kathmandu(12))],
        NOW,
        KATHMANDU,
        lead_time_minutes=60,
    )
    assert full.reason is SlotReason.FULL
    assert full.remaining == 0
    closed = slot_state(
        at_kathmandu(10, day=6),
        make_service(available_weekdays=[1, 2, 3, 4, 5]),
        [],
        NOW,
        KATHMANDU,
        lead_time_minutes=60,
    )
    assert closed.reason is SlotReason.CLOSED_DAY


def test_build_slots_marks_every_generated_slot() -> None:
    service = make_service(opening_time=time(9, 0), closing_time=time(12, 0), duration_minutes=60)
    slots = build_slots(service, date(2026, 12, 2), [], NOW, KATHMANDU, lead_time_minutes=60)
    assert len(slots) == 5
    assert all(slot.start.tzinfo == KATHMANDU for slot in slots)
    assert slots[0].available is True


def test_closed_day_still_generates_a_grid_with_closed_reason() -> None:
    service = make_service(
        opening_time=time(9, 0),
        closing_time=time(12, 0),
        duration_minutes=60,
        available_weekdays=[1, 2, 3, 4, 5],
    )
    slots = build_slots(service, date(2026, 12, 6), [], NOW, KATHMANDU, lead_time_minutes=60)
    assert slots
    assert {slot.reason for slot in slots} == {SlotReason.CLOSED_DAY}
    assert all(not slot.available for slot in slots)
