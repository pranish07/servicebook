"""Registration, login lockout, refresh rotation and session revocation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.security import create_access_token, hash_refresh_token
from app.db.session import SessionLocal
from app.modules.users.models import RefreshToken, User
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.support import ADMIN_PASSWORD, CUSTOMER_PASSWORD, auth, login

BROWSER = {"X-Requested-With": "XMLHttpRequest"}


def register_payload(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "email": "new.customer@example.com",
        "full_name": "New Customer",
        "phone": "+9779811111111",
        "password": "BrandNewPass123",
    }
    values.update(overrides)
    return values


def test_register_creates_customer_and_session(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json=register_payload())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().access_token_ttl_seconds
    assert body["user"]["role"] == "CUSTOMER"
    assert body["user"]["email"] == "new.customer@example.com"
    assert response.headers["Location"] == "/api/v1/auth/me"
    assert "sb_refresh" in response.cookies or "sb_refresh" in client.cookies

    me = client.get("/api/v1/auth/me", headers=auth(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "new.customer@example.com"


def test_register_rejects_duplicate_email_case_insensitively(client: TestClient) -> None:
    assert client.post("/api/v1/auth/register", json=register_payload()).status_code == 201
    response = client.post(
        "/api/v1/auth/register",
        json=register_payload(email="NEW.CUSTOMER@example.com"),
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_register_cannot_choose_a_role(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json=register_payload(role="ADMIN"))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_rejects_weak_password(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json=register_payload(password="short"))
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(item["field"] == "password" for item in details)


def test_refresh_cookie_is_http_only_and_scoped(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json=register_payload())
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "Path=/api/v1/auth" in cookie
    assert "SameSite=lax" in cookie


def test_login_success_and_failure(client: TestClient, customer: User) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": customer.email, "password": CUSTOMER_PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["user"]["id"] == str(customer.id)

    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": customer.email, "password": "WrongPassword123"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong.headers["WWW-Authenticate"] == "Bearer"


def test_unknown_email_and_wrong_password_look_identical(client: TestClient) -> None:
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword123"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert "nobody@example.com" not in unknown.text


def test_account_locks_after_five_failures(
    client: TestClient, customer: User, clock: object
) -> None:
    for attempt in range(4):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": customer.email, "password": "WrongPassword123"},
        )
        assert response.status_code == 401, attempt

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": customer.email, "password": "WrongPassword123"},
    )
    assert locked.status_code == 423
    assert locked.json()["error"]["code"] == "ACCOUNT_LOCKED"
    assert int(locked.headers["Retry-After"]) > 0

    # Still locked before the window elapses.
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": customer.email, "password": CUSTOMER_PASSWORD},
        ).status_code
        == 423
    )

    assert hasattr(clock, "advance")
    clock.advance(minutes=16)  # type: ignore[attr-defined]
    assert login(client, customer.email, CUSTOMER_PASSWORD)


def test_disabled_account_cannot_login_or_use_a_token(
    client: TestClient, user_factory: object
) -> None:
    user = user_factory(email="disabled@example.com", is_active=False)  # type: ignore[operator]
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": CUSTOMER_PASSWORD},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCOUNT_DISABLED"

    token = create_access_token(user.id, user.role, get_settings(), now=datetime.now(UTC))
    me = client.get("/api/v1/auth/me", headers=auth(token.token))
    assert me.status_code == 403
    assert me.json()["error"]["code"] == "ACCOUNT_DISABLED"


def test_me_requires_a_valid_access_token(client: TestClient) -> None:
    missing = client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "TOKEN_MISSING"

    invalid = client.get("/api/v1/auth/me", headers=auth("not-a-token"))
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "TOKEN_INVALID"


def test_expired_access_token_is_rejected(client: TestClient, customer: User) -> None:
    issued = datetime.now(UTC) - timedelta(days=2)
    token = create_access_token(customer.id, customer.role, get_settings(), now=issued)
    response = client.get("/api/v1/auth/me", headers=auth(token.token))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_refresh_rotates_and_invalidates_the_previous_token(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    old = client.cookies.get("sb_refresh")
    assert old

    rotated = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert rotated.status_code == 200, rotated.text
    new = client.cookies.get("sb_refresh")
    assert new
    assert new != old

    client.cookies.set("sb_refresh", old, path="/api/v1/auth")
    replay = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "TOKEN_INVALID"
    assert replay.json()["error"]["details"] == {"reason": "REUSE_DETECTED"}

    # Reuse revokes the entire family, including the newest token.
    client.cookies.set("sb_refresh", new, path="/api/v1/auth")
    family = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert family.status_code == 401


def test_refresh_requires_the_browser_header(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_refresh_rejects_foreign_origin(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    response = client.post(
        "/api/v1/auth/refresh",
        headers={**BROWSER, "Origin": "https://evil.example"},
    )
    assert response.status_code == 403


def test_refresh_accepts_configured_origin(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    response = client.post(
        "/api/v1/auth/refresh",
        headers={**BROWSER, "Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200


def test_refresh_without_cookie_is_rejected(client: TestClient) -> None:
    response = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_MISSING"


def test_expired_refresh_token_is_rejected(client: TestClient, clock: object) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    raw = client.cookies.get("sb_refresh")
    with SessionLocal() as db:
        stored = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
        )
        assert stored is not None
        stored.expires_at = clock.now() - timedelta(seconds=1)  # type: ignore[attr-defined]
        db.commit()
    response = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=register_payload())
    response = client.post("/api/v1/auth/logout", headers=BROWSER)
    assert response.status_code == 204
    assert "sb_refresh" not in client.cookies

    refreshed = client.post("/api/v1/auth/refresh", headers=BROWSER)
    assert refreshed.status_code == 401


def test_logout_without_cookie_is_idempotent(client: TestClient) -> None:
    response = client.post("/api/v1/auth/logout", headers=BROWSER)
    assert response.status_code == 204


def test_admin_login_and_profile(client: TestClient, admin: User) -> None:
    token = login(client, admin.email, ADMIN_PASSWORD)
    response = client.get("/api/v1/auth/me", headers=auth(token))
    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"
    assert response.json()["full_name"] == "Admin User"


def test_last_login_is_recorded(client: TestClient, customer: User, clock: object) -> None:
    login(client, customer.email)
    with SessionLocal() as db:
        refreshed = db.get(User, customer.id)
        assert refreshed is not None
        assert refreshed.last_login_at is not None
        assert refreshed.failed_login_attempts == 0
