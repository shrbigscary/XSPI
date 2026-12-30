"""Unified API error model.

Every error response uses the same envelope:

    {"error": {"code": "GAME_NOT_FOUND", "message": "...", "details": {...}}}

No internal exceptions, stack traces, or secrets ever leak into responses.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class XSPIError(Exception):
    """Base class for all domain errors."""

    status_code: int = 400
    code: str = "XSPI_ERROR"
    message: str = "Request could not be processed."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.details = details or {}


def _jsonable(value: Any) -> Any:
    """Datetimes and other non-JSON types become strings; never leak repr."""
    return json.loads(json.dumps(value, default=str))


def error_response(
    status_code: int, code: str, message: str, details: Optional[Dict[str, Any]] = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": _jsonable(details or {}),
            }
        },
    )


# --- Common domain errors -------------------------------------------------


class AuthenticationError(XSPIError):
    status_code = 401
    code = "AUTHENTICATION_FAILED"
    message = "Authentication required or credentials invalid."


class PermissionDeniedError(XSPIError):
    status_code = 403
    code = "PERMISSION_DENIED"
    message = "You do not have permission to perform this action."


class NotFoundError(XSPIError):
    status_code = 404
    code = "NOT_FOUND"
    message = "Resource not found."

    def __init__(self, resource: str = "Resource") -> None:
        super().__init__(f"{resource} not found.", code="NOT_FOUND")


class ConflictError(XSPIError):
    status_code = 409
    code = "CONFLICT"
    message = "The request conflicts with existing state."


class ValidationFailedError(XSPIError):
    status_code = 422
    code = "VALIDATION_FAILED"
    message = "Request validation failed."


class RateLimitedError(XSPIError):
    status_code = 429
    code = "RATE_LIMITED"
    message = "Too many requests. Slow down."

    def __init__(self, message: str | None = None, *, retry_after: int = 60) -> None:
        super().__init__(message or self.message, code="RATE_LIMITED")
        self.retry_after = retry_after


class UsageLimitExceededError(XSPIError):
    status_code = 429
    code = "USAGE_LIMIT_EXCEEDED"
    message = "Monthly API request limit reached for your subscription plan."

    def __init__(self, *, limit: int, used: int, plan_code: str) -> None:
        super().__init__(
            "Monthly API request limit reached for your subscription plan.",
            code="USAGE_LIMIT_EXCEEDED",
            details={"limit": limit, "used": used, "plan": plan_code},
        )


class SubscriptionInactiveError(XSPIError):
    status_code = 402
    code = "SUBSCRIPTION_INACTIVE"
    message = "Your subscription is not active."

    def __init__(self, status: str) -> None:
        super().__init__(
            f"Your subscription is {status}. Contact the game studio or upgrade.",
            code="SUBSCRIPTION_INACTIVE",
            details={"subscription_status": status},
        )


class BanActiveError(XSPIError):
    status_code = 403
    code = "PLAYER_BANNED"
    message = "This player is banned."

    def __init__(
        self,
        *,
        ban_id: Optional[str] = None,
        ban_type: str = "",
        expires_at: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> None:
        details = {
            "ban_id": ban_id,
            "ban_type": ban_type,
            "expires_at": expires_at,
            "reason": reason,
        }
        super().__init__(
            "This player is banned from the game.",
            code="PLAYER_BANNED",
            details={k: v for k, v in details.items() if v is not None},
        )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(XSPIError)
    async def _xspi_error(_: Request, exc: XSPIError) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(
            422,
            "VALIDATION_FAILED",
            "Request validation failed.",
            {"fields": [
                {"loc": [str(p) for p in e.get("loc", [])],
                 "message": e.get("msg", "invalid value")}
                for e in exc.errors()
            ]},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {401: "AUTHENTICATION_FAILED", 403: "PERMISSION_DENIED",
                404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED",
                429: "RATE_LIMITED"}.get(exc.status_code, "HTTP_ERROR")
        return error_response(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, __: Exception) -> JSONResponse:
        # Deliberately generic: never leak internals to clients.
        return error_response(500, "INTERNAL_ERROR", "An internal error occurred.")
