"""Typed error hierarchy for MT5 Manager Gateway."""

from __future__ import annotations

from typing import Any


class GatewayError(Exception):
    """Base error mapped consistently across REST, WebSocket, and MCP."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
        mt5_retcode: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}
        self.mt5_retcode = mt5_retcode


class ValidationError(GatewayError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class AuthenticationError(GatewayError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class AuthorizationError(GatewayError):
    status_code = 403
    error_code = "FORBIDDEN_SCOPE"


class LicenseError(GatewayError):
    status_code = 403
    error_code = "LICENSE_INVALID"


class RateLimitError(GatewayError):
    status_code = 429
    error_code = "RATE_LIMITED"


class NotFoundError(GatewayError):
    status_code = 404
    error_code = "NOT_FOUND"


class ReadOnlyViolationError(GatewayError):
    status_code = 403
    error_code = "READ_ONLY_MODE"


class ServerUnavailableError(GatewayError):
    status_code = 503
    error_code = "SERVER_UNAVAILABLE"


class MT5SDKError(GatewayError):
    status_code = 502
    error_code = "MT5_SDK_ERROR"


class StorageCorruptionError(GatewayError):
    status_code = 500
    error_code = "STORAGE_CORRUPTION"
