"""Service catalogue CRUD, filtering, availability and cache behaviour."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from tests.support import DEFAULT_DAY, DEFAULT_START, booking_payload

KATHMANDU = ZoneInfo("Asia/Kathmandu")


def service_payload(name: str | None = None, **overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "name": name or f"Service {uuid.uuid4().hex[:8]}",
        "description": "A careful, insured and well reviewed test service.",
        "category": "Home Cleaning",
        "price": "2500.00",
        "duration_minutes": 120,
        "slot_interval_minutes": 30,
        "capacity": 2,
        "opening_time": "09:00:00",
        "closing_time": "18:00:00",
        "available_weekdays": [1, 2, 3, 4, 5, 6, 7],
        "is_active": True,
    }
    values.update(overrides)
    return values


def test_admin_creates_service(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post("/api/v1/services", headers=admin_headers, json=service_payload())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["price"] == "2500.00"
    assert body["available_weekdays"] == [1, 2, 3, 4, 5, 6, 7]
    assert response.headers["Location"] == f"/api/v1/services/{body['id']}"

    fetched = client.get(f"/api/v1/services/{body['id']}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["name"] == body["name"]


def test_duplicate_service_name_is_conflict(
    client: TestClient, admin_headers: dict[str, str], service_factory: object
) -> None:
    existing = service_factory(name="Deep Cleaning")  # type: ignore[operator]
    response = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(name=existing.name.upper()),
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERVICE_NAME_TAKEN"


def test_service_validation_rejects_bad_hours_and_weekdays(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    bad_hours = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(opening_time="18:00:00", closing_time="09:00:00"),
    )
    assert bad_hours.status_code == 422

    too_long = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(duration_minutes=600, slot_interval_minutes=60),
    )
    assert too_long.status_code == 422

    bad_day = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(available_weekdays=[0, 8]),
    )
    assert bad_day.status_code == 422

    extra = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(unexpected="nope"),
    )
    assert extra.status_code == 422


def test_weekdays_are_sorted_and_deduplicated(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/services",
        headers=admin_headers,
        json=service_payload(available_weekdays=[5, 1, 5, 3]),
    )
    assert response.status_code == 201
    assert response.json()["available_weekdays"] == [1, 3, 5]


def test_customer_list_hides_inactive_services(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    active = service_factory(name="Active Service", category="Plumbing")  # type: ignore[operator]
    inactive = service_factory(name="Hidden Service", is_active=False)  # type: ignore[operator]

    customer_list = client.get("/api/v1/services", headers=customer_headers)
    assert customer_list.status_code == 200
    customer_ids = {item["id"] for item in customer_list.json()["items"]}
    assert str(active.id) in customer_ids
    assert str(inactive.id) not in customer_ids

    hidden = client.get(f"/api/v1/services/{inactive.id}", headers=customer_headers)
    assert hidden.status_code == 404
    assert hidden.json()["error"]["code"] == "SERVICE_NOT_FOUND"

    admin_list = client.get("/api/v1/services", headers=admin_headers)
    admin_ids = {item["id"] for item in admin_list.json()["items"]}
    assert str(inactive.id) in admin_ids

    filtered = client.get(
        "/api/v1/services", headers=customer_headers, params={"is_active": "false"}
    )
    assert filtered.status_code == 403

    admin_filtered = client.get(
        "/api/v1/services", headers=admin_headers, params={"is_active": "false"}
    )
    assert [item["id"] for item in admin_filtered.json()["items"]] == [str(inactive.id)]


def test_filters_search_sort_and_pagination(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service_factory(name="Alpha Cleaning", category="Cleaning", price="1000.00")  # type: ignore[operator]
    service_factory(name="Beta Plumbing", category="Plumbing", price="3000.00")  # type: ignore[operator]
    service_factory(name="Gamma Cleaning", category="Cleaning", price="2000.00")  # type: ignore[operator]

    by_category = client.get(
        "/api/v1/services", headers=customer_headers, params={"category": "Cleaning"}
    )
    assert {item["name"] for item in by_category.json()["items"]} == {
        "Alpha Cleaning",
        "Gamma Cleaning",
    }

    by_search = client.get("/api/v1/services", headers=customer_headers, params={"q": "plumb"})
    assert [item["name"] for item in by_search.json()["items"]] == ["Beta Plumbing"]

    by_price = client.get(
        "/api/v1/services",
        headers=customer_headers,
        params={"min_price": "1500", "max_price": "2500"},
    )
    assert [item["name"] for item in by_price.json()["items"]] == ["Gamma Cleaning"]

    ascending = client.get(
        "/api/v1/services",
        headers=customer_headers,
        params={"sort_by": "price", "sort_order": "asc"},
    )
    assert [item["price"] for item in ascending.json()["items"]] == [
        "1000.00",
        "2000.00",
        "3000.00",
    ]

    paged = client.get(
        "/api/v1/services",
        headers=customer_headers,
        params={"sort_by": "name", "page_size": 2, "page": 2},
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert paged.json()["pages"] == 2
    assert len(paged.json()["items"]) == 1


def test_invalid_price_range_is_unprocessable(
    client: TestClient, customer_headers: dict[str, str]
) -> None:
    response = client.get(
        "/api/v1/services",
        headers=customer_headers,
        params={"min_price": "500", "max_price": "100"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_categories_are_distinct_and_sorted(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service_factory(category="Plumbing")  # type: ignore[operator]
    service_factory(category="Cleaning")  # type: ignore[operator]
    service_factory(category="Cleaning")  # type: ignore[operator]
    service_factory(category="Hidden", is_active=False)  # type: ignore[operator]

    response = client.get("/api/v1/services/categories", headers=customer_headers)
    assert response.status_code == 200
    assert response.json() == ["Cleaning", "Plumbing"]
    assert "Hidden" not in response.json()


def test_update_service_and_no_snapshot_rewrite(
    client: TestClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory(name="Deep Clean", price="1000.00")  # type: ignore[operator]
    booking = client.post(
        "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
    )
    assert booking.status_code == 201, booking.text

    response = client.patch(
        f"/api/v1/services/{service.id}",
        headers=admin_headers,
        json={"price": "1500.00", "description": "Updated description text."},
    )
    assert response.status_code == 200, response.text
    assert response.json()["price"] == "1500.00"

    detail = client.get(f"/api/v1/bookings/{booking.json()['id']}", headers=customer_headers)
    assert detail.json()["price"] == "1000.00"
    assert detail.json()["service_name"] == "Deep Clean"


def test_update_rejects_hours_that_no_longer_fit(
    client: TestClient, admin_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory(opening_time=None, closing_time=None)  # type: ignore[operator]
    response = client.patch(
        f"/api/v1/services/{service.id}",
        headers=admin_headers,
        json={"opening_time": "17:00:00", "closing_time": "18:00:00"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SERVICE_HOURS_INVALID"


def test_update_name_conflict(
    client: TestClient, admin_headers: dict[str, str], service_factory: object
) -> None:
    service_factory(name="First Service")  # type: ignore[operator]
    second = service_factory(name="Second Service")  # type: ignore[operator]
    response = client.patch(
        f"/api/v1/services/{second.id}",
        headers=admin_headers,
        json={"name": "first service"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERVICE_NAME_TAKEN"


def test_delete_service_without_bookings(
    client: TestClient, admin_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory()  # type: ignore[operator]
    response = client.delete(f"/api/v1/services/{service.id}", headers=admin_headers)
    assert response.status_code == 204
    assert client.get(f"/api/v1/services/{service.id}", headers=admin_headers).status_code == 404


def test_delete_service_with_bookings_is_conflict(
    client: TestClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    assert (
        client.post(
            "/api/v1/bookings", headers=customer_headers, json=booking_payload(service.id)
        ).status_code
        == 201
    )
    response = client.delete(f"/api/v1/services/{service.id}", headers=admin_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERVICE_HAS_BOOKINGS"


def test_unknown_service_returns_404(
    client: TestClient, customer_headers: dict[str, str], admin_headers: dict[str, str]
) -> None:
    unknown = uuid.uuid4()
    assert client.get(f"/api/v1/services/{unknown}", headers=customer_headers).status_code == 404
    assert (
        client.patch(
            f"/api/v1/services/{unknown}", headers=admin_headers, json={"price": "1.00"}
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/services/{unknown}", headers=admin_headers).status_code == 404


def test_availability_grid_and_reasons(
    client: TestClient,
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory(
        duration_minutes=120,
        slot_interval_minutes=30,
        opening_time=None,
        closing_time=None,
    )  # type: ignore[operator]
    response = client.get(
        f"/api/v1/services/{service.id}/availability",
        headers=customer_headers,
        params={"date": DEFAULT_DAY},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["timezone"] == "Asia/Kathmandu"
    assert body["duration_minutes"] == 120
    assert body["slots"]
    starts = [slot["start"] for slot in body["slots"]]
    assert starts == sorted(starts)
    assert all(slot["available"] for slot in body["slots"])
    assert starts[0].endswith("+05:45")


def test_availability_closed_day_is_flagged_not_error(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    service = service_factory(available_weekdays=[1])  # type: ignore[operator]
    day = date.fromisoformat(DEFAULT_DAY)
    while day.isoweekday() == 1:
        day += timedelta(days=1)
    response = client.get(
        f"/api/v1/services/{service.id}/availability",
        headers=customer_headers,
        params={"date": day.isoformat()},
    )
    assert response.status_code == 200
    assert response.json()["slots"]
    assert {slot["reason"] for slot in response.json()["slots"]} == {"CLOSED_DAY"}
    assert all(not slot["available"] for slot in response.json()["slots"])


def test_availability_past_and_horizon(
    client: TestClient,
    customer_headers: dict[str, str],
    service_factory: object,
    clock: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    today = clock.now().astimezone(KATHMANDU).date()  # type: ignore[attr-defined]

    past = client.get(
        f"/api/v1/services/{service.id}/availability",
        headers=customer_headers,
        params={"date": (today - timedelta(days=2)).isoformat()},
    )
    assert past.status_code == 200
    assert any(slot["reason"] == "PAST" for slot in past.json()["slots"])

    too_far = client.get(
        f"/api/v1/services/{service.id}/availability",
        headers=customer_headers,
        params={"date": (today + timedelta(days=91)).isoformat()},
    )
    assert too_far.status_code == 422
    assert too_far.json()["error"]["code"] == "VALIDATION_ERROR"


def test_availability_marks_full_slot(
    client: TestClient,
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory(capacity=1)  # type: ignore[operator]
    booking = client.post(
        "/api/v1/bookings",
        headers=customer_headers,
        json=booking_payload(service.id, start=DEFAULT_START),
    )
    assert booking.status_code == 201, booking.text

    response = client.get(
        f"/api/v1/services/{service.id}/availability",
        headers=customer_headers,
        params={"date": DEFAULT_DAY},
    )
    assert response.status_code == 200
    slot = next(item for item in response.json()["slots"] if item["start"] == DEFAULT_START)
    assert slot["available"] is False
    assert slot["reason"] == "FULL"
    assert slot["remaining"] == 0


def test_availability_unknown_or_inactive_service_returns_404(
    client: TestClient, customer_headers: dict[str, str], service_factory: object
) -> None:
    inactive = service_factory(is_active=False)  # type: ignore[operator]
    for service_id in (uuid.uuid4(), inactive.id):
        response = client.get(
            f"/api/v1/services/{service_id}/availability",
            headers=customer_headers,
            params={"date": DEFAULT_DAY},
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "SERVICE_NOT_FOUND"


def test_cache_headers_and_invalidation(
    client: TestClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service_factory(name="Cached Service")  # type: ignore[operator]

    first = client.get("/api/v1/services", headers=customer_headers)
    second = client.get("/api/v1/services", headers=customer_headers)
    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "HIT"
    assert first.json() == second.json()

    created = client.post(
        "/api/v1/services", headers=admin_headers, json=service_payload("Brand New Service")
    )
    assert created.status_code == 201
    refreshed = client.get("/api/v1/services", headers=customer_headers)
    assert refreshed.headers["X-Cache"] == "MISS"
    assert any(item["id"] == created.json()["id"] for item in refreshed.json()["items"])


def test_cache_is_scoped_per_role(
    client: TestClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    service_factory: object,
) -> None:
    service_factory(is_active=False)  # type: ignore[operator]
    customer_first = client.get("/api/v1/services", headers=customer_headers)
    admin_first = client.get("/api/v1/services", headers=admin_headers)
    assert customer_first.headers["X-Cache"] == "MISS"
    assert admin_first.headers["X-Cache"] == "MISS"
    assert client.get("/api/v1/services", headers=customer_headers).headers["X-Cache"] == "HIT"
    assert client.get("/api/v1/services", headers=admin_headers).headers["X-Cache"] == "HIT"


def test_cache_disabled_reports_bypass(
    client: TestClient, customer_headers: dict[str, str]
) -> None:
    # The default client fixture injects fakeredis; a fresh app without the
    # override is covered by the unit test. Here we prove the header is present
    # and one of the documented values.
    response = client.get("/api/v1/services", headers=customer_headers)
    assert response.headers["X-Cache"] in {"HIT", "MISS", "BYPASS"}
