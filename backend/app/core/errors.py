"""Typed application errors and the single error envelope.

Frontend clients branch on ``error.code``; messages are for humans and may change.
"""

from __future__ import annotations

from typing import Any

from fastapi import status

Details = dict[str, Any] | list[dict[str, Any]]


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Details | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}


class BadRequestError(AppError):
    def __init__(self, code: str, message: str, details: Details | None = None) -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, code, message, details)


class UnauthorizedError(AppError):
    def __init__(
        self,
        code: str,
        message: str,
        details: Details | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        merged = {"WWW-Authenticate": "Bearer", **(headers or {})}
        super().__init__(status.HTTP_401_UNAUTHORIZED, code, message, details, merged)


class ForbiddenError(AppError):
    def __init__(self, code: str, message: str, details: Details | None = None) -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, code, message, details)


class NotFoundError(AppError):
    def __init__(self, code: str = "NOT_FOUND", message: str = "Resource not found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, code, message)


class ConflictError(AppError):
    def __init__(self, code: str, message: str, details: Details | None = None) -> None:
        super().__init__(status.HTTP_409_CONFLICT, code, message, details)


class UnprocessableError(AppError):
    def __init__(self, code: str, message: str, details: Details | None = None) -> None:
        super().__init__(422, code, message, details)


class TooManyRequestsError(AppError):
    def __init__(self, retry_after: int) -> None:
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "RATE_LIMITED",
            "Too many requests. Try again later.",
            {"retry_after": retry_after},
            {"Retry-After": str(retry_after)},
        )


class AccountLockedError(AppError):
    def __init__(self, retry_after: int) -> None:
        super().__init__(
            status.HTTP_423_LOCKED,
            "ACCOUNT_LOCKED",
            "Account temporarily locked after repeated failed sign-in attempts.",
            {"retry_after": retry_after},
            {"Retry-After": str(retry_after)},
        )
