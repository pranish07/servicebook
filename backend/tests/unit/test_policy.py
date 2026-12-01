"""Cancellation-window boundary arithmetic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.modules.bookings.policy import CancellationDenial, customer_cancellation_denial

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("hours_before", [1, 24, 48, 240])
def test_pending_can_cancel_before_start(hours_before: int) -> None:
    start = NOW + timedelta(hours=hours_before)
    assert customer_cancellation_denial("PENDING", start, NOW, 24) is None


def test_pending_cannot_cancel_at_or_after_start() -> None:
    assert (
        customer_cancellation_denial("PENDING", NOW, NOW, 24) is CancellationDenial.ALREADY_STARTED
    )
    assert (
        customer_cancellation_denial("PENDING", NOW - timedelta(seconds=1), NOW, 24)
        is CancellationDenial.ALREADY_STARTED
    )


def test_confirmed_exact_window_boundary_is_allowed() -> None:
    start = NOW + timedelta(hours=24)
    assert customer_cancellation_denial("CONFIRMED", start, NOW, 24) is None


def test_confirmed_inside_window_is_denied() -> None:
    start = NOW + timedelta(hours=24) - timedelta(seconds=1)
    assert (
        customer_cancellation_denial("CONFIRMED", start, NOW, 24)
        is CancellationDenial.WINDOW_CLOSED
    )


def test_confirmed_at_start_is_already_started() -> None:
    assert (
        customer_cancellation_denial("CONFIRMED", NOW, NOW, 24)
        is CancellationDenial.ALREADY_STARTED
    )


def test_zero_window_means_any_time_before_start() -> None:
    assert customer_cancellation_denial("CONFIRMED", NOW + timedelta(seconds=1), NOW, 0) is None


@pytest.mark.parametrize("status", ["IN_PROGRESS", "COMPLETED", "CANCELLED", "UNKNOWN"])
def test_other_statuses_are_not_customer_cancellable(status: str) -> None:
    assert (
        customer_cancellation_denial(status, NOW + timedelta(days=1), NOW, 24)
        is CancellationDenial.NOT_CANCELLABLE
    )
