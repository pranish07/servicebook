"""Authentication rules. No FastAPI imports: this is plain Python + SQLAlchemy."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.config import Settings
from app.core.errors import (
    AccountLockedError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.logging import get_logger
from app.core.security import (
    AccessToken,
    assert_password_policy,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_dummy_password,
    verify_password,
)
from app.modules.users import repository
from app.modules.users.models import RefreshToken, User, UserRole
from app.modules.users.schemas import LoginRequest, RegisterRequest

logger = get_logger(__name__)

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


@dataclass(frozen=True)
class RequestContext:
    ip_address: str | None
    user_agent: str | None


@dataclass(frozen=True)
class AuthResult:
    user: User
    access: AccessToken
    refresh_token: str
    refresh_token_id: uuid.UUID
    refresh_expires_at: datetime


def register(
    db: Session,
    payload: RegisterRequest,
    context: RequestContext,
    clock: Clock,
    settings: Settings,
) -> AuthResult:
    assert_password_policy(payload.password, payload.email)
    if repository.get_by_email(db, payload.email) is not None:
        raise ConflictError(
            "EMAIL_ALREADY_REGISTERED", "An account with this email already exists."
        )

    user = User(
        email=str(payload.email).lower(),
        full_name=payload.full_name,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=UserRole.CUSTOMER.value,
        is_active=True,
    )
    try:
        repository.add_user(db, user)
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "EMAIL_ALREADY_REGISTERED", "An account with this email already exists."
        ) from exc
    result = _issue_tokens(db, user, context, clock, settings, family_id=None)
    db.commit()
    logger.info("auth_register", extra={"user_id": str(user.id)})
    return result


def login(
    db: Session,
    payload: LoginRequest,
    context: RequestContext,
    clock: Clock,
    settings: Settings,
) -> AuthResult:
    now = clock.now()
    user = repository.get_by_email(db, payload.email, for_update=True)

    if user is None:
        verify_dummy_password(payload.password)
        logger.info("auth_login_failed", extra={"reason": "unknown_email"})
        raise UnauthorizedError("INVALID_CREDENTIALS", "Email or password is incorrect.")

    if user.locked_until is not None and user.locked_until > now:
        retry_after = max(1, int((user.locked_until - now).total_seconds()))
        logger.info("auth_login_locked", extra={"user_id": str(user.id)})
        raise AccountLockedError(retry_after=retry_after)
    if user.locked_until is not None and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_attempts = 0

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.failed_login_attempts = 0
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            db.commit()
            logger.info("auth_account_locked", extra={"user_id": str(user.id)})
            raise AccountLockedError(retry_after=LOCK_MINUTES * 60)
        db.commit()
        logger.info("auth_login_failed", extra={"user_id": str(user.id)})
        raise UnauthorizedError("INVALID_CREDENTIALS", "Email or password is incorrect.")

    if not user.is_active:
        db.commit()
        logger.info("auth_login_disabled", extra={"user_id": str(user.id)})
        raise ForbiddenError("ACCOUNT_DISABLED", "This account has been disabled.")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    result = _issue_tokens(db, user, context, clock, settings, family_id=None)
    db.commit()
    logger.info("auth_login_success", extra={"user_id": str(user.id)})
    return result


def refresh(
    db: Session,
    raw_token: str,
    context: RequestContext,
    clock: Clock,
    settings: Settings,
) -> AuthResult:
    now = clock.now()
    token_hash = hash_refresh_token(raw_token)
    stored = repository.get_refresh_token_for_update(db, token_hash)
    if stored is None:
        raise UnauthorizedError("TOKEN_INVALID", "Refresh token is invalid.")

    if stored.revoked_at is not None:
        repository.revoke_family(db, stored.family_id, now)
        db.commit()
        logger.warning(
            "auth_refresh_reuse_detected",
            extra={"user_id": str(stored.user_id), "family_id": str(stored.family_id)},
        )
        raise UnauthorizedError(
            "TOKEN_INVALID",
            "Refresh token reuse detected; the session family has been revoked.",
            {"reason": "REUSE_DETECTED"},
        )

    if stored.expires_at <= now:
        raise UnauthorizedError("TOKEN_EXPIRED", "Refresh token has expired.")

    user = repository.get_by_id(db, stored.user_id)
    if user is None:
        raise UnauthorizedError("TOKEN_INVALID", "Refresh token user no longer exists.")
    if not user.is_active:
        raise ForbiddenError("ACCOUNT_DISABLED", "This account has been disabled.")

    stored.revoked_at = now
    result = _issue_tokens(db, user, context, clock, settings, family_id=stored.family_id)
    stored.replaced_by_id = result.refresh_token_id
    db.commit()
    logger.info("auth_refresh_rotated", extra={"user_id": str(user.id)})
    return result


def logout(db: Session, raw_token: str | None, clock: Clock) -> None:
    if not raw_token:
        return
    stored = repository.get_refresh_token(db, hash_refresh_token(raw_token))
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = clock.now()
        db.commit()
        logger.info("auth_logout", extra={"user_id": str(stored.user_id)})


def _issue_tokens(
    db: Session,
    user: User,
    context: RequestContext,
    clock: Clock,
    settings: Settings,
    *,
    family_id: uuid.UUID | None,
) -> AuthResult:
    now = clock.now()
    access = create_access_token(user.id, user.role, settings, now=now)
    raw_refresh = generate_refresh_token()
    expires_at = now + timedelta(days=settings.refresh_token_ttl_days)
    stored = RefreshToken(
        user_id=user.id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=expires_at,
        user_agent=(context.user_agent or "")[:512] or None,
        ip_address=context.ip_address,
    )
    repository.add_refresh_token(db, stored)
    return AuthResult(
        user=user,
        access=access,
        refresh_token=raw_refresh,
        refresh_token_id=stored.id,
        refresh_expires_at=expires_at,
    )
