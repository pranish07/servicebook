"""Exhaustive 5x5 state-machine matrix."""

from __future__ import annotations

import itertools

import pytest
from app.core.errors import ConflictError
from app.modules.bookings.state_machine import (
    ActorRole,
    BookingStatus,
    allowed_targets,
    assert_transition,
)

STATUSES = list(BookingStatus)

ADMIN_ALLOWED = {
    (BookingStatus.PENDING, BookingStatus.CONFIRMED),
    (BookingStatus.PENDING, BookingStatus.CANCELLED),
    (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS),
    (BookingStatus.CONFIRMED, BookingStatus.CANCELLED),
    (BookingStatus.IN_PROGRESS, BookingStatus.COMPLETED),
}

CUSTOMER_ALLOWED = {
    (BookingStatus.PENDING, BookingStatus.CANCELLED),
    (BookingStatus.CONFIRMED, BookingStatus.CANCELLED),
}


@pytest.mark.parametrize(("source", "target"), list(itertools.product(STATUSES, STATUSES)))
def test_admin_matrix(source: BookingStatus, target: BookingStatus) -> None:
    if (source, target) in ADMIN_ALLOWED:
        assert_transition(source, target, ActorRole.ADMIN)
    else:
        with pytest.raises(ConflictError) as caught:
            assert_transition(source, target, ActorRole.ADMIN)
        assert caught.value.code == "INVALID_STATUS_TRANSITION"
        assert caught.value.status_code == 409


@pytest.mark.parametrize(("source", "target"), list(itertools.product(STATUSES, STATUSES)))
def test_customer_matrix(source: BookingStatus, target: BookingStatus) -> None:
    if (source, target) in CUSTOMER_ALLOWED:
        assert_transition(source, target, ActorRole.CUSTOMER)
    else:
        with pytest.raises(ConflictError) as caught:
            assert_transition(source, target, ActorRole.CUSTOMER)
        assert caught.value.code == "INVALID_STATUS_TRANSITION"


def test_string_values_are_accepted() -> None:
    assert_transition("PENDING", "CONFIRMED", "ADMIN")
    with pytest.raises(ConflictError):
        assert_transition("PENDING", "COMPLETED", "ADMIN")


def test_unknown_values_are_conflicts_not_crashes() -> None:
    with pytest.raises(ConflictError):
        assert_transition("WHATEVER", "CONFIRMED", "ADMIN")
    with pytest.raises(ConflictError):
        assert_transition("PENDING", "CONFIRMED", "SUPERUSER")


def test_allowed_targets_depend_on_role() -> None:
    assert allowed_targets("PENDING", "ADMIN") == ["CANCELLED", "CONFIRMED"]
    assert allowed_targets("PENDING", "CUSTOMER") == ["CANCELLED"]
    assert allowed_targets("COMPLETED", "ADMIN") == []
    assert allowed_targets("NOPE", "ADMIN") == []


def test_conflict_payload_lists_current_requested_and_allowed() -> None:
    with pytest.raises(ConflictError) as caught:
        assert_transition("COMPLETED", "CANCELLED", "ADMIN")
    assert caught.value.details == {
        "current": "COMPLETED",
        "requested": "CANCELLED",
        "allowed": [],
    }
