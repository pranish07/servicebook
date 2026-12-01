"""Real-thread races: row locks, capacity, idempotency and reopen."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from threading import Barrier
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from app.core.clock import FrozenClock
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.bookings import service as booking_service
from app.modules.bookings.models import Booking
from app.modules.bookings.schemas import BookingCreate
from app.modules.bookings.state_machine import BookingStatus
from app.modules.users.models import User
from sqlalchemy import func, select
from tests.support import CUSTOMER_PASSWORD, DEFAULT_START, booking_payload

pytestmark = pytest.mark.concurrency
KATHMANDU = ZoneInfo("Asia/Kathmandu")


def create_users(count: int, *, role: str = "CUSTOMER", prefix: str = "racer") -> list[uuid.UUID]:
    hashed = hash_password(CUSTOMER_PASSWORD)
    with SessionLocal() as db:
        users = [
            User(
                email=f"{prefix}-{uuid.uuid4().hex[:10]}@example.com",
                full_name=f"Racer {index}",
                password_hash=hashed,
                role=role,
                is_active=True,
            )
            for index in range(count)
        ]
        db.add_all(users)
        db.commit()
        return [user.id for user in users]


def run_parallel(calls: list[Any]) -> list[Any]:
    barrier = Barrier(len(calls), timeout=30)

    def invoke(call: Any) -> Any:
        barrier.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(invoke, call) for call in calls]
        return [future.result(timeout=60) for future in futures]


def attempt_create(
    user_id: uuid.UUID,
    service_id: uuid.UUID,
    payload: BookingCreate,
    clock: FrozenClock,
    idempotency_key: str | None = None,
) -> tuple[str, Any]:
    try:
        with SessionLocal() as db:
            user = db.get(User, user_id)
            assert user is not None
            mutation = booking_service.create_booking(
                db,
                user,
                payload,
                idempotency_key=idempotency_key,
                clock=clock,
                settings=get_settings(),
            )
            return ("ok", str(mutation.booking.id), mutation.created, mutation.replayed)
    except AppError as exc:
        return ("error", exc.code, exc.status_code)


def test_capacity_one_with_twenty_concurrent_requests(
    clock: FrozenClock, service_factory: Any, user_factory: Any
) -> None:
    service = service_factory(capacity=1)
    user_ids = create_users(20)
    payload = BookingCreate.model_validate(booking_payload(service.id, start=DEFAULT_START))

    results = run_parallel(
        [lambda uid=uid: attempt_create(uid, service.id, payload, clock) for uid in user_ids]
    )
    successes = [item for item in results if item[0] == "ok"]
    failures = [item for item in results if item[0] == "error"]
    assert len(successes) == 1, results
    assert len(failures) == 19
    assert {item[1] for item in failures} == {"SLOT_UNAVAILABLE"}

    with SessionLocal() as db:
        count = db.scalar(
            select(func.count()).select_from(Booking).where(Booking.service_id == service.id)
        )
        assert count == 1


def test_capacity_three_with_ten_concurrent_requests(
    clock: FrozenClock, service_factory: Any
) -> None:
    service = service_factory(capacity=3)
    user_ids = create_users(10, prefix="capacity3")
    payload = BookingCreate.model_validate(booking_payload(service.id, start=DEFAULT_START))
    results = run_parallel(
        [lambda uid=uid: attempt_create(uid, service.id, payload, clock) for uid in user_ids]
    )
    successes = [item for item in results if item[0] == "ok"]
    assert len(successes) == 3, results
    assert {item[1] for item in results if item[0] == "error"} == {"SLOT_UNAVAILABLE"}

    with SessionLocal() as db:
        count = db.scalar(
            select(func.count()).select_from(Booking).where(Booking.service_id == service.id)
        )
        assert count == 3


def test_same_idempotency_key_from_ten_threads_creates_one_booking(
    clock: FrozenClock, service_factory: Any
) -> None:
    service = service_factory(capacity=1)
    user_id = create_users(1, prefix="idempotent")[0]
    payload = BookingCreate.model_validate(booking_payload(service.id, start=DEFAULT_START))
    results = run_parallel(
        [
            lambda: attempt_create(user_id, service.id, payload, clock, "same-key-00000001")
            for _ in range(10)
        ]
    )
    assert all(item[0] == "ok" for item in results), results
    created_count = sum(1 for item in results if item[2])
    replay_count = sum(1 for item in results if item[3])
    assert created_count == 1
    assert replay_count == 9

    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(Booking))
        assert count == 1
        references = set(db.scalars(select(Booking.reference)))
        assert len(references) == 1


def test_confirm_versus_cancel_is_serialised(clock: FrozenClock, service_factory: Any) -> None:
    service = service_factory(
        capacity=2,
        opening_time=time(0, 0),
        closing_time=time(23, 55),
        duration_minutes=5,
        slot_interval_minutes=5,
    )
    customer_id = create_users(1, prefix="cancel-race")[0]
    admin_id = create_users(1, role="ADMIN", prefix="cancel-admin")[0]
    start = (clock.now().astimezone(KATHMANDU) + timedelta(hours=2)).replace(
        second=0, microsecond=0
    )
    start = start.replace(minute=(start.minute // 5) * 5)
    payload = BookingCreate.model_validate(booking_payload(service.id, start=start.isoformat()))

    with SessionLocal() as db:
        customer = db.get(User, customer_id)
        assert customer is not None
        mutation = booking_service.create_booking(
            db, customer, payload, idempotency_key=None, clock=clock, settings=get_settings()
        )
        booking_id = mutation.booking.id

    def confirm() -> tuple[str, Any]:
        try:
            with SessionLocal() as db:
                admin = db.get(User, admin_id)
                assert admin is not None
                booking_service.admin_change_status(
                    db,
                    admin,
                    booking_id,
                    BookingStatus.CONFIRMED,
                    reason=None,
                    expected_version=None,
                    clock=clock,
                )
                return ("ok", "CONFIRMED")
        except AppError as exc:
            return ("error", exc.code)

    def cancel() -> tuple[str, Any]:
        try:
            with SessionLocal() as db:
                customer = db.get(User, customer_id)
                assert customer is not None
                booking_service.cancel_booking(
                    db,
                    customer,
                    booking_id,
                    "Changed plans",
                    clock=clock,
                    settings=get_settings(),
                )
                return ("ok", "CANCELLED")
        except AppError as exc:
            return ("error", exc.code)

    results = run_parallel([confirm, cancel])
    assert sum(1 for item in results if item[0] == "ok") == 1, results

    with SessionLocal() as db:
        stored = db.get(Booking, booking_id)
        assert stored is not None
        assert stored.status in {"CONFIRMED", "CANCELLED"}
        assert stored.version == 2


def test_reopen_versus_new_booking_never_double_books(
    clock: FrozenClock, service_factory: Any
) -> None:
    service = service_factory(capacity=1)
    original_customer_id = create_users(1, prefix="reopen-original")[0]
    new_customer_id = create_users(1, prefix="reopen-new")[0]
    admin_id = create_users(1, role="ADMIN", prefix="reopen-admin")[0]
    payload = BookingCreate.model_validate(booking_payload(service.id, start=DEFAULT_START))

    with SessionLocal() as db:
        customer = db.get(User, original_customer_id)
        assert customer is not None
        mutation = booking_service.create_booking(
            db, customer, payload, idempotency_key=None, clock=clock, settings=get_settings()
        )
        original_id = mutation.booking.id
        booking_service.cancel_booking(
            db, customer, original_id, "Cancel before race", clock=clock, settings=get_settings()
        )

    def reopen() -> tuple[str, Any]:
        try:
            with SessionLocal() as db:
                admin = db.get(User, admin_id)
                assert admin is not None
                booking_service.reopen_booking(
                    db, admin, original_id, "Give the customer their slot back", clock=clock
                )
                return ("ok", "REOPENED")
        except AppError as exc:
            return ("error", exc.code)

    def create_new() -> tuple[str, Any]:
        return attempt_create(new_customer_id, service.id, payload, clock)

    results = run_parallel([reopen, create_new])
    assert sum(1 for item in results if item[0] == "ok") == 1, results
    assert {item[1] for item in results if item[0] == "error"} == {"SLOT_UNAVAILABLE"}

    with SessionLocal() as db:
        active = db.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.service_id == service.id,
                Booking.status.in_(("PENDING", "CONFIRMED", "IN_PROGRESS")),
            )
        )
        assert active == 1
