"""In-app inbox and the email outbox worker."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.core.config import get_settings
from app.core.security import hash_refresh_token
from app.db.session import SessionLocal
from app.modules.notifications.models import EmailStatus, Notification
from app.modules.users.models import RefreshToken, User
from app.worker.notifications import (
    ConsoleEmailBackend,
    build_email_backend,
    cleanup_refresh_tokens,
    process_due_notifications,
)
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.support import auth, booking_payload, login, unique_email


class RecordingBackend:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        if self.fail:
            raise RuntimeError("SMTP is down")
        self.sent.append((to, subject, body))


def create_booking(
    client: TestClient, headers: dict[str, str], service_id: uuid.UUID, **overrides: object
) -> dict[str, object]:
    response = client.post(
        "/api/v1/bookings", headers=headers, json=booking_payload(service_id, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def transition(
    client: TestClient, headers: dict[str, str], booking_id: object, status: str, **payload: object
) -> dict[str, object]:
    response = client.patch(
        f"/api/v1/admin/bookings/{booking_id}/status",
        headers=headers,
        json={"status": status, **payload},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_booking_creation_notifies_admins_only(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    create_booking(client, customer_headers, service.id)

    admin_inbox = client.get("/api/v1/notifications", headers=admin_headers)
    assert admin_inbox.status_code == 200
    assert admin_inbox.json()["total"] == 1
    item = admin_inbox.json()["items"][0]
    assert item["type"] == "BOOKING_CREATED"
    assert item["title"] == "New booking request"
    assert item["is_read"] is False
    assert item["data"]["service_name"] == service.name
    assert "email_status" not in item

    customer_inbox = client.get("/api/v1/notifications", headers=customer_headers)
    assert customer_inbox.json()["total"] == 0


def test_status_change_notifies_customer_and_marks_unread(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    transition(client, admin_headers, booking["id"], "CONFIRMED")

    inbox = client.get("/api/v1/notifications", headers=customer_headers)
    assert inbox.json()["total"] == 1
    item = inbox.json()["items"][0]
    assert item["type"] == "BOOKING_STATUS_CHANGED"
    assert item["title"] == "Booking updated"
    assert "Confirmed" in item["body"]

    unread = client.get("/api/v1/notifications/unread-count", headers=customer_headers)
    assert unread.json() == {"count": 1}


def test_mark_single_and_all_notifications_read(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    transition(client, admin_headers, booking["id"], "CONFIRMED")
    first_id = client.get("/api/v1/notifications", headers=customer_headers).json()["items"][0][
        "id"
    ]

    read = client.post(f"/api/v1/notifications/{first_id}/read", headers=customer_headers)
    assert read.status_code == 200
    assert read.json()["is_read"] is True
    assert read.json()["read_at"] is not None
    assert (
        client.get("/api/v1/notifications/unread-count", headers=customer_headers).json()["count"]
        == 0
    )

    transition(client, admin_headers, booking["id"], "IN_PROGRESS")
    assert (
        client.get("/api/v1/notifications/unread-count", headers=customer_headers).json()["count"]
        == 1
    )
    marked = client.post("/api/v1/notifications/read-all", headers=customer_headers)
    assert marked.status_code == 200
    assert marked.json()["updated"] == 1
    assert (
        client.get("/api/v1/notifications/unread-count", headers=customer_headers).json()["count"]
        == 0
    )
    unread_only = client.get(
        "/api/v1/notifications", headers=customer_headers, params={"unread_only": True}
    )
    assert unread_only.json()["total"] == 0


def test_notification_ownership_and_404(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    transition(client, admin_headers, booking["id"], "CONFIRMED")
    notification_id = client.get("/api/v1/notifications", headers=customer_headers).json()["items"][
        0
    ]["id"]

    other = user_factory(email=unique_email("other"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    response = client.post(f"/api/v1/notifications/{notification_id}/read", headers=other_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOTIFICATION_NOT_FOUND"

    unknown = client.post(f"/api/v1/notifications/{uuid.uuid4()}/read", headers=customer_headers)
    assert unknown.status_code == 404


def test_notification_pagination(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    for status in ("CONFIRMED", "IN_PROGRESS", "COMPLETED"):
        transition(client, admin_headers, booking["id"], status)
    response = client.get(
        "/api/v1/notifications",
        headers=customer_headers,
        params={"page_size": 2, "page": 1},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert response.json()["pages"] == 2
    assert len(response.json()["items"]) == 2


def due_customer_notification(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> uuid.UUID:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    transition(client, admin_headers, booking["id"], "CONFIRMED")
    with SessionLocal() as db:
        row = db.scalar(
            select(Notification)
            .where(Notification.type == "BOOKING_STATUS_CHANGED")
            .order_by(Notification.created_at.desc())
        )
        assert row is not None
        return row.id


def test_worker_delivers_and_marks_sent(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    notification_id = due_customer_notification(
        client, customer_headers, admin_headers, service_factory
    )
    backend = RecordingBackend()
    with SessionLocal() as db:
        delivered = process_due_notifications(db, backend, get_settings())
    assert delivered == 1
    assert len(backend.sent) == 1
    assert backend.sent[0][0] == "customer@example.com"

    with SessionLocal() as db:
        row = db.get(Notification, notification_id)
        assert row is not None
        assert row.email_status == EmailStatus.SENT.value
        assert row.email_attempts == 1
        assert row.next_attempt_at is None


def test_worker_retries_with_backoff_then_fails(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    notification_id = due_customer_notification(
        client, customer_headers, admin_headers, service_factory
    )
    backend = RecordingBackend(fail=True)
    settings = get_settings()

    for attempt in range(settings.email_max_attempts):
        with SessionLocal() as db:
            row = db.get(Notification, notification_id)
            assert row is not None
            row.next_attempt_at = datetime.now(UTC) - timedelta(seconds=1)
            db.commit()
            process_due_notifications(db, backend, settings)

        with SessionLocal() as db:
            row = db.get(Notification, notification_id)
            assert row is not None
            assert row.email_attempts == attempt + 1
            if attempt + 1 < settings.email_max_attempts:
                assert row.email_status == EmailStatus.PENDING.value
                assert row.next_attempt_at is not None
                assert row.next_attempt_at > datetime.now(UTC)
            else:
                assert row.email_status == EmailStatus.FAILED.value
                assert row.next_attempt_at is None
            assert row.email_last_error == "SMTP is down"


def test_worker_skips_inactive_users(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    customer: User,
    service_factory: object,
) -> None:
    notification_id = due_customer_notification(
        client, customer_headers, admin_headers, service_factory
    )
    with SessionLocal() as db:
        user = db.get(User, customer.id)
        assert user is not None
        user.is_active = False
        db.commit()

    backend = RecordingBackend()
    with SessionLocal() as db:
        delivered = process_due_notifications(db, backend, get_settings())
    assert delivered == 0
    with SessionLocal() as db:
        row = db.get(Notification, notification_id)
        assert row is not None
        assert row.email_status == EmailStatus.SKIPPED.value
        assert row.next_attempt_at is None


def test_worker_cleans_old_refresh_tokens(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "cleanup@example.com",
            "full_name": "Cleanup User",
            "password": "CleanupPass123",
        },
    )
    raw = client.cookies.get("sb_refresh")
    with SessionLocal() as db:
        stored = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
        )
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(days=30)
        db.commit()
        deleted = cleanup_refresh_tokens(db, datetime.now(UTC) - timedelta(days=7))
    assert deleted == 1


def test_cleanup_requires_a_datetime() -> None:
    with SessionLocal() as db, pytest.raises(TypeError):
        cleanup_refresh_tokens(db, "yesterday")


def test_email_backend_selection_and_smtp_guard() -> None:
    settings = get_settings()
    assert isinstance(build_email_backend(settings), ConsoleEmailBackend)
    smtp = build_email_backend(settings.model_copy(update={"email_backend": "smtp"}))
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        smtp.send("a@example.com", "Subject", "Body")
