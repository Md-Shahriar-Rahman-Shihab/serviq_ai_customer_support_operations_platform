"""Isolated Phase 01.0 security dependency stubs and ENOENT sentinel inspector."""

from __future__ import annotations

import errno
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from serviq.domain.enums import CheckState, LockoutSentinelState
from serviq.domain.errors import SecurityGateError
from serviq.domain.models import ComponentCheck, LockoutSentinelReport
from serviq.domain.ports import IsolatedDependencyPort

SENTINEL_FILENAME = "system_emergency_lockout.json"


def _parse_iso_utc(raw_value: Any) -> datetime | None:
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    normalized = raw_value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class FileLockoutSentinelAdapter:
    """Fail-closed inspector enforcing ENOENT-only safe absence for lockout sentinel."""

    def __init__(self, runtime_dir: Path, *, filename: str = SENTINEL_FILENAME) -> None:
        self._runtime_dir = runtime_dir
        self._filename = filename

    @property
    def sentinel_path(self) -> Path:
        """Full expected path to the emergency lockout sentinel file."""
        return self._runtime_dir / self._filename

    def inspect(self) -> LockoutSentinelReport:
        """Return safe_to_proceed=True strictly on FileNotFoundError (ENOENT)."""
        path = self.sentinel_path
        try:
            with path.open("r", encoding="utf-8") as handle:
                raw_content = handle.read(65536)
        except FileNotFoundError:
            return LockoutSentinelReport(
                state=LockoutSentinelState.ABSENT_ENOENT,
                safe_to_proceed=True,
                reason="EMERGENCY_SENTINEL_ABSENT_SAFE",
                sentinel_filename=self._filename,
            )
        except OSError as exc:
            err_code = "EMERGENCY_SENTINEL_UNREADABLE"
            if exc.errno == errno.ENOENT:  # pragma: no cover
                return LockoutSentinelReport(
                    state=LockoutSentinelState.ABSENT_ENOENT,
                    safe_to_proceed=True,
                    reason="EMERGENCY_SENTINEL_ABSENT_SAFE",
                    sentinel_filename=self._filename,
                )
            return LockoutSentinelReport(
                state=LockoutSentinelState.UNREADABLE_SENTINEL,
                safe_to_proceed=False,
                reason=err_code,
                sentinel_filename=self._filename,
            )

        try:
            payload = json.loads(raw_content)
        except (json.JSONDecodeError, ValueError):
            return LockoutSentinelReport(
                state=LockoutSentinelState.CORRUPT_SENTINEL,
                safe_to_proceed=False,
                reason="EMERGENCY_SENTINEL_CORRUPT",
                sentinel_filename=self._filename,
            )

        if not isinstance(payload, dict) or not isinstance(payload.get("active"), bool):
            return LockoutSentinelReport(
                state=LockoutSentinelState.CORRUPT_SENTINEL,
                safe_to_proceed=False,
                reason="EMERGENCY_SENTINEL_CORRUPT",
                sentinel_filename=self._filename,
            )

        if "expires_at_utc" in payload:
            expires_at = _parse_iso_utc(payload["expires_at_utc"])
            if expires_at is None:
                return LockoutSentinelReport(
                    state=LockoutSentinelState.CORRUPT_SENTINEL,
                    safe_to_proceed=False,
                    reason="EMERGENCY_SENTINEL_CORRUPT",
                    sentinel_filename=self._filename,
                )
            if expires_at <= datetime.now(timezone.utc):
                return LockoutSentinelReport(
                    state=LockoutSentinelState.STALE_SENTINEL,
                    safe_to_proceed=False,
                    reason="STALE_EMERGENCY_SENTINEL_PRESENT",
                    sentinel_filename=self._filename,
                )

        return LockoutSentinelReport(
            state=LockoutSentinelState.ACTIVE_LOCKOUT,
            safe_to_proceed=False,
            reason="EMERGENCY_LOCKOUT_ACTIVE",
            sentinel_filename=self._filename,
        )


class IsolatedDependencyStub:
    """Explicitly non-operational stub isolating unresolved security and AI dependencies."""

    def __init__(
        self,
        *,
        name: str,
        category: str,
        governance_ref: str,
        note: str,
    ) -> None:
        self._name = name
        self._category = category
        self._governance_ref = governance_ref
        self._note = note

    @property
    def name(self) -> str:
        """Canonical dependency name."""
        return self._name

    def probe(self) -> ComponentCheck:
        """Always report isolated non-operational state during Phase 01.0."""
        return ComponentCheck(
            name=self._name,
            category=self._category,
            healthy=False,
            operational=False,
            state=CheckState.UNINITIALIZED_NONPROD_STUB,
            reason="PHASE_01_0_ISOLATED_NON_OPERATIONAL",
            details={
                "governance_ref": self._governance_ref,
                "note": self._note,
            },
        )

    def require_operational(self) -> None:
        """Fail closed if any caller attempts to invoke unresolved capability."""
        raise SecurityGateError(
            f"Dependency '{self._name}' is isolated and non-operational in Phase 01.0 "
            f"({self._governance_ref}).",
            details={"dependency": self._name, "governance_ref": self._governance_ref},
        )


def build_isolated_dependency_ports() -> tuple[IsolatedDependencyPort, ...]:
    """Construct canonical non-operational stubs for unresolved Phase 00 dependencies."""
    return (
        IsolatedDependencyStub(
            name="worm_anchor",
            category="security_critical",
            governance_ref="IA-00.14-01 / IA-00.14-04 / ADR-006",
            note="External WORM object-lock anchoring is not implemented in Phase 01.0.",
        ),
        IsolatedDependencyStub(
            name="external_krl",
            category="security_critical",
            governance_ref="IA-00.14-05 / IA-08-03",
            note="External Key Revocation Ledger verification is isolated and inactive.",
        ),
        IsolatedDependencyStub(
            name="kms_key_provider",
            category="security_critical",
            governance_ref="IA-00.14-02 / IA-08-01",
            note="Production KMS/TPM envelope encryption is not enabled in Phase 01.0.",
        ),
        IsolatedDependencyStub(
            name="cryptographic_audit_chain",
            category="security_critical",
            governance_ref="IA-00.14-01 / OD-01",
            note="Hash-chained audit ledger and crypto-erasure deferred pending Phase 00/01.x.",
        ),
        IsolatedDependencyStub(
            name="llm_orchestrator",
            category="ai_runtime",
            governance_ref="ADR-003",
            note="LLM runtime provider deferred in Phase 01.0.",
        ),
        IsolatedDependencyStub(
            name="vector_rag_index",
            category="ai_runtime",
            governance_ref="ADR-004",
            note="Vector search and RAG pipeline deferred in Phase 01.0.",
        ),
    )
