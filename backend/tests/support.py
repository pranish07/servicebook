"""Small helpers shared by integration tests."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

CUSTOMER_PASSWORD = "CustomerService"
ADMIN_PASSWORD = "adminService"

# The clock must sit slightly in the past so JWT "iat" is valid, while staying
# close to wall-clock time so signed tokens remain valid for the whole run.
FROZEN_NOW = datetime.now(UTC).replace(second=0, microsecond=0)
KATHMANDU = ZoneInfo("Asia/Kathmandu")
DEFAULT_START = (
    (FROZEN_NOW + timedelta(days=2))
    .astimezone(KATHMANDU)
    .replace(hour=10, minute=0, second=0, microsecond=0)
    .isoformat()
)
DEFAULT_DAY = DEFAULT_START[:10]


def login(client: TestClient, email: str, password: str = CUSTOMER_PASSWORD) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


def booking_payload(
    service_id: Any, *, start: str = DEFAULT_START, **overrides: Any
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "service_id": str(service_id),
        "scheduled_start": start,
        "contact_name": "Asha Sharma",
        "contact_phone": "+9779801234567",
        "service_address": "Lazimpat, Kathmandu",
        "notes": "Please call on arrival.",
    }
    payload.update(overrides)
    return payload


def error_code(response: Any) -> str:
    body = response.json()
    assert "error" in body, body
    return str(body["error"]["code"])
