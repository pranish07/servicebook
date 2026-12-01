"""Password, token and refresh-token primitives.

Access tokens are short-lived HS256 JWTs. Refresh tokens are opaque 256-bit
values; only their SHA-256 digest is stored.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError, UnprocessableError

_password_hash = PasswordHash.recommended()
_PASSWORD_LETTER = re.compile(r"[A-Za-z]")
_PASSWORD_DIGIT = re.compile(r"\d")

JWT_ALGORITHM = "HS256"
JWT_LEEWAY_SECONDS = 10


@dataclass(frozen=True)
class AccessToken:
    token: str
    expires_in: int
    expires_at: datetime
    jti: str


@dataclass(frozen=True)
class TokenClaims:
    subject: uuid.UUID
    role: str
    jti: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:
        return False


@lru_cache
def _dummy_hash() -> str:
    return hash_password("dummy-password-that-is-never-valid-1")


def verify_dummy_password(password: str) -> None:
    """Spend the same argon2 time for unknown emails to avoid a timing oracle."""
    verify_password(password, _dummy_hash())


def password_policy_errors(password: str, email: str) -> list[str]:
    errors: list[str] = []
    if len(password) < 10:
        errors.append("Password must be at least 10 characters.")
    if len(password) > 128:
        errors.append("Password must be at most 128 characters.")
    if not _PASSWORD_LETTER.search(password):
        errors.append("Password must contain a letter.")
    if not _PASSWORD_DIGIT.search(password):
        errors.append("Password must contain a digit.")
    if password.casefold() == email.casefold():
        errors.append("Password must not equal the email address.")
    return errors


def assert_password_policy(password: str, email: str) -> None:
    errors = password_policy_errors(password, email)
    if errors:
        raise UnprocessableError(
            "VALIDATION_ERROR",
            "Password does not meet the policy.",
            [{"field": "password", "message": message} for message in errors],
        )


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> AccessToken:
    settings = settings or get_settings()
    issued_at = (now or datetime.now(UTC)).astimezone(UTC)
    expires_at = issued_at + timedelta(minutes=settings.access_token_ttl_minutes)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": jti,
        "type": "access",
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)
    return AccessToken(
        token=token,
        expires_in=settings.access_token_ttl_seconds,
        expires_at=expires_at,
        jti=jti,
    )


def decode_access_token(token: str, settings: Settings | None = None) -> TokenClaims:
    settings = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[JWT_ALGORITHM],
            leeway=JWT_LEEWAY_SECONDS,
            options={"require": ["sub", "role", "iat", "exp", "jti", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("TOKEN_EXPIRED", "Access token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("TOKEN_INVALID", "Access token is invalid.") from exc
    if payload.get("type") != "access":
        raise UnauthorizedError("TOKEN_INVALID", "Token type is not access.")
    try:
        subject = uuid.UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("TOKEN_INVALID", "Access token subject is invalid.") from exc
    role = payload.get("role")
    if not isinstance(role, str):
        raise UnauthorizedError("TOKEN_INVALID", "Access token role is invalid.")
    return TokenClaims(
        subject=subject,
        role=role,
        jti=str(payload["jti"]),
        expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
    )


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_type(token: str) -> Literal["access", "unknown"]:
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
    except jwt.InvalidTokenError:
        return "unknown"
    return "access" if payload.get("type") == "access" else "unknown"
