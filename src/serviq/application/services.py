"""Application use-case services for health checks, system queries, and migrations."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Sequence

from serviq.application.config import (
    UNRESOLVED_ADRS,
    UNRESOLVED_PHASE00_FINDINGS,
    AppSettings,
)
from serviq.application.logging_setup import log_event
from serviq.domain.enums import CheckState, HealthStatus
from serviq.domain.errors import ServiqError
from serviq.domain.models import (
    ComponentCheck,
    FoundationMetadata,
    MigrationRecord,
    MigrationStatus,
    ReadinessEvaluation,
)
from serviq.domain.ports import (
    DatabasePort,
    IsolatedDependencyPort,
    LockoutSentinelPort,
    MigrationRunnerPort,
    TransactionManagerPort,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SystemQueryService:
    """Provides non-secret foundation metadata and configuration summaries."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def get_metadata(self) -> FoundationMetadata:
        """Return runtime identity and unresolved governance scope boundaries."""
        return FoundationMetadata(
            service_name=self._settings.app_name,
            version=self._settings.app_version,
            phase=self._settings.phase,
            environment=self._settings.environment.value,
            org_id=self._settings.org_id,
            storage_adapter="sqlite_profile_a_nonprod",
            security_isolation_mode=self._settings.security_profile.value,
            unresolved_adrs=UNRESOLVED_ADRS,
            unresolved_audit_findings=UNRESOLVED_PHASE00_FINDINGS,
        )

    def get_redacted_config_summary(self) -> dict[str, object]:
        """Return safe configuration metadata with zero secrets."""
        return self._settings.to_redacted_summary()


class MigrationService:
    """Coordinates schema migration status and idempotent forward execution."""

    def __init__(
        self,
        settings: AppSettings,
        db: DatabasePort,
        tx_manager: TransactionManagerPort,
        runner: MigrationRunnerPort,
        logger: logging.Logger,
    ) -> None:
        self._settings = settings
        self._db = db
        self._tx_manager = tx_manager
        self._runner = runner
        self._logger = logger

    def get_status(self) -> MigrationStatus:
        """Return live migration verification status."""
        self._runner.initialize()
        return self._runner.status()

    def apply_pending(self) -> tuple[MigrationRecord, ...]:
        """Apply pending SQL migrations and record bootstrap runtime state."""
        self._runner.initialize()
        applied = self._runner.apply_pending()
        now = _utc_now_iso()

        with self._tx_manager.transaction():
            self._db.execute(
                """
                INSERT INTO foundation_runtime_state (
                    id, service_name, phase, org_id,
                    security_isolation_mode, bootstrapped_at_utc, updated_at_utc
                )
                VALUES (1, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    service_name = excluded.service_name,
                    phase = excluded.phase,
                    org_id = excluded.org_id,
                    security_isolation_mode = excluded.security_isolation_mode,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (
                    self._settings.app_name,
                    self._settings.phase,
                    self._settings.org_id,
                    self._settings.security_profile.value,
                    now,
                    now,
                ),
            )
            self._db.execute(
                """
                INSERT INTO foundation_health_audit (
                    event_id, recorded_at_utc, event_type, status, details_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    f"mig-{now}-{len(applied)}",
                    now,
                    "MIGRATION_SYNC",
                    "APPLIED" if applied else "CURRENT",
                    json.dumps(
                        {
                            "newly_applied_versions": [rec.version for rec in applied],
                            "environment": self._settings.environment.value,
                        },
                        separators=(",", ":"),
                    ),
                ),
            )

        log_event(
            self._logger,
            logging.INFO,
            "Database migration synchronization completed.",
            event="migration_sync_completed",
            newly_applied_count=len(applied),
            newly_applied_versions=[rec.version for rec in applied],
        )
        return applied


class HealthCheckService:
    """Evaluates live liveness and strict fail-closed readiness (TTL=0ms)."""

    def __init__(
        self,
        settings: AppSettings,
        db: DatabasePort,
        migration_runner: MigrationRunnerPort,
        sentinel_port: LockoutSentinelPort,
        isolated_ports: Sequence[IsolatedDependencyPort],
    ) -> None:
        self._settings = settings
        self._db = db
        self._migration_runner = migration_runner
        self._sentinel_port = sentinel_port
        self._isolated_ports = tuple(isolated_ports)

    def liveness(self) -> dict[str, object]:
        """Return lightweight liveness status confirming process responsiveness."""
        return {
            "status": HealthStatus.ALIVE.value,
            "service": self._settings.app_name,
            "version": self._settings.app_version,
            "phase": self._settings.phase,
            "environment": self._settings.environment.value,
            "timestamp_utc": _utc_now_iso(),
        }

    def check_readiness(self) -> ReadinessEvaluation:
        """Evaluate every runtime and security dependency live; fail closed on any gap."""
        checks: list[ComponentCheck] = [
            self._probe_sentinel(),
            self._probe_database(),
            self._probe_migrations(),
            *(port.probe() for port in self._isolated_ports),
        ]

        failure_reason = self._select_primary_failure_reason(checks)
        is_ready = failure_reason is None
        status = HealthStatus.READY if is_ready else HealthStatus.NOT_READY
        return ReadinessEvaluation(
            status=status,
            is_ready=is_ready,
            reason=failure_reason or "ALL_DEPENDENCIES_OPERATIONAL",
            checks=tuple(checks),
            unresolved_governance_gates=UNRESOLVED_PHASE00_FINDINGS,
            evaluated_at_utc=_utc_now_iso(),
        )

    def _probe_sentinel(self) -> ComponentCheck:
        try:
            report = self._sentinel_port.inspect()
        except Exception as exc:  # pragma: no cover - defensive fail-closed guard
            return ComponentCheck(
                name="emergency_lockout_sentinel",
                category="safety",
                healthy=False,
                operational=False,
                state=CheckState.FAIL_CLOSED,
                reason="EMERGENCY_SENTINEL_UNREADABLE",
                details={"error": type(exc).__name__},
            )
        state = CheckState.ABSENT_SAFE if report.safe_to_proceed else CheckState.FAIL_CLOSED
        return ComponentCheck(
            name="emergency_lockout_sentinel",
            category="safety",
            healthy=report.safe_to_proceed,
            operational=report.safe_to_proceed,
            state=state,
            reason=report.reason,
            details={
                "sentinel_state": report.state.value,
                "sentinel_filename": report.sentinel_filename,
            },
        )

    def _probe_database(self) -> ComponentCheck:
        try:
            if not self._db.ping():
                return ComponentCheck(
                    name="database",
                    category="storage",
                    healthy=False,
                    operational=False,
                    state=CheckState.DOWN,
                    reason="DATABASE_UNAVAILABLE",
                )
            journal = self._db.journal_mode()
            return ComponentCheck(
                name="database",
                category="storage",
                healthy=True,
                operational=True,
                state=CheckState.UP,
                reason="DATABASE_CONNECTED",
                details={
                    "adapter": "sqlite_profile_a_nonprod",
                    "journal_mode": journal,
                },
            )
        except Exception as exc:
            return ComponentCheck(
                name="database",
                category="storage",
                healthy=False,
                operational=False,
                state=CheckState.DOWN,
                reason="DATABASE_UNAVAILABLE",
                details={"error": type(exc).__name__},
            )

    def _probe_migrations(self) -> ComponentCheck:
        try:
            mig_status = self._migration_runner.status()
        except ServiqError as exc:
            return ComponentCheck(
                name="migrations",
                category="storage",
                healthy=False,
                operational=False,
                state=CheckState.CORRUPT,
                reason=exc.code,
                details={"message": exc.message},
            )
        except Exception as exc:
            return ComponentCheck(
                name="migrations",
                category="storage",
                healthy=False,
                operational=False,
                state=CheckState.DOWN,
                reason="MIGRATION_CHECK_FAILED",
                details={"error": type(exc).__name__},
            )

        if not mig_status.integrity_ok:
            return ComponentCheck(
                name="migrations",
                category="storage",
                healthy=False,
                operational=False,
                state=CheckState.CORRUPT,
                reason=mig_status.error_reason or "MIGRATION_INTEGRITY_ERROR",
                details={"applied_count": len(mig_status.applied)},
            )
        if mig_status.pending:
            return ComponentCheck(
                name="migrations",
                category="storage",
                healthy=False,
                operational=False,
                state=CheckState.PENDING,
                reason="MIGRATIONS_PENDING",
                details={
                    "applied_count": len(mig_status.applied),
                    "pending": list(mig_status.pending),
                },
            )
        return ComponentCheck(
            name="migrations",
            category="storage",
            healthy=True,
            operational=True,
            state=CheckState.CURRENT,
            reason="MIGRATIONS_CURRENT",
            details={"applied_count": len(mig_status.applied)},
        )

    @staticmethod
    def _select_primary_failure_reason(checks: Sequence[ComponentCheck]) -> str | None:
        by_name = {check.name: check for check in checks}
        priority_order = ("emergency_lockout_sentinel", "database", "migrations")
        for key in priority_order:
            check = by_name.get(key)
            if check is not None and not check.operational:
                return check.reason

        for check in checks:
            if check.category == "security_critical" and not check.operational:
                return "SECURITY_DEPENDENCIES_UNINITIALIZED"

        for check in checks:
            if not check.operational:
                return check.reason
        return None
