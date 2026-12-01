"""Error envelope, request correlation, security headers and ops endpoints."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi import FastAPI
from fastapi.testclient import TestClient


def test_health_and_ready(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ok", "database": "ok", "redis": "disabled"}


def test_ready_reports_503_when_database_is_down(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.main as main_module

    def broken_session() -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr(main_module, "SessionLocal", broken_session)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "NOT_READY"
    assert response.json()["error"]["details"] == {"redis": "disabled"}


def test_metrics_are_disabled_by_default(client: TestClient) -> None:
    assert client.get("/metrics").status_code == 404


def test_metrics_require_a_token() -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        secret_key="metrics-test-secret-key-long-enough",
        metrics_enabled=True,
        metrics_token="metrics-secret",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        forbidden = client.get("/metrics")
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "FORBIDDEN"
        allowed = client.get("/metrics", headers={"X-Metrics-Token": "metrics-secret"})
        assert allowed.status_code == 200
        assert "servicebook" in allowed.text.lower() or "http" in allowed.text.lower()


def test_validation_errors_use_the_envelope(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"email": "not-an-email"})
    assert response.status_code == 422
    body = response.json()
    assert set(body["error"]) == {"code", "message", "details", "request_id"}
    assert body["error"]["code"] == "VALIDATION_ERROR"
    fields = {item["field"] for item in body["error"]["details"]}
    assert "email" in fields
    assert "password" in fields


def test_request_id_is_echoed_and_used_in_errors(client: TestClient) -> None:
    request_id = "test-request-id-123"
    response = client.get("/api/v1/nope", headers={"X-Request-ID": request_id})
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["request_id"] == request_id


def test_request_id_is_generated_when_absent(client: TestClient) -> None:
    response = client.get("/health")
    value = response.headers["X-Request-ID"]
    assert uuid.UUID(value)


def test_request_id_is_truncated(client: TestClient) -> None:
    long_id = "a" * 100
    response = client.get("/health", headers={"X-Request-ID": long_id})
    assert response.headers["X-Request-ID"] == "a" * 64


def test_security_headers_are_present_on_success_and_error(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/api/v1/nope")):
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "no-referrer"


def test_cors_allows_the_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/services",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"

    actual = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert actual.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    exposed = actual.headers["Access-Control-Expose-Headers"]
    for header in ("X-Cache", "X-Request-ID", "ETag", "Idempotent-Replay"):
        assert header in exposed


def test_cors_rejects_an_unknown_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/services",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "Access-Control-Allow-Origin" not in response.headers


def test_request_body_limit_returns_413(client: TestClient) -> None:
    body = b'{"x":"' + b"a" * (1024 * 1024) + b'"}'
    response = client.post(
        "/api/v1/auth/login", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"


def test_unhandled_exception_returns_generic_envelope(raw_client: TestClient) -> None:
    app: FastAPI = raw_client.app  # type: ignore[assignment]

    @app.get("/api/v1/_test_boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = raw_client.get("/api/v1/_test_boom")
    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert body["error"]["message"] == "An unexpected error occurred."
    assert "secret internal detail" not in response.text


def test_openapi_documents_all_route_families(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    for expected in (
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/services",
        "/api/v1/bookings",
        "/api/v1/admin/bookings",
        "/api/v1/notifications",
        "/health",
        "/ready",
    ):
        assert expected in paths, expected
