"""Hexagonal architecture ports for SERVIQ Phase 01.0."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any, Protocol, Sequence

from serviq.domain.identity import (
    AuthenticatedPrincipal,
    AuthenticationCredential,
    Membership,
    OrganizationIdentity,
    UserIdentity,
)
from serviq.domain.models import (
    ComponentCheck,
    LockoutSentinelReport,
    MigrationRecord,
    MigrationStatus,
)


class DatabasePort(Protocol):
    """Abstract storage connection interface isolating SQLite/Postgres adapters."""

    def ping(self) -> bool:
        """Verify live database connectivity."""

    def journal_mode(self) -> str:
        """Return active storage journal mode or equivalent durability indicator."""

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Execute a parameterized write/DDL statement and return affected rows."""

    def query_one(
        self, sql: str, params: Sequence[Any] = ()
    ) -> dict[str, Any] | None:
        """Execute a parameterized query returning zero or one row mapping."""

    def query_all(
        self, sql: str, params: Sequence[Any] = ()
    ) -> list[dict[str, Any]]:
        """Execute a parameterized query returning zero or more row mappings."""

    def close(self) -> None:
        """Close underlying storage connection cleanly."""


class TransactionManagerPort(Protocol):
    """Transactional unit-of-work port supporting atomic commit/rollback."""

    def transaction(self) -> AbstractContextManager[None]:
        """Enter an atomic database transaction block."""


class MigrationRunnerPort(Protocol):
    """Port for deterministic forward schema migration management."""

    def initialize(self) -> None:
        """Ensure internal migration tracking metadata exists."""

    def status(self) -> MigrationStatus:
        """Inspect applied, pending, and checksum-verified migration state."""

    def apply_pending(self) -> tuple[MigrationRecord, ...]:
        """Apply all pending migrations atomically and return newly applied records."""


class LockoutSentinelPort(Protocol):
    """Port inspecting the ENOENT-only emergency lockout sentinel."""

    def inspect(self) -> LockoutSentinelReport:
        """Evaluate sentinel state without mutating filesystem state."""


class IsolatedDependencyPort(Protocol):
    """Port representing unresolved security or AI external dependencies."""

    @property
    def name(self) -> str:
        """Canonical component name."""

    def probe(self) -> ComponentCheck:
        """Report fail-closed operational status without fabricating readiness."""

    def require_operational(self) -> None:
        """Raise fail-closed error when an unimplemented dependency is invoked."""


class UserRepositoryPort(Protocol):
    """Provider-neutral read repository for non-PII user identities."""

    def get_by_id(self, user_id: str) -> UserIdentity | None:
        """Look up user identity by canonical ID."""


class OrganizationRepositoryPort(Protocol):
    """Provider-neutral read repository for tenant organization identities."""

    def get_by_id(self, org_id: str) -> OrganizationIdentity | None:
        """Look up organization by canonical org_id."""


class MembershipRepositoryPort(Protocol):
    """Provider-neutral repository resolving user memberships and roles per tenant."""

    def get_membership(self, user_id: str, org_id: str) -> Membership | None:
        """Resolve membership for user within target organization."""

    def list_for_user(self, user_id: str) -> tuple[Membership, ...]:
        """List memberships assigned to user."""


class AuthenticationProviderPort(Protocol):
    """Abstract authentication backend isolating dev/test vs future IdP verification."""

    def is_configured(self) -> bool:
        """Return whether an authentication mechanism is active and usable."""

    def provider_name(self) -> str:
        """Return stable non-secret provider identifier."""

    def authenticate(self, credential: AuthenticationCredential) -> AuthenticatedPrincipal:
        """Validate credential strictly and return verified principal or raise AuthenticationError."""
