"""Infrastructure adapters for SERVIQ Phase 01.0–01.1."""

from __future__ import annotations

from serviq.infrastructure.identity_adapters import (
    DevIdentityBundle,
    DevelopmentStaticAuthProvider,
    DevTokenCredential,
    DisabledFailClosedAuthProvider,
    InMemoryDevTokenRepository,
    InMemoryMembershipRepository,
    InMemoryOrganizationRepository,
    InMemoryUserRepository,
    hash_dev_token,
    load_dev_identity_bundle_from_file,
)
from serviq.infrastructure.migrations import SQLiteMigrationRunner
from serviq.infrastructure.runtime_lifecycle import RuntimeLifecycleManager
from serviq.infrastructure.security_stubs import (
    FileLockoutSentinelAdapter,
    IsolatedDependencyStub,
    build_isolated_dependency_ports,
)
from serviq.infrastructure.sqlite_db import SQLiteDatabaseAdapter, SQLiteTransactionManager

__all__ = [
    "DevIdentityBundle",
    "DevTokenCredential",
    "DevelopmentStaticAuthProvider",
    "DisabledFailClosedAuthProvider",
    "FileLockoutSentinelAdapter",
    "InMemoryDevTokenRepository",
    "InMemoryMembershipRepository",
    "InMemoryOrganizationRepository",
    "InMemoryUserRepository",
    "IsolatedDependencyStub",
    "RuntimeLifecycleManager",
    "SQLiteDatabaseAdapter",
    "SQLiteMigrationRunner",
    "SQLiteTransactionManager",
    "build_isolated_dependency_ports",
    "hash_dev_token",
    "load_dev_identity_bundle_from_file",
]
