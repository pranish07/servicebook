"""Pydantic contracts for authentication and user administration."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.users.models import UserRole


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    email: EmailStr = Field(examples=["asha@example.com"])
    full_name: str = Field(min_length=2, max_length=200, examples=["Asha Sharma"])
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=10, max_length=128, examples=["StrongPass123"])

    @field_validator("full_name", "phone")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: str | None
    role: UserRole
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - protocol value, not a credential
    expires_in: int
    user: UserOut


class UserListParams(BaseModel):
    q: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    sort_by: str = "created_at"
    sort_order: str = "desc"
    page: int = 1
    page_size: int = 20
