"""Admin user directory: filters, sorting and pagination."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_users_list_excludes_secrets(
    client: TestClient, admin_headers: dict[str, str], user_factory: object
) -> None:
    user_factory(email="visible@example.com")  # type: ignore[operator]
    response = client.get("/api/v1/users", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 2
    assert {item["email"] for item in body["items"]} == {
        "admin@example.com",
        "visible@example.com",
    }
    for item in body["items"]:
        assert "password_hash" not in item
        assert set(item) == {
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "last_login_at",
            "created_at",
        }


def test_search_is_case_insensitive_over_email_and_name(
    client: TestClient, admin_headers: dict[str, str], user_factory: object
) -> None:
    user_factory(email="asha.sharma@example.com", full_name="Asha Sharma")  # type: ignore[operator]
    user_factory(email="bikash@example.com", full_name="Bikash Thapa")  # type: ignore[operator]

    by_name = client.get("/api/v1/users", headers=admin_headers, params={"q": "asha"})
    assert by_name.status_code == 200
    assert [item["email"] for item in by_name.json()["items"]] == ["asha.sharma@example.com"]

    by_email = client.get("/api/v1/users", headers=admin_headers, params={"q": "BIKASH@"})
    assert [item["email"] for item in by_email.json()["items"]] == ["bikash@example.com"]


def test_role_and_active_filters(
    client: TestClient, admin_headers: dict[str, str], user_factory: object
) -> None:
    user_factory(email="inactive@example.com", is_active=False)  # type: ignore[operator]
    response = client.get(
        "/api/v1/users",
        headers=admin_headers,
        params={"role": "CUSTOMER", "is_active": False},
    )
    assert response.status_code == 200
    assert [item["email"] for item in response.json()["items"]] == ["inactive@example.com"]

    admins = client.get("/api/v1/users", headers=admin_headers, params={"role": "ADMIN"})
    assert [item["email"] for item in admins.json()["items"]] == ["admin@example.com"]


def test_invalid_role_filter_is_validation_error(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.get("/api/v1/users", headers=admin_headers, params={"role": "OWNER"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_sorting_and_pagination(
    client: TestClient, admin_headers: dict[str, str], user_factory: object
) -> None:
    for index in range(5):
        user_factory(email=f"user{index}@example.com", full_name=f"User {index}")  # type: ignore[operator]

    first = client.get(
        "/api/v1/users",
        headers=admin_headers,
        params={"sort_by": "email", "sort_order": "asc", "page_size": 2, "page": 1},
    )
    second = client.get(
        "/api/v1/users",
        headers=admin_headers,
        params={"sort_by": "email", "sort_order": "asc", "page_size": 2, "page": 2},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["total"] == 6
    assert first.json()["pages"] == 3
    assert len(first.json()["items"]) == 2
    assert first.json()["items"][0]["email"] < first.json()["items"][1]["email"]
    assert {item["email"] for item in first.json()["items"]}.isdisjoint(
        {item["email"] for item in second.json()["items"]}
    )


def test_page_size_is_bounded(client: TestClient, admin_headers: dict[str, str]) -> None:
    for page_size in (0, 101):
        response = client.get(
            "/api/v1/users", headers=admin_headers, params={"page_size": page_size}
        )
        assert response.status_code == 422
    response = client.get("/api/v1/users", headers=admin_headers, params={"page": 0})
    assert response.status_code == 422


def test_last_login_sorting_puts_never_logged_in_last(
    client: TestClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    user_factory: object,
) -> None:
    user_factory(email="never@example.com")  # type: ignore[operator]
    response = client.get(
        "/api/v1/users",
        headers=admin_headers,
        params={"sort_by": "last_login_at", "sort_order": "desc"},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert {item["email"] for item in items[:2]} == {
        "admin@example.com",
        "customer@example.com",
    }
    assert items[-1]["email"] == "never@example.com"
    assert items[-1]["last_login_at"] is None
