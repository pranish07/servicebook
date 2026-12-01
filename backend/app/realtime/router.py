"""WebSocket endpoint with first-message auth."""

from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.modules.users.models import User
from app.realtime.hub import hub

logger = get_logger(__name__)
router = APIRouter(tags=["Realtime"])

AUTH_TIMEOUT_SECONDS = 5
MAX_MESSAGE_BYTES = 4096
MAX_SOCKETS_PER_USER = 5
PING_INTERVAL_SECONDS = 25
IDLE_TIMEOUT_SECONDS = 60


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    settings = get_settings()
    origin = websocket.headers.get("origin")
    if origin and origin.rstrip("/") not in settings.cors_origins:
        await websocket.accept()
        await websocket.close(code=4403, reason="Origin not allowed")
        return

    await websocket.accept()
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT_SECONDS)
    except (TimeoutError, WebSocketDisconnect):
        await _safe_close(websocket, 4401, "Authentication timeout")
        return

    if len(raw.encode("utf-8")) > MAX_MESSAGE_BYTES:
        await _safe_close(websocket, 4409, "Message too large")
        return
    try:
        message = json.loads(raw)
        if message.get("type") != "auth" or not isinstance(message.get("token"), str):
            raise ValueError("auth required")
        claims = decode_access_token(message["token"], settings)
    except Exception:
        await _safe_close(websocket, 4401, "Invalid token")
        return

    with SessionLocal() as db:
        user = db.get(User, claims.subject)
        if user is None or not user.is_active:
            await _safe_close(websocket, 4401, "Invalid token")
            return
        user_id = str(user.id)
        role = user.role

    count = hub.register(websocket, user_id, role)
    if count > MAX_SOCKETS_PER_USER:
        hub.unregister(websocket, user_id)
        await _safe_close(websocket, 4429, "Too many connections")
        return

    await websocket.send_json({"type": "ready", "payload": {"user_id": user_id, "role": role}})
    expiry_task = asyncio.create_task(_close_at_expiry(websocket, claims.expires_at.timestamp()))
    last_seen = [time.monotonic()]
    heartbeat_task = asyncio.create_task(_heartbeat(websocket, last_seen))
    try:
        while True:
            text = await websocket.receive_text()
            last_seen[0] = time.monotonic()
            if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
                await _safe_close(websocket, 4409, "Message too large")
                break
    except WebSocketDisconnect:
        pass
    finally:
        expiry_task.cancel()
        heartbeat_task.cancel()
        hub.unregister(websocket, user_id)


async def _heartbeat(websocket: WebSocket, last_seen: list[float]) -> None:
    while True:
        await asyncio.sleep(PING_INTERVAL_SECONDS)
        if websocket.client_state is not WebSocketState.CONNECTED:
            return
        if time.monotonic() - last_seen[0] > IDLE_TIMEOUT_SECONDS:
            await _safe_close(websocket, 4408, "Idle timeout")
            return
        await websocket.send_json({"type": "ping"})


async def _close_at_expiry(websocket: WebSocket, expires_at: float) -> None:
    delay = max(0.0, expires_at - time.time())
    await asyncio.sleep(delay)
    await _safe_close(websocket, 4401, "Token expired")


async def _safe_close(websocket: WebSocket, code: int, reason: str) -> None:
    try:
        if websocket.client_state is WebSocketState.CONNECTED:
            await websocket.close(code=code, reason=reason)
    except Exception:
        return
