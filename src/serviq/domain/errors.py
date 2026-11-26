"""Domain exception hierarchy for SERVIQ Phase 01.0."""

from __future__ import annotations

from typing import Any


class ServiqError(Exception):
    """Base application error carrying a deterministic error code and HTTP status."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        http_status: int = 500,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.http_status = http_status
        self.details = details


class ConfigurationError(ServiqError):
    """Raised when required configuration is missing, invalid, or violates fail-closed bounds."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="CONFIGURATION_ERROR",
            http_status=500,
            details=details,
        )


class DatabaseError(ServiqError):
    """Raised on SQLite/storage connectivity or query execution failure."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="DATABASE_ERROR",
            http_status=503,
            details=details,
        )


class MigrationError(ServiqError):
    """Raised when schema migration state or execution fails."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "MIGRATION_ERROR",
        details: Any = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            http_status=503,
            details=details,
        )


class MigrationIntegrityError(MigrationError):
    """Raised when an applied migration checksum conflicts with disk or is missing."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="MIGRATION_INTEGRITY_ERROR",
            details=details,
        )


class ValidationError(ServiqError):
    """Raised when inbound request payloads or parameters fail schema validation."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="VALIDATION_ERROR",
            http_status=422,
            details=details,
        )


class NotFoundError(ServiqError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            http_status=404,
            details=details,
        )


class MethodNotAllowedError(ServiqError):
    """Raised when an HTTP method is disallowed on a known route."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="METHOD_NOT_ALLOWED",
            http_status=405,
            details=details,
        )


class SecurityGateError(ServiqError):
    """Raised when a fail-closed security or governance isolation gate refuses operation."""

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="SECURITY_GATE_CLOSED",
            http_status=503,
            details=details,
        )


class AuthenticationError(ServiqError):
    """Raised when request authentication is missing, invalid, malformed, or expired."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "UNAUTHENTICATED",
        details: Any = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            http_status=401,
            details=details,
        )


class AuthorizationError(ServiqError):
    """Raised when an authenticated principal is denied by RBAC or tenant isolation."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "FORBIDDEN",
        details: Any = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            http_status=403,
            details=details,
        )


class IdentityProviderUnavailableError(ServiqError):
    """Raised fail-closed when no operational identity provider is configured."""

    def __init__(
        self,
        message: str = "Authentication provider is not configured or unavailable.",
        *,
        details: Any = None,
    ) -> None:
        super().__init__(
            message,
            code="IDENTITY_PROVIDER_UNAVAILABLE",
            http_status=503,
            details=details,
        )
