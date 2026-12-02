"""Admin booking oversight: filtering, detail, statistics and cache."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.db.session import SessionLocal, engine
from app.modules.bookings.models import Booking
from app.modules.users.models import User
from fastapi.testclient import TestClient
from sqlalchemy import event
from tests.support import DEFAULT_DAY, DEFAULT_START, auth, booking_payload, login, unique_email


def create_for(
    client: TestClient, headers: dict[str, str], service_id: uuid.UUID, **overrides: object
) -> dict[str, object]:
    response = client.post(
        "/api/v1/bookings", headers=headers, json=booking_payload(service_id, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def transition(
    client: TestClient, headers: dict[str, str], booking_id: object, status: str
) -> dict[str, object]:
    response = client.patch(
        f"/api/v1/admin/bookings/{booking_id}/status",
        headers=headers,
        json={"status": status},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_admin_list_includes_customer_and_service(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory(name="Admin Visible")  # type: ignore[operator]
    booking = create_for(client, customer_headers, service.id)

    response = client.get("/api/v1/admin/bookings", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == booking["id"]
    assert item["customer"]["email"] == "customer@example.com"
    assert item["service_name"] == "Admin Visible"
    assert "password_hash" not in item["customer"]


def test_admin_filters_by_status_customer_service_and_date(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    customer: User,
    user_factory: object,
    service_factory: object,
) -> None:
    service_a = service_factory(name="Filter A")  # type: ignore[operator]
    service_b = service_factory(name="Filter B")  # type: ignore[operator]
    first = create_for(client, customer_headers, service_a.id)
    second = create_for(
        client, customer_headers, service_b.id, start=DEFAULT_START.replace("10:00", "14:00")
    )
    transition(client, admin_headers, first["id"], "CONFIRMED")

    pending = client.get(
        "/api/v1/admin/bookings", headers=admin_headers, params={"status": "PENDING"}
    )
    assert [item["id"] for item in pending.json()["items"]] == [second["id"]]

    both = client.get(
        "/api/v1/admin/bookings",
        headers=admin_headers,
        params=[("status", "PENDING"), ("status", "CONFIRMED")],
    )
    assert both.json()["total"] == 2

    by_service = client.get(
        "/api/v1/admin/bookings", headers=admin_headers, params={"service_id": service_a.id}
    )
    assert [item["id"] for item in by_service.json()["items"]] == [first["id"]]

    with_customer = client.get(
        "/api/v1/admin/bookings", headers=admin_headers, params={"customer_id": str(customer.id)}
    )
    assert {item["id"] for item in with_customer.json()["items"]} == {
        first["id"],
        second["id"],
    }

    by_date = client.get(
        "/api/v1/admin/bookings",
        headers=admin_headers,
        params={"date_from": DEFAULT_DAY, "date_to": DEFAULT_DAY},
    )
    assert by_date.json()["total"] == 2


def test_admin_search_by_reference_customer_and_email(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    booking = create_for(client, customer_headers, service.id)

    by_reference = client.get(
        "/api/v1/admin/bookings", headers=admin_headers, params={"q": booking["reference"]}
    )
    assert [item["id"] for item in by_reference.json()["items"]] == [booking["id"]]

    by_name = client.get("/api/v1/admin/bookings", headers=admin_headers, params={"q": "test user"})
    assert by_name.json()["total"] == 1

    by_email = client.get(
        "/api/v1/admin/bookings", headers=admin_headers, params={"q": "customer@example.com"}
    )
    assert by_email.json()["total"] == 1

    literal_percent = client.get("/api/v1/admin/bookings", headers=admin_headers, params={"q": "%"})
    assert literal_percent.json()["total"] == 0


def test_admin_list_pagination_and_sorting(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    for hour in (10, 12, 14):
        create_for(
            client,
            customer_headers,
            service.id,
            start=DEFAULT_START.replace("10:00", f"{hour:02d}:00"),
        )
    response = client.get(
        "/api/v1/admin/bookings",
        headers=admin_headers,
        params={"sort_by": "scheduled_start", "sort_order": "asc", "page_size": 2, "page": 1},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert response.json()["pages"] == 2
    scheduled_start = datetime.fromisoformat(response.json()["items"][0]["scheduled_start"])
    assert scheduled_start.astimezone(ZoneInfo("Asia/Kathmandu")).strftime("%H:%M") == "10:00"


def test_admin_list_does_not_issue_n_plus_one_queries(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    for hour in (10, 12, 14, 16):
        create_for(
            client,
            customer_headers,
            service.id,
            start=DEFAULT_START.replace("10:00", f"{hour:02d}:00"),
        )
    statements: list[str] = []

    def before_cursor_execute(
        _conn: object, _cursor: object, statement: str, *_args: object
    ) -> None:
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        response = client.get(
            "/api/v1/admin/bookings",
            headers=admin_headers,
            params={"q": "customer@example.com"},
        )
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)

    assert response.status_code == 200
    assert len(response.json()["items"]) == 4
    # One page query + one count query. Joined eager loading is inside them.
    assert len(statements) <= 3, statements


def test_admin_stats_counts_revenue_and_top_services(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    user_factory: object,
    service_factory: object,
) -> None:
    service = service_factory(name="Stats Service", price="1250.50")  # type: ignore[operator]
    completed = create_for(client, customer_headers, service.id)
    for status in ("CONFIRMED", "IN_PROGRESS", "COMPLETED"):
        transition(client, admin_headers, completed["id"], status)

    other = user_factory(email=unique_email("pending"))  # type: ignore[operator]
    other_headers = auth(login(client, other.email))
    create_for(client, other_headers, service.id, start=DEFAULT_START.replace("10:00", "12:00"))

    # Revenue counts completed bookings that were scheduled in the last 30 days.
    with SessionLocal() as db:
        stored = db.get(Booking, uuid.UUID(str(completed["id"])))
        assert stored is not None
        stored.scheduled_start = stored.scheduled_start - timedelta(days=3)
        stored.scheduled_end = stored.scheduled_end - timedelta(days=3)
        db.commit()

    response = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["counts_by_status"]["COMPLETED"] == 1
    assert body["counts_by_status"]["PENDING"] == 1
    assert body["timezone"] == "Asia/Kathmandu"
    assert len(body["bookings_per_day"]) == 14
    assert body["top_services"][0]["name"] == "Stats Service"
    assert body["top_services"][0]["bookings"] == 2
    # The completed booking is within the next seven days and worth 1250.50.
    assert body["next_7_days"] >= 1
    assert body["completed_revenue_30d"] in {"1250.50", "1250.5"}


def test_stats_cache_hit_and_booking_invalidation(
    client: TestClient,
    customer_headers: dict[str, str],
    admin_headers: dict[str, str],
    service_factory: object,
) -> None:
    service = service_factory()  # type: ignore[operator]
    create_for(client, customer_headers, service.id)

    first = client.get("/api/v1/admin/stats", headers=admin_headers)
    second = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "HIT"
    assert first.json() == second.json()

    other_service = service_factory(name="Second Stats Service")  # type: ignore[operator]
    create_for(
        client, customer_headers, other_service.id, start=DEFAULT_START.replace("10:00", "13:00")
    )

    refreshed = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert refreshed.headers["X-Cache"] == "MISS"
    assert refreshed.json()["counts_by_status"]["PENDING"] == 2


def test_admin_list_invalid_filters_are_422(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    for params in (
        {"sort_by": "nope"},
        {"status": "UNKNOWN"},
        {"page_size": 0},
        {"date_from": "2030-02-10", "date_to": "2030-02-01"},
    ):
        response = client.get("/api/v1/admin/bookings", headers=admin_headers, params=params)
        assert response.status_code == 422, params


def test_stats_require_admin(client: TestClient, customer_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/admin/stats", headers=customer_headers)
    assert response.status_code == 403
