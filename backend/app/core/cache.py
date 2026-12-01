"""Cache-aside Redis cache with version-token invalidation.

Shape of a key: ``svc:v{version}:{scope}:{route}:{sha1(params)}``.
Writes bump ``svc:version`` after commit, so old entries become unreachable and
expire naturally. There is no KEYS/SCAN anywhere.

Every Redis interaction is best-effort: on any error the request proceeds
without the cache and the response is marked ``X-Cache: BYPASS``.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

from redis import Redis
from redis.exceptions import RedisError

from app.core.logging import get_logger

logger = get_logger(__name__)

CacheStatus = Literal["HIT", "MISS", "BYPASS"]
VERSION_KEY = "svc:version"


def _normalise(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple, set, frozenset)):
        return ",".join(sorted(_normalise(item) for item in value))
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)


def build_cache_key(version: int, scope: str, route: str, params: Mapping[str, object]) -> str:
    pairs = [
        f"{key}={_normalise(value)}"
        for key, value in sorted(params.items())
        if value is not None and value != "" and value != []
    ]
    digest = hashlib.sha1("&".join(pairs).encode("utf-8"), usedforsecurity=False).hexdigest()
    return f"svc:v{version}:{scope}:{route}:{digest}"


@dataclass(frozen=True)
class CacheLookup:
    status: CacheStatus
    value: Any | None


class Cache:
    def __init__(self, redis_url: str | None, client: Redis | None = None) -> None:
        self._client: Redis | None = client
        if self._client is None and redis_url:
            self._client = Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def version(self) -> int | None:
        if self._client is None:
            return None
        try:
            raw = cast(str | None, self._client.get(VERSION_KEY))
            if raw is None:
                self._client.set(VERSION_KEY, 1, nx=True)
                return 1
            return int(raw)
        except (RedisError, OSError, ValueError):
            return None

    def get(self, key: str) -> CacheLookup:
        if self._client is None:
            return CacheLookup("BYPASS", None)
        try:
            raw = cast(str | None, self._client.get(key))
        except (RedisError, OSError):
            return CacheLookup("BYPASS", None)
        if raw is None:
            return CacheLookup("MISS", None)
        try:
            return CacheLookup("HIT", json.loads(raw))
        except json.JSONDecodeError:
            return CacheLookup("MISS", None)

    def set(self, key: str, value: Any, ttl_seconds: int) -> bool:
        if self._client is None:
            return False
        try:
            self._client.set(key, json.dumps(value, default=str), ex=ttl_seconds)
            return True
        except (RedisError, OSError, TypeError):
            return False

    def load(
        self,
        *,
        scope: str,
        route: str,
        params: Mapping[str, object],
        ttl_seconds: int,
        loader: Any,
    ) -> CacheLookup:
        """Cache-aside read with a short NX lock to damp a stampede."""
        if self._client is None:
            return CacheLookup("BYPASS", loader())

        version = self.version()
        if version is None:
            return CacheLookup("BYPASS", loader())

        key = build_cache_key(version, scope, route, params)
        first = self.get(key)
        if first.status == "HIT":
            return first
        if first.status == "BYPASS":
            return CacheLookup("BYPASS", loader())

        lock_key = f"{key}:lock"
        token = uuid.uuid4().hex
        acquired = self._acquire_lock(lock_key, token)
        if not acquired:
            for _ in range(5):
                time.sleep(0.02)
                retry = self.get(key)
                if retry.status == "HIT":
                    return retry
        value = loader()
        if acquired:
            self.set(key, value, ttl_seconds)
            self._release_lock(lock_key, token)
            return CacheLookup("MISS", value)
        return CacheLookup("MISS", value)

    def invalidate(self) -> None:
        if self._client is None:
            return
        try:
            self._client.incr(VERSION_KEY)
        except (RedisError, OSError):
            logger.warning("cache_invalidation_failed", exc_info=False)

    def _acquire_lock(self, key: str, token: str) -> bool:
        if self._client is None:
            return False
        try:
            return bool(self._client.set(key, token, nx=True, ex=5))
        except (RedisError, OSError):
            return False

    def _release_lock(self, key: str, token: str) -> None:
        if self._client is None:
            return
        try:
            if cast(str | None, self._client.get(key)) == token:
                self._client.delete(key)
        except (RedisError, OSError):
            return
