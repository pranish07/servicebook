"""Shared pytest fixtures.

Environment is configured *before* any application import so the single
``Settings`` object and the SQLAlchemy engine point at the disposable test
database. Every test gets a clean schema, a frozen clock and an in-memory
Redis substitute.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import fakeredis
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = "postgresql+psycopg://servicebook:servicebook@127.0.0.1:55432/servicebook_test"

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": TEST_DATABASE_URL,
        "REDIS_URL": "",
        "RATE_LIMIT_ENABLED": "false",
        "SECRET_KEY": "test-secret-key-that-is-long-enough-123456",
        "ACCESS_TOKEN_TTL_MINUTES": "240",
        "DB_POOL_SIZE": "20",
        "METRICS_ENABLED": "false",
        "SEED_ON_START": "false",
        "LOG_LEVEL": "CRITICAL",
    }
)

from app.core.cache import Cache  # noqa: E402
from app.core.clock import FrozenClock, get_clock  # noqa: E402
from app.core.dependencies import get_cache  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.services.models import Service  # noqa: E402
from app.modules.users.models import User  # noqa: E402
from app.realtime.events import NoopPublisher  # noqa: E402
from app.realtime.hub import get_publisher  # noqa: E402

from tests.support import (  # noqa: E402
    ADMIN_PASSWORD,
    CUSTOMER_PASSWORD,
    DEFAULT_START,
    FROZEN_NOW,
)

_TABLES = (
    "notifications",
    "booking_status_history",
    "bookings",
    "refresh_tokens",
    "services",
    "users",
)


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> Iterator[None]:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_database(_migrated_database: None) -> Iterator[None]:
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {', '.join(_TABLES)} RESTART IDENTITY CASCADE"))
    yield
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {', '.join(_TABLES)} RESTART IDENTITY CASCADE"))


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_NOW)


@pytest.fixture
def fake_redis() -> fakeredis.FakeRedis:
    return fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def cache(fake_redis: fakeredis.FakeRedis) -> Cache:
    return Cache(None, client=fake_redis)


@pytest.fixture
def client(clock: FrozenClock, cache: Cache) -> Iterator[TestClient]:
    application = create_app()
    application.dependency_overrides[get_clock] = lambda: clock
    application.dependency_overrides[get_cache] = lambda: cache
    application.dependency_overrides[get_publisher] = lambda: NoopPublisher()
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()


@pytest.fixture
def realtime_client(clock: FrozenClock, cache: Cache) -> Iterator[TestClient]:
    """Client wired to the real hub (no publisher override) for WebSocket tests."""
    application = create_app()
    application.dependency_overrides[get_clock] = lambda: clock
    application.dependency_overrides[get_cache] = lambda: cache
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()


@pytest.fixture
def raw_client(clock: FrozenClock, cache: Cache) -> Iterator[TestClient]:
    """Client that surfaces unhandled exceptions instead of TestClient re-raising."""
    application = create_app()
    application.dependency_overrides[get_clock] = lambda: clock
    application.dependency_overrides[get_cache] = lambda: cache
    application.dependency_overrides[get_publisher] = lambda: NoopPublisher()
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
    application.dependency_overrides.clear()


@pytest.fixture
def user_factory() -> Callable[..., User]:
    def make_user(
        *,
        email: str | None = None,
        password: str = CUSTOMER_PASSWORD,
        role: str = "CUSTOMER",
        full_name: str = "Test User",
        phone: str | None = "+9779800000000",
        is_active: bool = True,
        **overrides: Any,
    ) -> User:
        with SessionLocal() as db:
            user = User(
                email=email or f"user-{uuid.uuid4().hex[:10]}@example.com",
                full_name=full_name,
                phone=phone,
                password_hash=hash_password(password),
                role=role,
                is_active=is_active,
                **overrides,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            db.expunge(user)
            return user

    return make_user


@pytest.fixture
def service_factory() -> Callable[..., Service]:
    def make_service(
        *,
        name: str | None = None,
        description: str = "A thorough and reliable test service.",
        category: str = "Home Cleaning",
        price: Decimal | str = Decimal("2500.00"),
        duration_minutes: int = 120,
        slot_interval_minutes: int = 30,
        capacity: int = 2,
        opening_time: Any = None,
        closing_time: Any = None,
        available_weekdays: list[int] | None = None,
        is_active: bool = True,
        **overrides: Any,
    ) -> Service:
        from datetime import time

        with SessionLocal() as db:
            service = Service(
                name=name or f"Service {uuid.uuid4().hex[:8]}",
                description=description,
                category=category,
                price=Decimal(str(price)),
                duration_minutes=duration_minutes,
                slot_interval_minutes=slot_interval_minutes,
                capacity=capacity,
                opening_time=opening_time or time(9, 0),
                closing_time=closing_time or time(18, 0),
                available_weekdays=available_weekdays or [1, 2, 3, 4, 5, 6, 7],
                is_active=is_active,
                **overrides,
            )
            db.add(service)
            db.commit()
            db.refresh(service)
            db.expunge(service)
            return service

    return make_service


def login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def customer(user_factory: Callable[..., User]) -> User:
    return user_factory(email="customer@example.com", password=CUSTOMER_PASSWORD)


@pytest.fixture
def admin(user_factory: Callable[..., User]) -> User:
    return user_factory(
        email="admin@example.com",
        password=ADMIN_PASSWORD,
        role="ADMIN",
        full_name="Admin User",
    )


@pytest.fixture
def customer_token(client: TestClient, customer: User) -> str:
    return login(client, customer.email, CUSTOMER_PASSWORD)


@pytest.fixture
def admin_token(client: TestClient, admin: User) -> str:
    return login(client, admin.email, ADMIN_PASSWORD)


@pytest.fixture
def customer_headers(customer_token: str) -> dict[str, str]:
    return auth(customer_token)


@pytest.fixture
def admin_headers(admin_token: str) -> dict[str, str]:
    return auth(admin_token)


def booking_payload(
    service_id: uuid.UUID,
    *,
    start: str = DEFAULT_START,
    **overrides: Any,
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


@pytest.fixture
def make_booking(
    client: TestClient,
    user_factory: Callable[..., User],
    service_factory: Callable[..., Service],
) -> Callable[..., dict[str, Any]]:
    """Create a booking through the API as a fresh customer by default."""

    def factory(
        *,
        service: Service | None = None,
        user: User | None = None,
        start: str = DEFAULT_START,
        password: str = CUSTOMER_PASSWORD,
        headers: dict[str, str] | None = None,
        **overrides: Any,
    ) -> dict[str, Any]:
        chosen_service = service or service_factory()
        chosen_user = user or user_factory()
        chosen_headers = headers or auth(login(client, chosen_user.email, password))
        response = client.post(
            "/api/v1/bookings",
            json=booking_payload(chosen_service.id, start=start, **overrides),
            headers=chosen_headers,
        )
        assert response.status_code == 201, response.text
        return response.json()

    return factory
