"""Service catalogue table."""

from __future__ import annotations

from datetime import time
from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Service(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "duration_minutes >= 5 AND duration_minutes <= 1440", name="duration_range"
        ),
        CheckConstraint(
            "slot_interval_minutes >= 5 AND slot_interval_minutes <= 1440",
            name="slot_interval_range",
        ),
        CheckConstraint("capacity >= 1", name="capacity_positive"),
        CheckConstraint("closing_time > opening_time", name="hours_ordered"),
        CheckConstraint(
            "available_weekdays <@ ARRAY[1,2,3,4,5,6,7]::smallint[] "
            "AND array_length(available_weekdays, 1) > 0",
            name="weekdays_valid",
        ),
        Index("uq_services_name_lower", text("lower(name)"), unique=True),
        Index("ix_services_active_category", "is_active", "category"),
        Index("ix_services_price", "price"),
        Index(
            "ix_services_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
        Index(
            "ix_services_description_trgm",
            "description",
            postgresql_using="gin",
            postgresql_ops={"description": "gin_trgm_ops"},
        ),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    slot_interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    opening_time: Mapped[time] = mapped_column(nullable=False)
    closing_time: Mapped[time] = mapped_column(nullable=False)
    available_weekdays: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
