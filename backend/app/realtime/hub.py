"""In-process WebSocket registry with an optional Redis pub/sub bridge.

Publishing is best-effort and happens after the database commit. A failure to
notify a socket never fails the HTTP request.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from fastapi import WebSocket
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.logging import get_logger
from app.realtime.events import EventPublisher

logger = get_logger(__name__)
CHANNEL = "servicebook:events"


class RealtimeHub(EventPublisher):
    def __init__(self, redis_url: str | None) -> None:
        self.instance_id = uuid.uuid4().hex
        self._connections: dict[str, set[WebSocket]] = {}
        self._roles: dict[WebSocket, str] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._redis: Redis | None = None
        if redis_url:
            self._redis = Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def connection_count(self) -> int:
        return sum(len(sockets) for sockets in self._connections.values())

    def register(self, websocket: WebSocket, user_id: str, role: str) -> int:
        sockets = self._connections.setdefault(user_id, set())
        sockets.add(websocket)
        self._roles[websocket] = role
        return len(sockets)

    def unregister(self, websocket: WebSocket, user_id: str) -> None:
        sockets = self._connections.get(user_id)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(user_id, None)
        self._roles.pop(websocket, None)

    def publish(self, event: dict[str, Any]) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._spawn_local, event)
        if self._redis is not None:
            try:
                envelope = {**event, "origin": self.instance_id}
                self._redis.publish(CHANNEL, json.dumps(envelope, default=str))
            except (RedisError, OSError):
                logger.warning("realtime_redis_publish_failed")

    def _spawn_local(self, event: dict[str, Any]) -> None:
        task = asyncio.create_task(self.broadcast_local(event))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def broadcast_local(self, event: dict[str, Any]) -> None:
        if event.get("origin") == self.instance_id:
            return
        target_users = {str(item) for item in event.get("user_ids", [])}
        target_roles = {str(item) for item in event.get("roles", [])}
        payload = {"type": event.get("type"), "payload": event.get("payload")}
        targets = [
            websocket
            for user_id, sockets in self._connections.items()
            for websocket in sockets
            if user_id in target_users or self._roles.get(websocket) in target_roles
        ]
        for websocket in targets:
            try:
                await websocket.send_json(payload)
            except Exception:
                logger.info("realtime_send_failed")

    async def close_all(self) -> None:
        for sockets in list(self._connections.values()):
            for websocket in list(sockets):
                try:
                    await websocket.close(code=1001)
                except Exception:
                    logger.debug("realtime_close_failed")
        self._connections.clear()
        self._roles.clear()


hub = RealtimeHub(redis_url=get_settings().redis_url)


def get_publisher() -> EventPublisher:
    return hub
