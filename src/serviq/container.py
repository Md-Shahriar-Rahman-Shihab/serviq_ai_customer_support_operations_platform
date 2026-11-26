"""Composition root wiring application services and infrastructure adapters."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from serviq.application.auth_services import (
    AuthenticationService,
    AuthorizationService,
    TenantIsolationService,
)
from serviq.application.config import AppSettings
from serviq.application.logging_setup import configure_logging
from serviq.application.services import (
    HealthCheckService,
    MigrationService,
    SystemQueryService,
)
from serviq.domain.identity import AuthMode, OrganizationIdentity
from serviq.domain.ports import AuthenticationProviderPort
from serviq.infrastructure.identity_adapters import (
    DevIdentityBundle,
    DevelopmentStaticAuthProvider,
    DisabledFailClosedAuthProvider,
    InMemoryMembershipRepository,
    InMemoryOrganizationRepository,
    InMemoryUserRepository,
    load_dev_identity_bundle_from_file,
)
from serviq.infrastructure.migrations import SQLiteMigrationRunner
from serviq.infrastructure.runtime_lifecycle import RuntimeLifecycleManager
from serviq.infrastructure.security_stubs import (
    FileLockoutSentinelAdapter,
    build_isolated_dependency_ports,
)
from serviq.infrastructure.sqlite_db import SQLiteDatabaseAdapter, SQLiteTransactionManager


@dataclass(slots=True)
class AppContainer:
    """Explicit dependency container for SERVIQ runtime."""

    settings: AppSettings
    logger: logging.Logger
    db: SQLiteDatabaseAdapter
    tx_manager: SQLiteTransactionManager
    migration_runner: SQLiteMigrationRunner
    sentinel: FileLockoutSentinelAdapter
    lifecycle: RuntimeLifecycleManager
    health_service: HealthCheckService
    migration_service: MigrationService
    system_service: SystemQueryService
    auth_provider: AuthenticationProviderPort
    authentication_service: AuthenticationService
    tenant_isolation_service: TenantIsolationService
    authorization_service: AuthorizationService

    def close(self) -> None:
        """Close managed infrastructure resources safely."""
        self.lifecycle.shutdown(reason="container_close")


def _resolve_identity_components(
    settings: AppSettings,
    *,
    base_dir: Path | None,
    identity_bundle: DevIdentityBundle | None,
    auth_provider_override: AuthenticationProviderPort | None,
) -> tuple[
    InMemoryOrganizationRepository,
    InMemoryMembershipRepository,
    AuthenticationProviderPort,
]:
    default_org_repo = InMemoryOrganizationRepository(
        [
            OrganizationIdentity(
                org_id=settings.org_id,
                display_name=settings.org_id,
                is_active=True,
            )
        ]
    )

    if identity_bundle is not None:
        org_repo = identity_bundle.org_repo
        membership_repo = identity_bundle.membership_repo
        user_repo = identity_bundle.user_repo
        token_repo = identity_bundle.token_repo
    elif settings.auth_mode == AuthMode.DEVELOPMENT_STATIC_TOKENS:
        dev_path = settings.resolved_dev_identities_path(base_dir)
        if dev_path is not None:
            loaded = load_dev_identity_bundle_from_file(dev_path)
            org_repo = loaded.org_repo
            membership_repo = loaded.membership_repo
            user_repo = loaded.user_repo
            token_repo = loaded.token_repo
        else:
            org_repo = default_org_repo
            membership_repo = InMemoryMembershipRepository()
            user_repo = InMemoryUserRepository()
            token_repo = None
    else:
        org_repo = default_org_repo
        membership_repo = InMemoryMembershipRepository()
        user_repo = InMemoryUserRepository()
        token_repo = None

    if auth_provider_override is not None:
        return org_repo, membership_repo, auth_provider_override

    if settings.auth_mode == AuthMode.DEVELOPMENT_STATIC_TOKENS and token_repo is not None:
        provider: AuthenticationProviderPort = DevelopmentStaticAuthProvider(
            settings,
            user_repo=user_repo,
            membership_repo=membership_repo,
            token_repo=token_repo,
        )
    else:
        provider = DisabledFailClosedAuthProvider()
    return org_repo, membership_repo, provider


def build_container(
    settings: AppSettings,
    *,
    base_dir: Path | None = None,
    logger_name: str = "serviq",
    identity_bundle: DevIdentityBundle | None = None,
    auth_provider: AuthenticationProviderPort | None = None,
) -> AppContainer:
    """Wire concrete Hexagonal adapters into application services."""
    logger = configure_logging(settings.log_level, logger_name=logger_name)
    db_path = settings.resolved_db_path(base_dir)
    runtime_dir = settings.resolved_runtime_dir(base_dir)
    migrations_dir = settings.resolved_migrations_dir(base_dir)

    db = SQLiteDatabaseAdapter(db_path, timeout_ms=settings.db_timeout_ms)
    tx_manager = SQLiteTransactionManager(db)
    migration_runner = SQLiteMigrationRunner(db, tx_manager, migrations_dir)
    sentinel = FileLockoutSentinelAdapter(runtime_dir)
    isolated_ports = build_isolated_dependency_ports()

    lifecycle = RuntimeLifecycleManager(logger)
    lifecycle.register_shutdown_hook("sqlite_database", db.close)

    health_service = HealthCheckService(
        settings=settings,
        db=db,
        migration_runner=migration_runner,
        sentinel_port=sentinel,
        isolated_ports=isolated_ports,
    )
    migration_service = MigrationService(
        settings=settings,
        db=db,
        tx_manager=tx_manager,
        runner=migration_runner,
        logger=logger,
    )
    system_service = SystemQueryService(settings=settings)

    org_repo, membership_repo, resolved_provider = _resolve_identity_components(
        settings,
        base_dir=base_dir,
        identity_bundle=identity_bundle,
        auth_provider_override=auth_provider,
    )
    authentication_service = AuthenticationService(resolved_provider, logger)
    tenant_isolation_service = TenantIsolationService(
        settings=settings,
        org_repo=org_repo,
        membership_repo=membership_repo,
        logger=logger,
    )
    authorization_service = AuthorizationService(
        settings=settings,
        tenant_service=tenant_isolation_service,
        logger=logger,
    )

    return AppContainer(
        settings=settings,
        logger=logger,
        db=db,
        tx_manager=tx_manager,
        migration_runner=migration_runner,
        sentinel=sentinel,
        lifecycle=lifecycle,
        health_service=health_service,
        migration_service=migration_service,
        system_service=system_service,
        auth_provider=resolved_provider,
        authentication_service=authentication_service,
        tenant_isolation_service=tenant_isolation_service,
        authorization_service=authorization_service,
    )
