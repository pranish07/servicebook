"""Peak-concurrency sweep line and half-open interval semantics."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from app.modules.bookings.capacity import overlaps, peak_concurrency, remaining_capacity

BASE = datetime(2026, 12, 1, 9, 0)


def at(hours: float) -> datetime:
    return BASE + timedelta(hours=hours)


def test_empty_and_single() -> None:
    assert peak_concurrency([]) == 0
    assert peak_concurrency([(at(0), at(2))]) == 1


def test_adjacent_intervals_do_not_overlap() -> None:
    intervals = [(at(0), at(1)), (at(1), at(2)), (at(2), at(3))]
    assert peak_concurrency(intervals) == 1


def test_overlapping_intervals_peak_is_true_maximum() -> None:
    intervals = [(at(0), at(3)), (at(1), at(2)), (at(1.5), at(4)), (at(5), at(6))]
    assert peak_concurrency(intervals) == 3


def test_unsorted_input_is_sorted() -> None:
    intervals = [(at(4), at(6)), (at(0), at(5)), (at(2), at(3))]
    assert peak_concurrency(intervals) == 2


def test_nested_intervals() -> None:
    assert peak_concurrency([(at(0), at(10)), (at(2), at(3)), (at(4), at(5))]) == 2


def test_invalid_interval_raises() -> None:
    with pytest.raises(ValueError, match="end must be after start"):
        peak_concurrency([(at(1), at(1))])
    with pytest.raises(ValueError, match="end must be after start"):
        peak_concurrency([(at(2), at(1))])


def test_overlaps_is_half_open() -> None:
    assert overlaps(at(0), at(2), at(1), at(3))
    assert not overlaps(at(0), at(1), at(1), at(2))
    assert not overlaps(at(1), at(2), at(0), at(1))
    assert overlaps(at(0), at(3), at(1), at(2))


def test_remaining_capacity_never_negative() -> None:
    existing = [(at(0), at(2)), (at(1), at(3))]
    assert remaining_capacity(existing, (at(1.5), at(2.5)), 2) == 0
    assert remaining_capacity(existing, (at(1.5), at(2.5)), 5) == 2
    assert remaining_capacity(existing, (at(10), at(11)), 5) == 3
