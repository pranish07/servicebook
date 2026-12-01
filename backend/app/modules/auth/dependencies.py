"""Authentication and role dependencies."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.dependencies import get_app_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.users.models import User, UserRole

_bearer = HTTPBearer(auto_error=False, description="JWT access token")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("TOKEN_MISSING", "An access token is required.")
    claims = decode_access_token(credentials.credentials, settings)
    user = db.get(User, claims.subject)
    if user is None:
        raise UnauthorizedError("TOKEN_INVALID", "The token subject no longer exists.")
    if not user.is_active:
        raise ForbiddenError("ACCOUNT_DISABLED", "This account has been disabled.")
    return user


def require_roles(*roles: UserRole) -> Callable[..., User]:
    allowed = frozenset(role.value for role in roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise ForbiddenError("FORBIDDEN", "Your role is not permitted to perform this action.")
        return user

    return dependency
