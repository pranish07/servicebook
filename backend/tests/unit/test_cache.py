"""Cache key construction, hit/miss/bypass and version invalidation."""

from __future__ import annotations

from datetime import UTC, datetime

import fakeredis
import pytest
from app.core.cache import Cache, build_cache_key
from redis.exceptions import RedisError

PARAMS = {"page": 2, "q": "clean", "is_active": True, "ignored": None, "empty": ""}


def test_cache_key_is_stable_and_parameter_order_independent() -> None:
    first = build_cache_key(3, "customer", "services.list", PARAMS)
    second = build_cache_key(3, "customer", "services.list", dict(reversed(PARAMS.items())))
    assert first == second
    assert first.startswith("svc:v3:customer:services.list:")


def test_cache_key_changes_with_version_scope_route_and_params() -> None:
    base = build_cache_key(1, "customer", "services.list", {"page": 1})
    assert base != build_cache_key(2, "customer", "services.list", {"page": 1})
    assert base != build_cache_key(1, "admin", "services.list", {"page": 1})
    assert base != build_cache_key(1, "customer", "services.detail", {"page": 1})
    assert base != build_cache_key(1, "customer", "services.list", {"page": 2})


def test_cache_key_normalises_lists_bools_and_datetimes() -> None:
    key = build_cache_key(
        1,
        "customer",
        "x",
        {
            "status": ["PENDING", "CONFIRMED"],
            "flag": True,
            "when": datetime(2026, 12, 1, tzinfo=UTC),
            "none": None,
            "blank": "",
        },
    )
    other = build_cache_key(
        1,
        "customer",
        "x",
        {
            "status": frozenset({"CONFIRMED", "PENDING"}),
            "flag": "true",
            "when": datetime(2026, 12, 1, tzinfo=UTC),
        },
    )
    assert key == other
    assert "none=" not in key
    assert "blank=" not in key


def test_disabled_cache_always_bypasses() -> None:
    cache = Cache(None)
    assert cache.enabled is False
    assert cache.version() is None
    assert cache.get("anything").status == "BYPASS"
    assert cache.set("anything", {"a": 1}, 10) is False
    cache.invalidate()
    calls = []
    lookup = cache.load(
        scope="s", route="r", params={}, ttl_seconds=10, loader=lambda: calls.append(1) or [1]
    )
    assert lookup.status == "BYPASS"
    assert lookup.value == [1]
    assert calls == [1]


def test_miss_then_hit_then_invalidation() -> None:
    client = fakeredis.FakeRedis(decode_responses=True)
    cache = Cache(None, client=client)
    calls: list[str] = []

    def loader() -> dict[str, object]:
        calls.append("load")
        return {"value": 42}

    first = cache.load(scope="s", route="r", params={"a": 1}, ttl_seconds=60, loader=loader)
    second = cache.load(scope="s", route="r", params={"a": 1}, ttl_seconds=60, loader=loader)
    assert first.status == "MISS"
    assert second.status == "HIT"
    assert second.value == {"value": 42}
    assert calls == ["load"]

    cache.invalidate()
    assert cache.version() == 2
    third = cache.load(scope="s", route="r", params={"a": 1}, ttl_seconds=60, loader=loader)
    assert third.status == "MISS"
    assert calls == ["load", "load"]


def test_scope_is_part_of_the_key() -> None:
    cache = Cache(None, client=fakeredis.FakeRedis(decode_responses=True))
    values = {"admin": 1, "customer": 2}
    first = cache.load(
        scope="admin", route="r", params={}, ttl_seconds=60, loader=lambda: values["admin"]
    )
    second = cache.load(
        scope="customer", route="r", params={}, ttl_seconds=60, loader=lambda: values["customer"]
    )
    assert (first.status, first.value) == ("MISS", 1)
    assert (second.status, second.value) == ("MISS", 2)


def test_corrupt_json_is_a_miss() -> None:
    client = fakeredis.FakeRedis(decode_responses=True)
    cache = Cache(None, client=client)
    key = build_cache_key(cache.version() or 1, "s", "r", {"a": 1})
    client.set(key, "{not json")
    assert cache.get(key).status == "MISS"


def test_cache_set_serialises_non_json_types_with_default_str() -> None:
    client = fakeredis.FakeRedis(decode_responses=True)
    cache = Cache(None, client=client)
    assert cache.set("k", {"when": datetime(2026, 12, 1, tzinfo=UTC)}, 10) is True
    hit = cache.get("k")
    assert hit.status == "HIT"
    assert hit.value["when"].startswith("2026-12-01")


class BrokenRedis:
    def get(self, *_args: object, **_kwargs: object) -> object:
        raise RedisError("down")

    def set(self, *_args: object, **_kwargs: object) -> object:
        raise RedisError("down")

    def incr(self, *_args: object, **_kwargs: object) -> object:
        raise RedisError("down")


def test_redis_errors_fail_open() -> None:
    cache = Cache(None, client=BrokenRedis())  # type: ignore[arg-type]
    assert cache.version() is None
    assert cache.get("k").status == "BYPASS"
    assert cache.set("k", 1, 10) is False
    cache.invalidate()
    lookup = cache.load(scope="s", route="r", params={}, ttl_seconds=10, loader=lambda: 7)
    assert lookup.status == "BYPASS"
    assert lookup.value == 7


def test_version_initialises_to_one() -> None:
    client = fakeredis.FakeRedis(decode_responses=True)
    cache = Cache(None, client=client)
    assert cache.version() == 1
    assert client.get("svc:version") == "1"
    cache.invalidate()
    assert cache.version() == 2


@pytest.mark.parametrize("value", [{"page": 1}, {"page": "1"}])
def test_build_key_accepts_mapping_like_params(value: dict[str, object]) -> None:
    assert build_cache_key(1, "s", "r", value).startswith("svc:v1:s:r:")
