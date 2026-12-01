"""Role matrix: anonymous, customer and admin across every route family."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from tests.support import DEFAULT_START, booking_payload


def test_anonymous_is_rejected_everywhere(client: TestClient, service_factory: object) -> None:
    service = service_factory()  # type: ignore[operator]
    checks = [
        ("get", "/api/v1/services"),
        ("get", "/api/v1/services/categories"),
        ("get", f"/api/v1/services/{service.id}"),
        ("get", f"/api/v1/services/{service.id}/availability?date={DEFAULT_START[:10]}"),
        ("get", "/api/v1/bookings"),
        ("get", "/api/v1/bookings/summary"),
        ("get", "/api/v1/admin/bookings"),
        ("get", "/api/v1/admin/stats"),
        ("get", "/api/v1/users"),
        ("get", "/api/v1/notifications"),
        ("post", "/api/v1/bookings"),
        ("post", "/api/v1/services"),
    ]
    for method, url in checks:
        response = getattr(client, method)(url)
        assert response.status_code == 401, (method, url, response.text)
        assert response.json()["error"]["code"] in {"TOKEN_MISSING", "UNAUTHORIZED"}


def test_customer_cannot_use_admin_routes(
    client: TestClient,
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking_id = uuid.uuid4()
    checks = [
        client.get("/api/v1/users", headers=customer_headers),
        client.get("/api/v1/admin/bookings", headers=customer_headers),
        client.get("/api/v1/admin/stats", headers=customer_headers),
        client.post("/api/v1/services", headers=customer_headers, json={}),
        client.patch(f"/api/v1/services/{service.id}", headers=customer_headers, json={}),
        client.delete(f"/api/v1/services/{service.id}", headers=customer_headers),
        client.patch(
            f"/api/v1/admin/bookings/{booking_id}/status",
            headers=customer_headers,
            json={"status": "CONFIRMED"},
        ),
        client.post(
            f"/api/v1/admin/bookings/{booking_id}/reopen",
            headers=customer_headers,
            json={"reason": "A long enough reason"},
        ),
    ]
    for response in checks:
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "FORBIDDEN"


def test_admin_cannot_use_customer_routes(
    client: TestClient,
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    checks = [
        client.get("/api/v1/bookings", headers=admin_headers),
        client.get("/api/v1/bookings/summary", headers=admin_headers),
        client.post(
            "/api/v1/bookings",
            headers=admin_headers,
            json=booking_payload(service.id),
        ),
        client.post(f"/api/v1/bookings/{uuid.uuid4()}/cancel", headers=admin_headers),
    ]
    for response in checks:
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "FORBIDDEN"


def test_admin_can_browse_and_list(
    client: TestClient, admin_headers: dict[str, str], service_factory: object
) -> None:
    service_factory()  # type: ignore[operator]
    for url in ("/api/v1/services", "/api/v1/services/categories", "/api/v1/users"):
        response = client.get(url, headers=admin_headers)
        assert response.status_code == 200, (url, response.text)
    for url in ("/api/v1/admin/bookings", "/api/v1/admin/stats"):
        response = client.get(url, headers=admin_headers)
        assert response.status_code == 200, (url, response.text)


def test_customer_can_browse_services_and_notifications(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    for url in (
        "/api/v1/services",
        "/api/v1/services/categories",
        f"/api/v1/services/{service.id}",
        f"/api/v1/services/{service.id}/availability?date={DEFAULT_START[:10]}",
        "/api/v1/bookings",
        "/api/v1/bookings/summary",
        "/api/v1/notifications",
        "/api/v1/notifications/unread-count",
    ):
        response = client.get(url, headers=customer_headers)
        assert response.status_code == 200, (url, response.text)


def test_unknown_route_is_404_with_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_method_not_allowed_uses_envelope(
    client: TestClient, customer_headers: dict[str, str]
) -> None:
    response = client.put("/api/v1/bookings", headers=customer_headers)
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
