"""Redis-backed fixed-window rate limiting with an in-process fallback.

The fallback is intentionally per-process; it is a safety net, not a global
guarantee. Redis errors never take the API down (fail-open to local counters).
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from redis import Redis
from redis.exceptions import RedisError

from app.core.errors import TooManyRequestsError


class RateLimiter:
    def __init__(self, redis_url: str | None, enabled: bool = True) -> None:
        self._enabled = enabled
        self._redis: Redis | None = None
        if redis_url:
            self._redis = Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )
        self._local: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        if not self._enabled:
            return
        count = self._increment_redis(key, window_seconds)
        if count is None:
            count = self._increment_local(key, window_seconds)
        if count > limit:
            raise TooManyRequestsError(retry_after=window_seconds)

    def reset(self) -> None:
        with self._lock:
            self._local.clear()

    def _increment_redis(self, key: str, window_seconds: int) -> int | None:
        if self._redis is None:
            return None
        redis_key = f"rl:{key}"
        try:
            pipeline = self._redis.pipeline()
            pipeline.incr(redis_key)
            pipeline.expire(redis_key, window_seconds, nx=True)
            results = pipeline.execute()
            return int(results[0])
        except (RedisError, OSError, ValueError):
            return None

    def _increment_local(self, key: str, window_seconds: int) -> int:
        cutoff = time.monotonic() - window_seconds
        with self._lock:
            hits = [stamp for stamp in self._local[key] if stamp >= cutoff]
            hits.append(time.monotonic())
            self._local[key] = hits
            return len(hits)
