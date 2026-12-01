"""Injectable time source.

Every business rule that depends on "now" takes a ``Clock``. Tests freeze it;
production uses UTC. This keeps boundary tests deterministic.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class FrozenClock:
    """Test helper that can be moved forward without sleeping."""

    def __init__(self, moment: datetime) -> None:
        if moment.tzinfo is None:
            raise ValueError("FrozenClock requires an aware datetime")
        self._moment = moment.astimezone(UTC)

    def now(self) -> datetime:
        return self._moment

    def advance(self, **kwargs: float) -> None:
        from datetime import timedelta

        self._moment += timedelta(**kwargs)


_system_clock = SystemClock()


def get_clock() -> Clock:
    return _system_clock
