"""Customer cancellation, admin lifecycle and the explicit reopen flow."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.db.session import SessionLocal
from app.modules.bookings.models import Booking
from fastapi.testclient import TestClient
from tests.support import auth, booking_payload, login, unique_email

KATHMANDU = ZoneInfo("Asia/Kathmandu")


def create_booking(
    client: TestClient, headers: dict[str, str], service_id: uuid.UUID, **overrides: object
) -> dict[str, object]:
    response = client.post(
        "/api/v1/bookings",
        headers=headers,
        json=booking_payload(service_id, **overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


def admin_status(
    client: TestClient,
    headers: dict[str, str],
    booking_id: str,
    status: str,
    **payload: object,
) -> object:
    return client.patch(
        f"/api/v1/admin/bookings/{booking_id}/status",
        headers=headers,
        json={"status": status, **payload},
    )


def test_customer_cancels_pending_booking(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    response = client.post(
        f"/api/v1/bookings/{booking['id']}/cancel",
        headers=customer_headers,
        json={"reason": "Plans changed"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "CANCELLED"
    assert body["cancelled_at"] is not None
    assert body["cancellation_reason"] == "Plans changed"
    assert body["version"] == 2

    detail = client.get(f"/api/v1/bookings/{booking['id']}", headers=customer_headers)
    history = detail.json()["history"]
    assert [item["action"] for item in history] == ["CREATED", "CANCELLED_BY_CUSTOMER"]
    assert history[-1]["from_status"] == "PENDING"
    assert history[-1]["to_status"] == "CANCELLED"
    assert history[-1]["reason"] == "Plans changed"


def test_customer_cannot_cancel_after_start(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    with SessionLocal() as db:
        stored = db.get(Booking, uuid.UUID(str(booking["id"])))
        assert stored is not None
        stored.scheduled_start = stored.scheduled_start - timedelta(days=10)
        stored.scheduled_end = stored.scheduled_end - timedelta(days=10)
        db.commit()

    response = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=customer_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CANCELLATION_NOT_ALLOWED"
    assert response.json()["error"]["details"] == {"reason": "ALREADY_STARTED"}


def test_confirmed_cancellation_exact_window_boundary_is_allowed(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
    clock: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    assert admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED").status_code == 200

    start = datetime.fromisoformat(str(booking["scheduled_start"]))
    target = start - timedelta(hours=24)
    clock.advance(seconds=(target - clock.now()).total_seconds())  # type: ignore[attr-defined]
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=customer_headers)
    assert response.status_code == 200, response.text


def test_confirmed_cancellation_inside_window_is_denied(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
    clock: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    assert admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED").status_code == 200

    start = datetime.fromisoformat(str(booking["scheduled_start"]))
    target = start - timedelta(hours=23)
    clock.advance(seconds=(target - clock.now()).total_seconds())  # type: ignore[attr-defined]
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=customer_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CANCELLATION_NOT_ALLOWED"
    assert response.json()["error"]["details"] == {"reason": "WINDOW_CLOSED"}


def test_in_progress_booking_is_not_customer_cancellable(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    assert admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED").status_code == 200
    assert admin_status(client, admin_headers, str(booking["id"]), "IN_PROGRESS").status_code == 200
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=customer_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_customer_cannot_cancel_someone_elses_booking(
    client: TestClient,
    customer_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    other = user_factory(email=unique_email("other"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    response = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=other_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"


def test_admin_lifecycle_pending_to_completed(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)

    confirmed = admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "CONFIRMED"
    assert confirmed.json()["version"] == 2

    started = admin_status(client, admin_headers, str(booking["id"]), "IN_PROGRESS")
    assert started.status_code == 200
    assert started.json()["version"] == 3

    completed = admin_status(client, admin_headers, str(booking["id"]), "COMPLETED")
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["version"] == 4

    detail = client.get(f"/api/v1/admin/bookings/{booking['id']}", headers=admin_headers)
    assert [item["to_status"] for item in detail.json()["history"]] == [
        "PENDING",
        "CONFIRMED",
        "IN_PROGRESS",
        "COMPLETED",
    ]


def test_invalid_transitions_are_conflicts(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)

    for target in ("IN_PROGRESS", "COMPLETED", "PENDING"):
        response = admin_status(client, admin_headers, str(booking["id"]), target)
        assert response.status_code == 409, target
        assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"

    assert admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED").status_code == 200
    duplicate = admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED")
    assert duplicate.status_code == 409


def test_admin_cancel_requires_a_meaningful_reason(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)

    short = admin_status(client, admin_headers, str(booking["id"]), "CANCELLED", reason="too short")
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"

    missing = admin_status(client, admin_headers, str(booking["id"]), "CANCELLED")
    assert missing.status_code == 422

    cancelled = admin_status(
        client,
        admin_headers,
        str(booking["id"]),
        "CANCELLED",
        reason="Duplicate request from the customer",
    )
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["status"] == "CANCELLED"
    assert body["cancelled_at"] is not None
    assert body["cancellation_reason"] == "Duplicate request from the customer"

    detail = client.get(f"/api/v1/admin/bookings/{booking['id']}", headers=admin_headers)
    assert detail.json()["history"][-1]["action"] == "TRANSITION"


def test_expected_version_prevents_lost_updates(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)

    stale = admin_status(
        client, admin_headers, str(booking["id"]), "CONFIRMED", expected_version=99
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"
    assert stale.json()["error"]["details"]["current_version"] == 1

    fresh = admin_status(client, admin_headers, str(booking["id"]), "CONFIRMED", expected_version=1)
    assert fresh.status_code == 200


def test_admin_unknown_booking_is_404(client: TestClient, admin_headers: dict[str, str]) -> None:
    unknown = uuid.uuid4()
    assert client.get(f"/api/v1/admin/bookings/{unknown}", headers=admin_headers).status_code == 404
    assert admin_status(client, admin_headers, str(unknown), "CONFIRMED").status_code == 404
    assert (
        client.post(
            f"/api/v1/admin/bookings/{unknown}/reopen",
            headers=admin_headers,
            json={"reason": "A sufficiently long reason"},
        ).status_code
        == 404
    )


def cancel_booking(
    client: TestClient, headers: dict[str, str], booking_id: object
) -> dict[str, object]:
    response = client.post(f"/api/v1/bookings/{booking_id}/cancel", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_reopen_cancelled_booking(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    cancel_booking(client, customer_headers, booking["id"])

    response = client.post(
        f"/api/v1/admin/bookings/{booking['id']}/reopen",
        headers=admin_headers,
        json={"reason": "Customer called back and confirmed"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["cancelled_at"] is None
    assert body["cancellation_reason"] is None
    assert body["version"] == 3

    detail = client.get(f"/api/v1/admin/bookings/{booking['id']}", headers=admin_headers)
    assert [item["action"] for item in detail.json()["history"]] == [
        "CREATED",
        "CANCELLED_BY_CUSTOMER",
        "REOPENED",
    ]


def test_reopen_rejects_non_cancelled_and_short_reason(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)

    not_cancelled = client.post(
        f"/api/v1/admin/bookings/{booking['id']}/reopen",
        headers=admin_headers,
        json={"reason": "A sufficiently long reason"},
    )
    assert not_cancelled.status_code == 409
    assert not_cancelled.json()["error"]["code"] == "BOOKING_NOT_REOPENABLE"

    cancel_booking(client, customer_headers, booking["id"])
    short = client.post(
        f"/api/v1/admin/bookings/{booking['id']}/reopen",
        headers=admin_headers,
        json={"reason": "too short"},
    )
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"


def test_reopen_rejects_past_start(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    cancel_booking(client, customer_headers, booking["id"])
    with SessionLocal() as db:
        stored = db.get(Booking, uuid.UUID(str(booking["id"])))
        assert stored is not None
        stored.scheduled_start = stored.scheduled_start - timedelta(days=10)
        stored.scheduled_end = stored.scheduled_end - timedelta(days=10)
        db.commit()

    response = client.post(
        f"/api/v1/admin/bookings/{booking['id']}/reopen",
        headers=admin_headers,
        json={"reason": "A sufficiently long reason"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BOOKING_NOT_REOPENABLE"
    assert response.json()["error"]["details"] == {"reason": "START_IN_PAST"}


def test_reopen_rejects_inactive_service(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_booking(client, customer_headers, service.id)
    cancel_booking(client, customer_headers, booking["id"])
    deactivated = client.patch(
        f"/api/v1/services/{service.id}", headers=admin_headers, json={"is_active": False}
    )
    assert deactivated.status_code == 200

    response = client.post(
        f"/api/v1/admin/bookings/{booking['id']}/reopen",
        headers=admin_headers,
        json={"reason": "A sufficiently long reason"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERVICE_INACTIVE"


def test_reopen_respects_capacity(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory(capacity=1)  # type: ignore[operator]
    original = create_booking(client, customer_headers, service.id)
    cancel_booking(client, customer_headers, original["id"])

    other = user_factory(email=unique_email("replacement"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    replacement = create_booking(client, other_headers, service.id)
    assert replacement["id"] != original["id"]

    response = client.post(
        f"/api/v1/admin/bookings/{original['id']}/reopen",
        headers=admin_headers,
        json={"reason": "Customer wants the original slot back"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SLOT_UNAVAILABLE"
