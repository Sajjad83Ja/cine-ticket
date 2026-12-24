from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """Error that maps to the contract Error envelope {error:{code,message,details}}."""

    def __init__(self, status: int, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or {}


def validation(message: str, field: str | None = None, **extra: Any) -> ApiError:
    details: dict[str, Any] = dict(extra)
    if field:
        details["field"] = field
    return ApiError(400, "VALIDATION_ERROR", message, details)


def not_found(message: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", message)


def unauthenticated() -> ApiError:
    return ApiError(401, "UNAUTHENTICATED", "Authentication required")
