"""Application factory: wiring, middleware, lifespan, ops endpoints."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import APIRouter, FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text

from app import __version__
from app.core.config import Settings, get_settings
from app.core.dependencies import _limiter_singleton
from app.core.errors import ForbiddenError
from app.core.handlers import error_body, register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    AccessLogMiddleware,
    BodySizeLimitMiddleware,
    GlobalRateLimitMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
)
from app.db.session import SessionLocal
from app.modules.auth.router import router as auth_router
from app.modules.bookings.admin_router import router as admin_bookings_router
from app.modules.bookings.router import router as bookings_router
from app.modules.notifications.router import router as notifications_router
from app.modules.services.router import router as services_router
from app.modules.users.router import router as users_router
from app.realtime.hub import CHANNEL, hub
from app.realtime.router import router as realtime_router
from app.worker.main import run_worker_loop

logger = get_logger(__name__)

TAGS_METADATA = [
    {"name": "Auth", "description": "Registration, login, rotating refresh tokens, profile."},
    {"name": "Users", "description": "Admin-only user directory."},
    {"name": "Services", "description": "Catalogue, availability and admin maintenance."},
    {"name": "Bookings", "description": "Customer booking lifecycle."},
    {"name": "Admin", "description": "Administrative booking oversight and statistics."},
    {"name": "Notifications", "description": "In-app inbox and email outbox state."},
    {"name": "Realtime", "description": "WebSocket events (token sent in first message)."},
    {"name": "Ops", "description": "Liveness, readiness and metrics."},
]

DESCRIPTION = """
ServiceBook is a service booking and order management API.

* JWT access tokens (15 minutes) plus opaque rotating refresh cookies.
* Strict layering: routers parse, services decide, repositories query.
* Capacity is enforced with a per-service row lock and a peak-concurrency sweep line.
* Every error uses `{"error": {code, message, details, request_id}}`.
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    hub.bind_loop(asyncio.get_running_loop())
    tasks: list[asyncio.Task[None]] = []
    if settings.redis_url:
        tasks.append(asyncio.create_task(_redis_subscriber(settings.redis_url)))
    if settings.run_worker_in_api:
        tasks.append(asyncio.create_task(run_worker_loop()))
    if settings.seed_on_start:
        from app.scripts.seed import seed

        await asyncio.to_thread(seed)
    logger.info(
        "api_started",
        extra={"environment": settings.environment, "version": __version__},
    )
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        await hub.close_all()


async def _redis_subscriber(redis_url: str) -> None:
    while True:
        client = aioredis.from_url(redis_url, decode_responses=True)  # type: ignore[no-untyped-call]
        try:
            pubsub = client.pubsub()
            await pubsub.subscribe(CHANNEL)
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                try:
                    event = json.loads(message["data"])
                except (TypeError, json.JSONDecodeError):
                    continue
                await hub.broadcast_local(event)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("realtime_redis_subscriber_reconnecting")
            await asyncio.sleep(5)
        finally:
            await client.aclose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="ServiceBook API",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        contact={"name": "ServiceBook", "email": "engineering@example.com"},
    )
    register_exception_handlers(app)

    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_body_bytes)
    app.add_middleware(GlobalRateLimitMiddleware, limiter=_limiter_singleton())
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "X-Request-ID",
            "X-Cache",
            "ETag",
            "Location",
            "Idempotent-Replay",
        ],
    )
    app.add_middleware(SecurityHeadersMiddleware, settings=settings)
    app.add_middleware(RequestIDMiddleware)

    api = APIRouter(prefix="/api/v1")
    api.include_router(auth_router)
    api.include_router(users_router)
    api.include_router(services_router)
    api.include_router(bookings_router)
    api.include_router(admin_bookings_router)
    api.include_router(notifications_router)
    api.include_router(realtime_router)
    app.include_router(api)

    @app.get("/health", tags=["Ops"], summary="Liveness probe", include_in_schema=True)
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/ready", tags=["Ops"], summary="Readiness probe: DB required, Redis optional")
    def ready() -> JSONResponse:
        database_ok = True
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            database_ok = False
        redis_state = "disabled"
        if settings.redis_url:
            redis_state = "degraded"
            try:
                from redis import Redis

                Redis.from_url(
                    settings.redis_url,
                    socket_connect_timeout=0.3,
                    socket_timeout=0.3,
                ).ping()
                redis_state = "ok"
            except Exception:
                redis_state = "degraded"
        if not database_ok:
            return JSONResponse(
                status_code=503,
                content=error_body("NOT_READY", "Database is unavailable.", {"redis": redis_state}),
            )
        return JSONResponse(content={"status": "ok", "database": "ok", "redis": redis_state})

    if settings.metrics_enabled:
        Instrumentator(excluded_handlers=["/metrics", "/health", "/ready"]).instrument(app)

        @app.get(
            "/metrics",
            tags=["Ops"],
            summary="Prometheus metrics (token protected)",
            include_in_schema=False,
        )
        def metrics(x_metrics_token: str | None = Header(default=None)) -> Response:
            if not settings.metrics_token or x_metrics_token != settings.metrics_token:
                raise ForbiddenError("FORBIDDEN", "A valid X-Metrics-Token is required.")
            return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
