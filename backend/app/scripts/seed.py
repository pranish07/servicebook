"""Idempotent demo seed: users, eight services and sample bookings.

Safe to run repeatedly. Bookings are only created when the demo customer has
none, so rerunning does not duplicate demo data.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password, verify_password
from app.db.session import SessionLocal
from app.modules.bookings.models import Booking, BookingStatusHistory
from app.modules.bookings.reference import generate_reference
from app.modules.bookings.state_machine import BookingStatus, HistoryAction
from app.modules.notifications.models import EmailStatus, Notification, NotificationType
from app.modules.services.models import Service
from app.modules.users.models import User, UserRole

logger = get_logger(__name__)

SERVICES: list[dict[str, object]] = [
    {
        "name": "Deep Home Cleaning",
        "description": "Full-room deep cleaning for apartments and small houses, including kitchen and bathrooms.",
        "category": "Home Cleaning",
        "price": Decimal("3500.00"),
        "duration_minutes": 180,
        "slot_interval_minutes": 60,
        "capacity": 2,
        "opening_time": time(8, 0),
        "closing_time": time(18, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6],
    },
    {
        "name": "Plumbing Repair Visit",
        "description": "Leak fixes, tap replacement and drain checks by a licensed plumber.",
        "category": "Plumbing",
        "price": Decimal("1200.00"),
        "duration_minutes": 60,
        "slot_interval_minutes": 30,
        "capacity": 3,
        "opening_time": time(7, 0),
        "closing_time": time(19, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6, 7],
    },
    {
        "name": "Electrical Wiring Check",
        "description": "Safety inspection of wiring, switches and distribution boards with a written report.",
        "category": "Electrical",
        "price": Decimal("1800.00"),
        "duration_minutes": 90,
        "slot_interval_minutes": 30,
        "capacity": 2,
        "opening_time": time(9, 0),
        "closing_time": time(18, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6],
    },
    {
        "name": "AC Service and Cleaning",
        "description": "Split AC servicing with filter cleaning, coil wash and performance check.",
        "category": "AC Servicing",
        "price": Decimal("4500.00"),
        "duration_minutes": 120,
        "slot_interval_minutes": 60,
        "capacity": 2,
        "opening_time": time(8, 0),
        "closing_time": time(17, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6, 7],
    },
    {
        "name": "Salon at Home - Haircut",
        "description": "Professional haircut and styling at home with sanitised tools.",
        "category": "Salon at Home",
        "price": Decimal("1500.00"),
        "duration_minutes": 60,
        "slot_interval_minutes": 30,
        "capacity": 4,
        "opening_time": time(9, 0),
        "closing_time": time(20, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6, 7],
    },
    {
        "name": "Sofa and Carpet Shampoo",
        "description": "Deep shampoo of sofas and carpets using low-moisture equipment.",
        "category": "Home Cleaning",
        "price": Decimal("2800.00"),
        "duration_minutes": 120,
        "slot_interval_minutes": 60,
        "capacity": 1,
        "opening_time": time(9, 0),
        "closing_time": time(17, 0),
        "available_weekdays": [2, 3, 4, 5, 6],
    },
    {
        "name": "Pest Control Treatment",
        "description": "Odourless pest control for cockroaches, ants and mosquitoes with a 30-day warranty.",
        "category": "Pest Control",
        "price": Decimal("6000.00"),
        "duration_minutes": 180,
        "slot_interval_minutes": 60,
        "capacity": 1,
        "opening_time": time(8, 0),
        "closing_time": time(16, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6],
    },
    {
        "name": "Refrigerator Repair",
        "description": "Diagnosis and repair for cooling faults, leaks and compressor issues.",
        "category": "Appliance Repair",
        "price": Decimal("2200.00"),
        "duration_minutes": 90,
        "slot_interval_minutes": 45,
        "capacity": 2,
        "opening_time": time(9, 0),
        "closing_time": time(18, 0),
        "available_weekdays": [1, 2, 3, 4, 5, 6],
    },
]


def seed() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    clock = SystemClock()
    now = clock.now()
    tz = ZoneInfo(settings.business_timezone)
    with SessionLocal() as db:
        admin = _ensure_user(
            db,
            email=settings.seed_admin_email.lower(),
            full_name="ServiceBook Admin",
            password=settings.seed_admin_password,
            role=UserRole.ADMIN,
        )
        customer = _ensure_user(
            db,
            email=settings.seed_customer_email.lower(),
            full_name="Aarati Shrestha",
            password=settings.seed_customer_password,
            role=UserRole.CUSTOMER,
        )
        services = _ensure_services(db)
        _ensure_bookings(db, customer, admin, services, now, tz)
        db.commit()
    logger.info(
        "seed_complete",
        extra={
            "admin": settings.seed_admin_email,
            "customer": settings.seed_customer_email,
            "services": len(SERVICES),
        },
    )


def _ensure_user(db: Session, *, email: str, full_name: str, password: str, role: UserRole) -> User:
    existing = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if existing is not None:
        # Keep the demo credentials in sync with the configured seed values so a
        # password change takes effect on the next deploy without wiping data.
        if not verify_password(password, existing.password_hash):
            existing.password_hash = hash_password(password)
            db.add(existing)
        return existing
    user = User(
        email=email,
        full_name=full_name,
        phone=None,
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _ensure_services(db: Session) -> dict[str, Service]:
    result: dict[str, Service] = {}
    for payload in SERVICES:
        name = str(payload["name"])
        existing = db.scalar(select(Service).where(func.lower(Service.name) == name.lower()))
        if existing is None:
            service = Service(**payload, is_active=True)
            db.add(service)
            db.flush()
            result[name] = service
        else:
            result[name] = existing
    return result


def _ensure_bookings(
    db: Session,
    customer: User,
    admin: User,
    services: dict[str, Service],
    now: datetime,
    tz: ZoneInfo,
) -> None:
    existing = db.scalar(
        select(func.count()).select_from(Booking).where(Booking.customer_id == customer.id)
    )
    if existing:
        return

    plans: list[tuple[str, str, int, str | None]] = [
        ("Deep Home Cleaning", BookingStatus.PENDING.value, 2, None),
        ("AC Service and Cleaning", BookingStatus.CONFIRMED.value, 3, None),
        ("Electrical Wiring Check", BookingStatus.IN_PROGRESS.value, -1, None),
        ("Plumbing Repair Visit", BookingStatus.COMPLETED.value, -4, None),
        ("Salon at Home - Haircut", BookingStatus.CANCELLED.value, 5, "Schedule changed"),
    ]
    for name, status, day_offset, reason in plans:
        service = services[name]
        local_start = _slot_for_day(
            service, now.astimezone(tz).date() + timedelta(days=day_offset), tz
        )
        booking = Booking(
            reference=_reference(db),
            customer_id=customer.id,
            service_id=service.id,
            status=status,
            scheduled_start=local_start.astimezone(UTC),
            scheduled_end=local_start.astimezone(UTC) + timedelta(minutes=service.duration_minutes),
            service_name_snapshot=service.name,
            price_snapshot=service.price,
            contact_name=customer.full_name,
            contact_phone="+9779800000000",
            service_address="Lakeside, Pokhara",
            notes="Seeded demo booking.",
            version=1,
        )
        if status == BookingStatus.CANCELLED.value:
            booking.cancelled_at = now - timedelta(hours=2)
            booking.cancelled_by_id = customer.id
            booking.cancellation_reason = reason
        db.add(booking)
        db.flush()
        _add_history(db, booking, status, admin, customer, now, reason)
        if status in {BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value}:
            db.add(
                Notification(
                    user_id=admin.id,
                    booking_id=booking.id,
                    type=NotificationType.BOOKING_CREATED.value,
                    title="New booking request",
                    body=f"{customer.full_name} booked {service.name}.",
                    data={"reference": booking.reference, "status": status},
                    email_status=EmailStatus.SKIPPED.value,
                )
            )
    db.add(
        Notification(
            user_id=customer.id,
            booking_id=None,
            type=NotificationType.BOOKING_STATUS_CHANGED.value,
            title="Welcome to ServiceBook",
            body="Your demo account is ready. Browse services and make a booking.",
            data={},
            email_status=EmailStatus.SKIPPED.value,
        )
    )


def _add_history(
    db: Session,
    booking: Booking,
    status: str,
    admin: User,
    customer: User,
    now: datetime,
    reason: str | None,
) -> None:
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=None,
            to_status=BookingStatus.PENDING.value,
            action=HistoryAction.CREATED.value,
            changed_by_id=customer.id,
            reason=None,
        )
    )
    path = {
        BookingStatus.CONFIRMED.value: [BookingStatus.CONFIRMED.value],
        BookingStatus.IN_PROGRESS.value: [
            BookingStatus.CONFIRMED.value,
            BookingStatus.IN_PROGRESS.value,
        ],
        BookingStatus.COMPLETED.value: [
            BookingStatus.CONFIRMED.value,
            BookingStatus.IN_PROGRESS.value,
            BookingStatus.COMPLETED.value,
        ],
    }.get(status, [])
    previous = BookingStatus.PENDING.value
    for target in path:
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=previous,
                to_status=target,
                action=HistoryAction.TRANSITION.value,
                changed_by_id=admin.id,
                reason=None,
            )
        )
        previous = target
    if status == BookingStatus.CANCELLED.value:
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=BookingStatus.PENDING.value,
                to_status=BookingStatus.CANCELLED.value,
                action=HistoryAction.CANCELLED_BY_CUSTOMER.value,
                changed_by_id=customer.id,
                reason=reason,
            )
        )


def _slot_for_day(service: Service, day: date, tz: ZoneInfo) -> datetime:
    allowed = service.available_weekdays
    candidate = day
    for _ in range(14):
        if candidate.isoweekday() in allowed:
            break
        candidate += timedelta(days=1)
    start = datetime.combine(candidate, service.opening_time, tzinfo=tz) + timedelta(
        minutes=service.slot_interval_minutes * 2
    )
    return start


def _reference(db: Session) -> str:
    for _ in range(10):
        reference = generate_reference()
        if db.scalar(select(Booking.id).where(Booking.reference == reference)) is None:
            return reference
    raise RuntimeError("could not allocate a seed booking reference")


def main() -> None:
    seed()


if __name__ == "__main__":
    main()
