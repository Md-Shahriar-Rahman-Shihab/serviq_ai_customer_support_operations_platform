"""Domain enumerations for SERVIQ Phase 01.0."""

from __future__ import annotations

from enum import StrEnum


class EnvironmentMode(StrEnum):
    """Permitted runtime environments during Phase 01.0."""

    DEVELOPMENT = "development"
    TEST = "test"


class LogLevel(StrEnum):
    """Supported structured logging verbosity levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class HealthStatus(StrEnum):
    """Canonical health/readiness probe statuses (FR-ADM-002)."""

    ALIVE = "ALIVE"
    READY = "READY"
    NOT_READY = "NOT_READY"


class CheckState(StrEnum):
    """Individual dependency or subsystem probe states."""

    UP = "UP"
    DOWN = "DOWN"
    CURRENT = "CURRENT"
    PENDING = "PENDING"
    CORRUPT = "CORRUPT"
    ABSENT_SAFE = "ABSENT_SAFE"
    LOCKOUT_ACTIVE = "LOCKOUT_ACTIVE"
    FAIL_CLOSED = "FAIL_CLOSED"
    UNINITIALIZED_NONPROD_STUB = "UNINITIALIZED_NONPROD_STUB"


class SecurityIsolationMode(StrEnum):
    """Isolation profile ensuring Phase 01.0 never impersonates production security."""

    ISOLATED_NONPROD_STUB = "isolated_nonprod_stub"


class LockoutSentinelState(StrEnum):
    """Fail-closed evaluation states for system_emergency_lockout.json."""

    ABSENT_ENOENT = "ABSENT_ENOENT"
    ACTIVE_LOCKOUT = "ACTIVE_LOCKOUT"
    STALE_SENTINEL = "STALE_SENTINEL"
    CORRUPT_SENTINEL = "CORRUPT_SENTINEL"
    UNREADABLE_SENTINEL = "UNREADABLE_SENTINEL"
