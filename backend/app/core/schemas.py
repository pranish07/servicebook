"""Shared response schemas used only for OpenAPI documentation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str = "VALIDATION_ERROR"
    message: str = "Request validation failed."
    details: Any | None = None
    request_id: str = "8b6f1c6b-3f9c-4f4e-9f6a-2d4a6e1b7c11"


class ErrorEnvelope(BaseModel):
    error: ErrorBody


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorEnvelope, "description": "Authentication required or token invalid"},
    403: {"model": ErrorEnvelope, "description": "Authenticated but not permitted"},
    404: {"model": ErrorEnvelope, "description": "Resource not found"},
    409: {"model": ErrorEnvelope, "description": "Business rule conflict"},
    422: {"model": ErrorEnvelope, "description": "Validation or business-rule error"},
    429: {"model": ErrorEnvelope, "description": "Rate limit exceeded"},
    500: {"model": ErrorEnvelope, "description": "Unexpected server error"},
}
