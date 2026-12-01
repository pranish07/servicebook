"""Process-wide singletons exposed as FastAPI dependencies."""

from __future__ import annotations

from functools import lru_cache

from fastapi import Request

from app.core.cache import Cache
from app.core.config import Settings, get_settings
from app.core.rate_limit import RateLimiter


@lru_cache
def _cache_singleton() -> Cache:
    return Cache(get_settings().redis_url)


@lru_cache
def _limiter_singleton() -> RateLimiter:
    settings = get_settings()
    return RateLimiter(settings.redis_url, enabled=settings.rate_limit_enabled)


def get_cache() -> Cache:
    return _cache_singleton()


def get_rate_limiter() -> RateLimiter:
    return _limiter_singleton()


def get_app_settings() -> Settings:
    return get_settings()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
