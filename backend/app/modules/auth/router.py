"""Auth endpoints. Parsing and cookie plumbing only; rules live in service.py."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.dependencies import client_ip, get_app_settings, get_rate_limiter
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.schemas import ERROR_RESPONSES
from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import AuthResult, RequestContext
from app.modules.users.models import User
from app.modules.users.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["Auth"], responses=ERROR_RESPONSES)

REFRESH_COOKIE = "sb_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def _context(request: Request) -> RequestContext:
    return RequestContext(
        ip_address=client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )


def _set_refresh_cookie(response: Response, result: AuthResult, settings: Settings) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=result.refresh_token,
        max_age=settings.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _token_response(result: AuthResult) -> TokenResponse:
    return TokenResponse(
        access_token=result.access.token,
        expires_in=result.access.expires_in,
        user=UserOut.model_validate(result.user),
    )


def require_browser_request(
    request: Request, settings: Annotated[Settings, Depends(get_app_settings)]
) -> None:
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise ForbiddenError(
            "FORBIDDEN", "The X-Requested-With: XMLHttpRequest header is required."
        )
    origin = request.headers.get("Origin")
    if origin and origin.rstrip("/") not in settings.cors_origins:
        raise ForbiddenError("FORBIDDEN", "The request origin is not allowed.")


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a customer account",
    description="Self-registration always creates a CUSTOMER. The role field is not accepted.",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> TokenResponse:
    limiter.check(f"register:{client_ip(request)}", limit=5, window_seconds=3600)
    result = service.register(db, payload, _context(request), clock, settings)
    _set_refresh_cookie(response, result, settings)
    response.headers["Location"] = "/api/v1/auth/me"
    return _token_response(result)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in",
    description="Returns a short-lived access token and sets the rotating refresh cookie.",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> TokenResponse:
    limiter.check(f"login:{client_ip(request)}", limit=10, window_seconds=60)
    result = service.login(db, payload, _context(request), clock, settings)
    _set_refresh_cookie(response, result, settings)
    return _token_response(result)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate the refresh token",
    description=(
        "Requires the HttpOnly sb_refresh cookie and X-Requested-With. Every use rotates "
        "the token; replaying a rotated token revokes the whole token family."
    ),
    dependencies=[Depends(require_browser_request)],
)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> TokenResponse:
    limiter.check(f"refresh:{client_ip(request)}", limit=30, window_seconds=60)
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if not raw_token:
        raise UnauthorizedError("TOKEN_MISSING", "Refresh cookie is missing.")
    result = service.refresh(db, raw_token, _context(request), clock, settings)
    _set_refresh_cookie(response, result, settings)
    return _token_response(result)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out",
    description="Revokes the presented refresh token and clears the cookie.",
    dependencies=[Depends(require_browser_request)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    service.logout(db, request.cookies.get(REFRESH_COOKIE), clock)
    response.delete_cookie(
        REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    response_model=UserOut,
    summary="Current user profile",
)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
