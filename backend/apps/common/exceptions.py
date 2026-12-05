"""Uniform API exception types and DRF exception handler."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiDomainError(Exception):
    """Structured domain exception converted cleanly to the standard error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap domain and DRF exceptions in the canonical error envelope."""
    if isinstance(exc, ApiDomainError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
            status=exc.status_code,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "API_ERROR"
    message = "Request failed."
    details: Any = {}

    if isinstance(exc, ValidationError):
        code = "VALIDATION_ERROR"
        message = "Invalid request payload."
        details = response.data
    elif isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        code = "AUTHENTICATION_FAILED"
        message = str(exc.detail)
    elif isinstance(exc, PermissionDenied):
        code = "PERMISSION_DENIED"
        message = str(exc.detail)
    elif isinstance(exc, NotFound):
        code = "NOT_FOUND"
        message = str(exc.detail)
    elif isinstance(exc, Throttled):
        code = "RATE_LIMITED"
        message = f"Rate limit exceeded. Retry in {exc.wait or 1}s."
        details = {"retry_after_seconds": exc.wait}
    elif isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
        details = {k: v for k, v in response.data.items() if k != "detail"}
    else:
        details = response.data

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
