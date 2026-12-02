"""WebSocket authentication, targeting and end-to-end live events."""

from __future__ import annotations

from typing import Any

import pytest
from app.modules.users.models import User
from app.realtime.hub import RealtimeHub
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from tests.support import (
    ADMIN_PASSWORD,
    CUSTOMER_PASSWORD,
    auth,
    booking_payload,
    login,
)


def connect_admin(client: TestClient, token: str) -> Any:
    websocket = client.websocket_connect("/api/v1/ws")
    socket = websocket.__enter__()
    socket.send_json({"type": "auth", "token": token})
    ready = socket.receive_json()
    assert ready["type"] == "ready"
    return websocket, socket, ready


def test_websocket_requires_first_message_auth(realtime_client: TestClient, admin: User) -> None:
    token = login(realtime_client, admin.email, ADMIN_PASSWORD)
    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({"type": "hello", "token": token})
        with pytest.raises(WebSocketDisconnect) as caught:
            websocket.receive_json()
        assert caught.value.code == 4401


def test_websocket_rejects_invalid_token(realtime_client: TestClient) -> None:
    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({"type": "auth", "token": "not-a-token"})
        with pytest.raises(WebSocketDisconnect) as caught:
            websocket.receive_json()
        assert caught.value.code == 4401


def test_websocket_rejects_oversized_first_message(realtime_client: TestClient) -> None:
    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_text("x" * 5000)
        with pytest.raises(WebSocketDisconnect) as caught:
            websocket.receive_json()
        assert caught.value.code == 4409


def test_websocket_rejects_foreign_origin(realtime_client: TestClient) -> None:
    with realtime_client.websocket_connect(
        "/api/v1/ws", headers={"Origin": "https://evil.example"}
    ) as websocket:
        with pytest.raises(WebSocketDisconnect) as caught:
            websocket.receive_json()
        assert caught.value.code == 4403


def test_websocket_ready_payload(realtime_client: TestClient, admin: User) -> None:
    token = login(realtime_client, admin.email, ADMIN_PASSWORD)
    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({"type": "auth", "token": token})
        ready = websocket.receive_json()
        assert ready == {
            "type": "ready",
            "payload": {"user_id": str(admin.id), "role": "ADMIN"},
        }


def test_http_booking_creation_pushes_to_admin_socket(
    realtime_client: TestClient,
    customer_headers: dict[str, str],
    admin: User,
    service_factory: object,
) -> None:
    admin_token = login(realtime_client, admin.email, ADMIN_PASSWORD)
    service = service_factory()  # type: ignore[operator]
    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({"type": "auth", "token": admin_token})
        assert websocket.receive_json()["type"] == "ready"

        response = realtime_client.post(
            "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
        )
        assert response.status_code == 201, response.text
        booking = response.json()

        event = websocket.receive_json()
        assert event["type"] == "booking.created"
        assert event["payload"]["id"] == booking["id"]
        assert event["payload"]["reference"] == booking["reference"]
        assert event["payload"]["status"] == "PENDING"

        notification = websocket.receive_json()
        assert notification["type"] == "notification.created"
        assert notification["payload"]["type"] == "BOOKING_CREATED"


def test_customer_receives_its_own_status_update(
    realtime_client: TestClient,
    customer: User,
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    customer_token = login(realtime_client, customer.email, CUSTOMER_PASSWORD)
    service = service_factory()  # type: ignore[operator]
    booking = realtime_client.post(
        "/api/v1/bookings",
        headers=auth(customer_token),
        json=booking_payload(service.id),
    ).json()

    with realtime_client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({"type": "auth", "token": customer_token})
        assert websocket.receive_json()["type"] == "ready"

        updated = realtime_client.patch(
            f"/api/v1/admin/bookings/{booking['id']}/status",
            headers=admin_headers,
            json={"status": "CONFIRMED"},
        )
        assert updated.status_code == 200

        event = websocket.receive_json()
        assert event["type"] == "booking.updated"
        assert event["payload"]["status"] == "CONFIRMED"
        notification = websocket.receive_json()
        assert notification["type"] == "notification.created"
        assert notification["payload"]["booking_id"] == booking["id"]


class FakeSocket:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    async def send_json(self, payload: dict[str, Any]) -> None:
        self.messages.append(payload)


def test_hub_registers_and_unregisters_connections() -> None:
    local = RealtimeHub(redis_url=None)
    first = FakeSocket()
    second = FakeSocket()
    assert local.register(first, "user-1", "CUSTOMER") == 1  # type: ignore[arg-type]
    assert local.register(second, "user-1", "CUSTOMER") == 2  # type: ignore[arg-type]
    assert local.connection_count == 2
    local.unregister(first, "user-1")  # type: ignore[arg-type]
    assert local.connection_count == 1
    local.unregister(second, "user-1")  # type: ignore[arg-type]
    assert local.connection_count == 0


@pytest.mark.asyncio
async def test_hub_broadcast_targets_users_and_roles() -> None:
    local = RealtimeHub(redis_url=None)
    admin_socket = FakeSocket()
    customer_socket = FakeSocket()
    other_socket = FakeSocket()
    local.register(admin_socket, "admin-1", "ADMIN")  # type: ignore[arg-type]
    local.register(customer_socket, "customer-1", "CUSTOMER")  # type: ignore[arg-type]
    local.register(other_socket, "other-1", "CUSTOMER")  # type: ignore[arg-type]

    await local.broadcast_local(
        {
            "type": "booking.updated",
            "roles": ["ADMIN"],
            "user_ids": ["customer-1"],
            "payload": {"id": "b1"},
        }
    )
    assert admin_socket.messages == [{"type": "booking.updated", "payload": {"id": "b1"}}]
    assert customer_socket.messages == [{"type": "booking.updated", "payload": {"id": "b1"}}]
    assert other_socket.messages == []


@pytest.mark.asyncio
async def test_hub_ignores_events_from_its_own_origin() -> None:
    local = RealtimeHub(redis_url=None)
    socket = FakeSocket()
    local.register(socket, "admin-1", "ADMIN")  # type: ignore[arg-type]
    await local.broadcast_local(
        {
            "type": "x",
            "roles": ["ADMIN"],
            "user_ids": [],
            "payload": {},
            "origin": local.instance_id,
        }
    )
    assert socket.messages == []


@pytest.mark.asyncio
async def test_hub_send_failures_do_not_escape() -> None:
    local = RealtimeHub(redis_url=None)

    class Broken:
        async def send_json(self, payload: dict[str, Any]) -> None:
            raise RuntimeError("socket closed")

    local.register(Broken(), "admin-1", "ADMIN")  # type: ignore[arg-type]
    await local.broadcast_local({"type": "x", "roles": ["ADMIN"], "user_ids": [], "payload": {}})
