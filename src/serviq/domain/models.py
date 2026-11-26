"""Pure domain models for SERVIQ Phase 01.0 (infrastructure-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from serviq.domain.enums import CheckState, HealthStatus, LockoutSentinelState


@dataclass(frozen=True, slots=True)
class MigrationRecord:
    """Represents a single applied SQL schema migration."""

    version: str
    name: str
    checksum_sha256: str
    applied_at_utc: str


@dataclass(frozen=True, slots=True)
class MigrationStatus:
    """Snapshot of applied vs pending migrations and integrity status."""

    applied: tuple[MigrationRecord, ...]
    pending: tuple[str, ...]
    integrity_ok: bool
    error_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ComponentCheck:
    """Health and operational readiness state for one subsystem or port."""

    name: str
    category: str
    healthy: bool
    operational: bool
    state: CheckState
    reason: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class LockoutSentinelReport:
    """Evaluation result for the emergency lockout sentinel file."""

    state: LockoutSentinelState
    safe_to_proceed: bool
    reason: str
    sentinel_filename: str


@dataclass(frozen=True, slots=True)
class ReadinessEvaluation:
    """Aggregated fail-closed readiness result for GET /health/ready."""

    status: HealthStatus
    is_ready: bool
    reason: str
    checks: tuple[ComponentCheck, ...]
    unresolved_governance_gates: tuple[str, ...]
    evaluated_at_utc: str


@dataclass(frozen=True, slots=True)
class FoundationMetadata:
    """Non-secret runtime and governance boundary descriptor."""

    service_name: str
    version: str
    phase: str
    environment: str
    org_id: str
    storage_adapter: str
    security_isolation_mode: str
    unresolved_adrs: tuple[str, ...]
    unresolved_audit_findings: tuple[str, ...]
