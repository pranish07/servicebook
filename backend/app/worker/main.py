"""Worker loop. Runs as its own container, or inside the API on free hosting."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal
from app.worker.notifications import (
    build_email_backend,
    cleanup_refresh_tokens,
    process_due_notifications,
)

logger = get_logger(__name__)
NOTIFICATION_INTERVAL_SECONDS = 5
CLEANUP_INTERVAL_SECONDS = 3600


def run_once(*, cleanup: bool) -> int:
    settings = get_settings()
    backend = build_email_backend(settings)
    with SessionLocal() as db:
        delivered = process_due_notifications(db, backend, settings)
        if cleanup:
            deleted = cleanup_refresh_tokens(db, datetime.now(UTC) - timedelta(days=7))
            logger.info("worker_token_cleanup", extra={"deleted": deleted})
        return delivered


async def run_worker_loop(stop: asyncio.Event | None = None) -> None:
    last_cleanup = float("-inf")
    while stop is None or not stop.is_set():
        cleanup = asyncio.get_running_loop().time() - last_cleanup >= CLEANUP_INTERVAL_SECONDS
        try:
            delivered = await asyncio.to_thread(run_once, cleanup=cleanup)
            if delivered or cleanup:
                logger.info("worker_cycle", extra={"delivered": delivered})
            if cleanup:
                last_cleanup = asyncio.get_running_loop().time()
        except Exception:
            logger.exception("worker_cycle_failed")
        await asyncio.sleep(NOTIFICATION_INTERVAL_SECONDS)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("worker_started", extra={"environment": settings.environment})
    stop = asyncio.Event()
    with contextlib.suppress(asyncio.CancelledError):
        await run_worker_loop(stop)


if __name__ == "__main__":
    asyncio.run(main())
