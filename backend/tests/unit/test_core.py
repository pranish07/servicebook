"""Pagination envelope, business-day ranges and rate limiting."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from app.core.errors import TooManyRequestsError, UnprocessableError
from app.core.pagination import PageParams, build_page
from app.core.rate_limit import RateLimiter
from app.core.time import day_end_exclusive, day_start, inclusive_range

KATHMANDU = ZoneInfo("Asia/Kathmandu")


def test_build_page_counts_pages() -> None:
    page = build_page(["a", "b"], total=5, params=PageParams(page=1, page_size=2))
    assert page.items == ["a", "b"]
    assert page.pages == 3
    assert page.total == 5
    assert page.page == 1
    assert page.page_size == 2


def test_empty_page_has_zero_pages() -> None:
    page = build_page([], total=0, params=PageParams())
    assert page.pages == 0


def test_page_offset() -> None:
    assert PageParams(page=1, page_size=20).offset == 0
    assert PageParams(page=3, page_size=20).offset == 40


def test_day_bounds_are_business_timezone_local() -> None:
    assert day_start(date(2026, 12, 1), KATHMANDU) == datetime(2026, 12, 1, tzinfo=KATHMANDU)
    assert day_end_exclusive(date(2026, 12, 1), KATHMANDU) == datetime(
        2026, 12, 2, tzinfo=KATHMANDU
    )


def test_inclusive_range_spans_whole_days() -> None:
    start, end = inclusive_range(date(2026, 12, 1), date(2026, 12, 3), KATHMANDU)
    assert start == datetime(2026, 12, 1, tzinfo=KATHMANDU)
    assert end == datetime(2026, 12, 4, tzinfo=KATHMANDU)


def test_inclusive_range_allows_open_ends() -> None:
    assert inclusive_range(None, None, KATHMANDU) == (None, None)
    assert inclusive_range(date(2026, 12, 1), None, KATHMANDU)[1] is None
    assert inclusive_range(None, date(2026, 12, 1), KATHMANDU)[0] is None


def test_reversed_range_is_unprocessable() -> None:
    with pytest.raises(UnprocessableError) as caught:
        inclusive_range(date(2026, 12, 3), date(2026, 12, 1), KATHMANDU)
    assert caught.value.code == "VALIDATION_ERROR"


def test_equal_range_is_allowed() -> None:
    start, end = inclusive_range(date(2026, 12, 1), date(2026, 12, 1), KATHMANDU)
    assert start < end


def test_local_rate_limiter_counts_and_resets() -> None:
    limiter = RateLimiter(None, enabled=True)
    limiter.check("key", limit=2, window_seconds=60)
    limiter.check("key", limit=2, window_seconds=60)
    with pytest.raises(TooManyRequestsError) as caught:
        limiter.check("key", limit=2, window_seconds=60)
    assert caught.value.status_code == 429
    assert caught.value.headers["Retry-After"] == "60"
    limiter.reset()
    limiter.check("key", limit=2, window_seconds=60)


def test_disabled_limiter_never_raises() -> None:
    limiter = RateLimiter(None, enabled=False)
    for _ in range(100):
        limiter.check("key", limit=1, window_seconds=60)
