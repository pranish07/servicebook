"""Booking API contracts."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.bookings.state_machine import BookingStatus


class BookingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: uuid.UUID
    scheduled_start: datetime = Field(
        description="ISO-8601 timestamp with an explicit UTC offset",
        examples=["2026-12-10T10:00:00+05:45"],
    )
    contact_name: str = Field(min_length=2, max_length=200)
    contact_phone: str = Field(min_length=7, max_length=32, pattern=r"^[0-9+()\-\s]{7,32}$")
    service_address: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("contact_name", "contact_phone", "service_address", "notes")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class CancelBookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class StatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: BookingStatus
    reason: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)


class ReopenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=500)


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: str | None
    to_status: str
    action: str
    changed_by_id: uuid.UUID | None
    reason: str | None
    created_at: datetime


class CustomerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str


class ServiceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    status: str
    service_id: uuid.UUID
    service_name: str
    price: Decimal
    scheduled_start: datetime
    scheduled_end: datetime
    contact_name: str
    contact_phone: str
    service_address: str | None
    notes: str | None
    version: int
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime


class BookingDetailOut(BookingOut):
    history: list[HistoryOut] = Field(default_factory=list)
    customer: CustomerSummary | None = None


class AdminBookingOut(BookingOut):
    customer: CustomerSummary


class BookingSummaryOut(BaseModel):
    counts: dict[str, int]
    upcoming: list[BookingOut]


class DailyCount(BaseModel):
    date: str
    count: int


class TopService(BaseModel):
    service_id: uuid.UUID
    name: str
    bookings: int


class AdminStatsOut(BaseModel):
    counts_by_status: dict[str, int]
    today: int
    next_7_days: int
    completed_revenue_30d: Decimal
    bookings_per_day: list[DailyCount]
    top_services: list[TopService]
    timezone: str


def booking_out(booking: Any) -> BookingOut:
    return BookingOut(
        id=booking.id,
        reference=booking.reference,
        status=booking.status,
        service_id=booking.service_id,
        service_name=booking.service_name_snapshot,
        price=booking.price_snapshot,
        scheduled_start=booking.scheduled_start,
        scheduled_end=booking.scheduled_end,
        contact_name=booking.contact_name,
        contact_phone=booking.contact_phone,
        service_address=booking.service_address,
        notes=booking.notes,
        version=booking.version,
        cancelled_at=booking.cancelled_at,
        cancellation_reason=booking.cancellation_reason,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
    )
