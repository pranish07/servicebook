"""Service catalogue API contracts."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ServiceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200, examples=["Deep Home Cleaning"])
    description: str = Field(min_length=10, max_length=5000)
    category: str = Field(min_length=2, max_length=80, examples=["Home Cleaning"])
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2, examples=["2500.00"])
    duration_minutes: int = Field(ge=5, le=1440, examples=[120])
    slot_interval_minutes: int = Field(ge=5, le=1440, examples=[30])
    capacity: int = Field(ge=1, le=1000, examples=[2])
    opening_time: time = Field(examples=["09:00:00"])
    closing_time: time = Field(examples=["18:00:00"])
    available_weekdays: list[int] = Field(min_length=1, examples=[[1, 2, 3, 4, 5, 6]])
    is_active: bool = True

    @field_validator("name", "category")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("description")
    @classmethod
    def _strip_description(cls, value: str) -> str:
        return value.strip()

    @field_validator("available_weekdays")
    @classmethod
    def _weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("weekdays must be ISO values 1..7")
        return sorted(set(value))

    @model_validator(mode="after")
    def _hours_consistent(self) -> ServiceCreate:
        _assert_hours(self.opening_time, self.closing_time, self.duration_minutes)
        return self


class ServiceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=5000)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    slot_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    capacity: int | None = Field(default=None, ge=1, le=1000)
    opening_time: time | None = None
    closing_time: time | None = None
    available_weekdays: list[int] | None = Field(default=None, min_length=1)
    is_active: bool | None = None

    @field_validator("name", "category", "description")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("available_weekdays")
    @classmethod
    def _weekdays(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("weekdays must be ISO values 1..7")
        return sorted(set(value))


def _assert_hours(opening: time, closing: time, duration_minutes: int) -> None:
    opening_minutes = opening.hour * 60 + opening.minute
    closing_minutes = closing.hour * 60 + closing.minute
    if closing_minutes <= opening_minutes:
        raise ValueError("closing_time must be after opening_time")
    if duration_minutes > closing_minutes - opening_minutes:
        raise ValueError("duration_minutes does not fit between opening and closing")


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    category: str
    price: Decimal
    duration_minutes: int
    slot_interval_minutes: int
    capacity: int
    opening_time: time
    closing_time: time
    available_weekdays: list[int]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AvailabilitySlotOut(BaseModel):
    start: datetime
    end: datetime
    remaining: int
    available: bool
    reason: str | None


class AvailabilityOut(BaseModel):
    date: date
    timezone: str
    service_id: uuid.UUID
    duration_minutes: int
    slots: list[AvailabilitySlotOut]
