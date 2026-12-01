"""Booking creation: validation, snapshots, conflicts, idempotency and reads."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from tests.support import (
    DEFAULT_DAY,
    auth,
    booking_payload,
    login,
    unique_email,
)

KATHMANDU = ZoneInfo("Asia/Kathmandu")


def local_start(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute), tzinfo=KATHMANDU).isoformat()


def test_create_booking_snapshot_and_history(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory(name="Deep Clean", price="3200.50", capacity=2)  # type: ignore[operator]
    response = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["reference"].startswith("BK-")
    assert len(body["reference"]) == 11
    assert body["service_name"] == "Deep Clean"
    assert body["price"] == "3200.50"
    assert body["version"] == 1
    assert body["cancelled_at"] is None
    assert (
        body["scheduled_end"].startswith("2030") or body["scheduled_end"] > body["scheduled_start"]
    )
    assert response.headers["Location"] == f"/api/v1/bookings/{body['id']}"

    detail = client.get(f"/api/v1/admin/bookings/{body['id']}", headers=admin_headers)
    assert detail.status_code == 200
    history = detail.json()["history"]
    assert len(history) == 1
    assert history[0]["from_status"] is None
    assert history[0]["to_status"] == "PENDING"
    assert history[0]["action"] == "CREATED"
    assert detail.json()["customer"]["email"] == "customer@example.com"


def test_reference_format_is_crockford_base32(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    body = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    ).json()
    suffix = body["reference"].removeprefix("BK-")
    assert len(suffix) == 8
    assert set(suffix) <= set("0123456789ABCDEFGHJKMNPQRSTVWXYZ")


def test_unknown_and_inactive_service(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    unknown = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(uuid.uuid4())
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "SERVICE_NOT_FOUND"

    inactive = service_factory(is_active=False)  # type: ignore[operator]
    response = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(inactive.id)
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERVICE_INACTIVE"


def test_naive_datetime_is_rejected(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    response = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start="2030-01-02T10:00:00"),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_BOOKING_TIME"
    assert response.json()["error"]["details"] == {"reason": "NAIVE_DATETIME"}


def test_closed_day_is_rejected(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory(available_weekdays=[1])  # type: ignore[operator]
    day = date.fromisoformat(DEFAULT_DAY)
    while day.isoweekday() == 1:
        day += timedelta(days=1)
    response = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=local_start(day, 10)),
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"] == {"reason": "CLOSED_DAY"}


def test_outside_hours_and_off_grid_are_rejected(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    day = date.fromisoformat(DEFAULT_DAY)
    outside = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=local_start(day, 8, 30)),
    )
    assert outside.status_code == 422
    assert outside.json()["error"]["details"] == {"reason": "OUTSIDE_HOURS"}

    off_grid = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=local_start(day, 10, 10)),
    )
    assert off_grid.status_code == 422
    assert off_grid.json()["error"]["details"] == {"reason": "NOT_ON_GRID"}


def test_too_soon_is_rejected(
    client: TestClient, customer_headers: dict[str, str], service_factory: object, clock: object
) -> None:
    service = service_factory(  # type: ignore[operator]
        opening_time=time(0, 0),
        closing_time=time(23, 55),
        duration_minutes=5,
        slot_interval_minutes=5,
    )
    now = clock.now().astimezone(KATHMANDU)  # type: ignore[attr-defined]
    candidate = (now + timedelta(minutes=30)).replace(second=0, microsecond=0)
    candidate = candidate.replace(minute=(candidate.minute // 5) * 5)
    response = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=candidate.isoformat()),
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["details"] == {"reason": "TOO_SOON"}


def test_too_far_is_rejected(
    client: TestClient, customer_headers: dict[str, str], service_factory: object, clock: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    today = clock.now().astimezone(KATHMANDU).date()  # type: ignore[attr-defined]
    response = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=local_start(today + timedelta(days=91), 10)),
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"] == {"reason": "TOO_FAR"}


def test_duplicate_booking_is_prevented(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    first = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    )
    assert first.status_code == 201
    second = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "DUPLICATE_BOOKING"

    with_capacity = service_factory(capacity=5)  # type: ignore[operator]
    again = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(with_capacity.id)
    )
    assert again.status_code == 201


def test_capacity_conflict_uses_peak_concurrency(
    client: TestClient,
    customer_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory(capacity=1, duration_minutes=120, slot_interval_minutes=30)  # type: ignore[operator]
    first = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=local_start(date.fromisoformat(DEFAULT_DAY), 10)),
    )
    assert first.status_code == 201, first.text

    other = user_factory(email=unique_email("other"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    overlapping = client.post(
        "/api/v1/bookings",
        headers=other_headers,
        json=booking_payload(service.id, start=local_start(date.fromisoformat(DEFAULT_DAY), 11)),
    )
    assert overlapping.status_code == 409
    assert overlapping.json()["error"]["code"] == "SLOT_UNAVAILABLE"

    adjacent = client.post(
        "/api/v1/bookings",
        headers=other_headers,
        json=booking_payload(service.id, start=local_start(date.fromisoformat(DEFAULT_DAY), 12)),
    )
    assert adjacent.status_code == 201, adjacent.text


def test_idempotency_key_replays_the_same_booking(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    payload = booking_payload(service.id)
    headers = {**customer_headers, "Idempotency-Key": "create-booking-0001"}

    first = client.post("/api/v1/bookings", headers=headers, json=payload)
    second = client.post("/api/v1/bookings", headers=headers, json=payload)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.headers["Idempotent-Replay"] == "true"
    assert second.json()["id"] == first.json()["id"]

    listing = client.get("/api/v1/bookings", headers=customer_headers)
    assert listing.json()["total"] == 1


def test_idempotency_key_payload_mismatch(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    headers = {**customer_headers, "Idempotency-Key": "create-booking-0002"}
    assert (
        client.post(
            "/api/v1/bookings", headers=headers, json=booking_payload(service.id)
        ).status_code
        == 201
    )
    mismatch = client.post(
        "/api/v1/bookings",
        headers=headers,
        json=booking_payload(service.id, notes="A different payload"),
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_idempotency_key_length_is_validated(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    short = client.post(
        "/api/v1/bookings",
        headers={**customer_headers, "Idempotency-Key": "short"},
        json=booking_payload(service.id),
    )
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"

    too_long = client.post(
        "/api/v1/bookings",
        headers={**customer_headers, "Idempotency-Key": "x" * 65},
        json=booking_payload(service.id),
    )
    assert too_long.status_code == 422


def test_idempotency_key_is_scoped_to_customer(
    client: TestClient,
    customer_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    key = {"Idempotency-Key": "shared-key-123"}
    first = client.post(
        "/api/v1/bookings", headers={**customer_headers, **key}, json=booking_payload(service.id)
    )
    assert first.status_code == 201

    other = user_factory(email=unique_email("idem"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    second = client.post(
        "/api/v1/bookings", headers={**other_headers, **key}, json=booking_payload(service.id)
    )
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]


def test_cross_customer_detail_is_not_found(
    client: TestClient,
    customer_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    ).json()

    other = user_factory(email=unique_email("nosy"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    response = client.get(f"/api/v1/bookings/{booking['id']}", headers=other_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"


def test_etag_and_conditional_get(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    ).json()
    detail = client.get(f"/api/v1/bookings/{booking['id']}", headers=customer_headers)
    assert detail.headers["ETag"] == '"1"'
    cached = client.get(
        f"/api/v1/bookings/{booking['id']}",
        headers={**customer_headers, "If-None-Match": '"1"'},
    )
    assert cached.status_code == 304
    assert cached.content == b""


def test_booking_payload_validation(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    payload = booking_payload(service.id)
    payload.pop("contact_phone")
    missing = client.post("/api/v1/bookings", headers=customer_headers, json=payload)
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_phone = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, contact_phone="call-me"),
    )
    assert bad_phone.status_code == 422

    extra = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, status="CONFIRMED"),
    )
    assert extra.status_code == 422


def test_list_filters_sorting_and_pagination(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
    user_factory: object,
) -> None:
    service_a = service_factory(name="Service A")  # type: ignore[operator]
    service_b = service_factory(name="Service B")  # type: ignore[operator]
    day = date.fromisoformat(DEFAULT_DAY)

    first = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service_a.id, start=local_start(day, 10)),
    ).json()
    second = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service_b.id, start=local_start(day, 14)),
    ).json()
    assert (
        client.patch(
            f"/api/v1/admin/bookings/{second['id']}/status",
            headers=admin_headers,
            json={"status": "CANCELLED", "reason": "Customer asked to cancel"},
        ).status_code
        == 200
    )

    all_bookings = client.get("/api/v1/bookings", headers=customer_headers)
    assert all_bookings.json()["total"] == 2

    filtered = client.get(
        "/api/v1/bookings", headers=customer_headers, params={"status": "PENDING"}
    )
    assert [item["id"] for item in filtered.json()["items"]] == [first["id"]]

    by_service = client.get(
        "/api/v1/bookings", headers=customer_headers, params={"service_id": service_b.id}
    )
    assert [item["id"] for item in by_service.json()["items"]] == [second["id"]]

    todays = client.get(
        "/api/v1/bookings",
        headers=customer_headers,
        params={"date_from": DEFAULT_DAY, "date_to": DEFAULT_DAY},
    )
    assert todays.json()["total"] == 2

    ascending = client.get(
        "/api/v1/bookings",
        headers=customer_headers,
        params={"sort_by": "scheduled_start", "sort_order": "asc"},
    )
    assert [item["id"] for item in ascending.json()["items"]] == [first["id"], second["id"]]

    paged = client.get(
        "/api/v1/bookings", headers=customer_headers, params={"page_size": 1, "page": 2}
    )
    assert paged.json()["pages"] == 2
    assert len(paged.json()["items"]) == 1


def test_reversed_date_range_is_unprocessable(
    client: TestClient, customer_headers: dict[str, str]
) -> None:
    response = client.get(
        "/api/v1/bookings",
        headers=customer_headers,
        params={"date_from": "2030-02-10", "date_to": "2030-02-01"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_summary_counts_and_upcoming(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    ).json()
    summary = client.get("/api/v1/bookings/summary", headers=customer_headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["counts"] == {
        "PENDING": 1,
        "CONFIRMED": 0,
        "IN_PROGRESS": 0,
        "COMPLETED": 0,
        "CANCELLED": 0,
    }
    assert [item["id"] for item in body["upcoming"]] == [booking["id"]]


def test_booking_can_be_recreated_after_cancellation(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    first = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    ).json()
    assert (
        client.post(f"/api/v1/bookings/{first['id']}/cancel", headers=customer_headers).status_code
        == 200
    )
    second = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    )
    assert second.status_code == 201
    assert second.json()["id"] != first["id"]
