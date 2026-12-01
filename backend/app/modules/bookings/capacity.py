"""Peak-concurrency sweep line.

Counting rows that overlap a new interval is wrong when the existing rows do not
overlap each other. This module computes the true maximum number of simultaneous
intervals, which is what capacity limits mean. Pure and heavily unit-tested.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

Interval = tuple[datetime, datetime]


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Half-open interval overlap: [start, end)."""
    return a_start < b_end and a_end > b_start


def peak_concurrency(intervals: Iterable[Interval]) -> int:
    """Maximum number of intervals active at the same instant.

    End events are processed before start events at the same timestamp so that
    adjacent bookings (one ends exactly when another starts) never count as
    concurrent.
    """
    events: list[tuple[datetime, int]] = []
    for start, end in intervals:
        if end <= start:
            raise ValueError("interval end must be after start")
        events.append((start, 1))
        events.append((end, -1))
    events.sort(key=lambda event: (event[0], event[1]))
    current = 0
    peak = 0
    for _, delta in events:
        current += delta
        peak = max(peak, current)
    return peak


def remaining_capacity(
    existing: Iterable[Interval],
    candidate: Interval,
    capacity: int,
) -> int:
    peak = peak_concurrency([*existing, candidate])
    return max(0, capacity - peak)
