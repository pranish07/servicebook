"""The only place that decides whether a status transition is legal.

Pure module: no database, no FastAPI, no I/O. The matrix is data, not a chain of
if-statements, so it can be exhaustively tested and reviewed line by line.
"""

from __future__ import annotations

from enum import StrEnum

from app.core.errors import ConflictError


class BookingStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


ACTIVE_STATUSES: frozenset[BookingStatus] = frozenset(
    {BookingStatus.PENDING, BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS}
)

TERMINAL_STATUSES: frozenset[BookingStatus] = frozenset({BookingStatus.COMPLETED})


class HistoryAction(StrEnum):
    CREATED = "CREATED"
    TRANSITION = "TRANSITION"
    CANCELLED_BY_CUSTOMER = "CANCELLED_BY_CUSTOMER"
    REOPENED = "REOPENED"


class ActorRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"


# (from, to) -> roles that may perform the transition through the generic
# admin endpoint or the customer cancel endpoint. Conditions (reason, window)
# are enforced by the booking service because they need data and time.
TRANSITIONS: dict[tuple[BookingStatus, BookingStatus], frozenset[ActorRole]] = {
    (BookingStatus.PENDING, BookingStatus.CONFIRMED): frozenset({ActorRole.ADMIN}),
    (BookingStatus.PENDING, BookingStatus.CANCELLED): frozenset(
        {ActorRole.ADMIN, ActorRole.CUSTOMER}
    ),
    (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS): frozenset({ActorRole.ADMIN}),
    (BookingStatus.CONFIRMED, BookingStatus.CANCELLED): frozenset(
        {ActorRole.ADMIN, ActorRole.CUSTOMER}
    ),
    (BookingStatus.IN_PROGRESS, BookingStatus.COMPLETED): frozenset({ActorRole.ADMIN}),
}


def allowed_targets(current: BookingStatus | str, actor_role: ActorRole | str) -> list[str]:
    role = ActorRole(str(actor_role))
    try:
        status = BookingStatus(str(current))
    except ValueError:
        return []
    return sorted(
        target.value
        for (source, target), roles in TRANSITIONS.items()
        if source is status and role in roles
    )


def assert_transition(
    current: BookingStatus | str,
    target: BookingStatus | str,
    actor_role: ActorRole | str,
) -> None:
    """Raise 409 INVALID_STATUS_TRANSITION unless the pair is in the table.

    Same-status requests and every unlisted pair are invalid. Reopening is not a
    transition: it has its own endpoint with extra preconditions.
    """
    try:
        source = BookingStatus(str(current))
        destination = BookingStatus(str(target))
    except ValueError as exc:
        raise ConflictError(
            "INVALID_STATUS_TRANSITION",
            "The requested status transition is not allowed.",
            {
                "current": str(current),
                "requested": str(target),
                "allowed": allowed_targets(current, actor_role),
            },
        ) from exc

    try:
        role = ActorRole(str(actor_role))
    except ValueError as exc:
        raise ConflictError(
            "INVALID_STATUS_TRANSITION",
            "The requested status transition is not allowed.",
            {
                "current": source.value,
                "requested": destination.value,
                "allowed": [],
            },
        ) from exc

    roles = TRANSITIONS.get((source, destination))
    if not roles or role not in roles:
        raise ConflictError(
            "INVALID_STATUS_TRANSITION",
            f"Cannot move a booking from {source.value} to {destination.value}.",
            {
                "current": source.value,
                "requested": destination.value,
                "allowed": allowed_targets(source, role),
            },
        )
