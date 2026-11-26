"""Unit tests for Phase 01.1 identity domain, RBAC policy, log redaction, and dev auth guard."""

from __future__ import annotations

import io
import logging
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from serviq.application.auth_services import (
    AuthenticationService,
    AuthorizationService,
    TenantIsolationService,
)
from serviq.application.config import AppSettings, load_settings
from serviq.application.logging_setup import configure_logging, log_event
from serviq.domain.enums import EnvironmentMode, LogLevel, SecurityIsolationMode
from serviq.domain.errors import (
    AuthenticationError,
    AuthorizationError,
    ConfigurationError,
    IdentityProviderUnavailableError,
    SecurityGateError,
)
from serviq.domain.identity import (
    AuthenticatedPrincipal,
    AuthenticationCredential,
    AuthMode,
    Membership,
    OrganizationIdentity,
    Permission,
    Role,
    UserIdentity,
    permissions_for_roles,
)
from serviq.infrastructure.identity_adapters import (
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


class TestIdentityAndRbacDomain(unittest.TestCase):
    """Test pure identity models, deny-by-default authorization, log redaction, and guards."""

    @staticmethod
    def _test_settings(**overrides: str) -> AppSettings:
        env = {
            "SERVIQ_ENV": "test",
            "SERVIQ_ORG_ID": "acme-org",
            "SERVIQ_DB_PATH": ":memory:",
            "SERVIQ_AUTH_MODE": "development_static_tokens",
        }
        env.update(overrides)
        return load_settings(env_mapping=env)

    def test_role_permissions_matrix_and_deny_by_default(self) -> None:
        self.assertEqual(permissions_for_roles(frozenset()), frozenset())

        agent_perms = permissions_for_roles(frozenset({Role.SUPPORT_AGENT}))
        self.assertIn(Permission.TICKET_REVIEW, agent_perms)
        self.assertNotIn(Permission.ADMIN_SECURITY_READ, agent_perms)
        self.assertNotIn(Permission.KB_MANAGE, agent_perms)

        cust_perms = permissions_for_roles(frozenset({Role.CUSTOMER_API}))
        self.assertIn(Permission.TICKET_CREATE, cust_perms)
        self.assertNotIn(Permission.TICKET_REVIEW, cust_perms)
        self.assertNotIn(Permission.KB_MANAGE, cust_perms)

        admin_perms = permissions_for_roles(frozenset({Role.ADMIN}))
        self.assertIn(Permission.ADMIN_SECURITY_READ, admin_perms)
        self.assertIn(Permission.KB_MANAGE, admin_perms)

    def test_disabled_fail_closed_provider_rejects_requests(self) -> None:
        settings = self._test_settings(SERVIQ_AUTH_MODE="disabled_fail_closed")
        log_buf = io.StringIO()
        logger = configure_logging(LogLevel.INFO, stream=log_buf, logger_name="serviq.unit.disabled")
        provider = DisabledFailClosedAuthProvider()
        auth_service = AuthenticationService(provider, logger)

        self.assertFalse(provider.is_configured())
        with self.assertRaises(IdentityProviderUnavailableError):
            provider.authenticate(AuthenticationCredential("Bearer", "secret-val"))
        with self.assertRaises(AuthenticationError) as unauth_ctx:
            auth_service.authenticate_request(None)
        self.assertEqual(unauth_ctx.exception.code, "UNAUTHENTICATED")

        with self.assertRaises(IdentityProviderUnavailableError) as unavail_ctx:
            auth_service.authenticate_request("Bearer secret-tok-123")
        self.assertEqual(unavail_ctx.exception.http_status, 503)
        self.assertEqual(settings.auth_mode, AuthMode.DISABLED_FAIL_CLOSED)

    def test_dev_auth_cannot_be_enabled_in_production_mode(self) -> None:
        with self.assertRaises(ConfigurationError):
            load_settings(
                env_mapping={
                    "SERVIQ_ENV": "production",
                    "SERVIQ_ORG_ID": "acme-org",
                    "SERVIQ_DB_PATH": "./p.db",
                    "SERVIQ_AUTH_MODE": "development_static_tokens",
                }
            )

        # Even bypassing load_settings, constructing AppSettings directly for production fails.
        with self.assertRaises(ValueError):
            AppSettings(
                environment="production",  # type: ignore[arg-type]
                org_id="acme-org",
                db_path="./dev.db",
                security_profile=SecurityIsolationMode.ISOLATED_NONPROD_STUB,
                auth_mode=AuthMode.DEVELOPMENT_STATIC_TOKENS,
            )

        # Runtime guard inside DevelopmentStaticAuthProvider when mode forced after settings creation.
        bad_mode_settings = self._test_settings(SERVIQ_AUTH_MODE="disabled_fail_closed")
        with self.assertRaises(SecurityGateError):
            DevelopmentStaticAuthProvider(
                bad_mode_settings,
                user_repo=InMemoryUserRepository(),
                membership_repo=InMemoryMembershipRepository(),
                token_repo=InMemoryDevTokenRepository(),
            )

    def test_dev_provider_handles_valid_expired_revoked_and_inactive_users(self) -> None:
        settings = self._test_settings()
        fixed_now = datetime(2026, 11, 26, 12, 0, 0, tzinfo=timezone.utc)
        user_repo = InMemoryUserRepository(
            [
                UserIdentity("usr-1", "alice", "Alice", is_active=True),
                UserIdentity("usr-inactive", "bob", "Bob", is_active=False),
            ]
        )
        membership_repo = InMemoryMembershipRepository(
            [
                Membership("mem-1", "usr-1", "acme-org", frozenset({Role.SUPPORT_AGENT})),
                Membership("mem-2", "usr-inactive", "acme-org", frozenset({Role.ADMIN})),
            ]
        )
        token_repo = InMemoryDevTokenRepository(
            [
                DevTokenCredential(
                    token_id="t-valid",
                    token_sha256=hash_dev_token("tok_valid_123"),
                    user_id="usr-1",
                    org_id="acme-org",
                    expires_at_utc=(fixed_now + timedelta(minutes=30)).isoformat(),
                ),
                DevTokenCredential(
                    token_id="t-expired",
                    token_sha256=hash_dev_token("tok_expired_123"),
                    user_id="usr-1",
                    org_id="acme-org",
                    expires_at_utc=(fixed_now - timedelta(seconds=1)).isoformat(),
                ),
                DevTokenCredential(
                    token_id="t-revoked",
                    token_sha256=hash_dev_token("tok_revoked_123"),
                    user_id="usr-1",
                    org_id="acme-org",
                    revoked=True,
                ),
                DevTokenCredential(
                    token_id="t-inactive-user",
                    token_sha256=hash_dev_token("tok_inactive_123"),
                    user_id="usr-inactive",
                    org_id="acme-org",
                ),
            ]
        )
        provider = DevelopmentStaticAuthProvider(
            settings,
            user_repo=user_repo,
            membership_repo=membership_repo,
            token_repo=token_repo,
            clock=lambda: fixed_now,
        )

        principal = provider.authenticate(AuthenticationCredential("Bearer", "tok_valid_123"))
        self.assertTrue(principal.is_authenticated)
        self.assertEqual(principal.principal_id, "usr-1")
        self.assertEqual(principal.roles, frozenset({Role.SUPPORT_AGENT}))

        with self.assertRaises(AuthenticationError) as expired_ctx:
            provider.authenticate(AuthenticationCredential("Bearer", "tok_expired_123"))
        self.assertEqual(expired_ctx.exception.code, "AUTH_TOKEN_EXPIRED")

        for bad_secret in ("tok_revoked_123", "tok_inactive_123", "completely_unknown"):
            with self.assertRaises(AuthenticationError) as invalid_ctx:
                provider.authenticate(AuthenticationCredential("Bearer", bad_secret))
            self.assertEqual(invalid_ctx.exception.code, "AUTH_INVALID_CREDENTIALS")

    def test_spoofing_cross_tenant_and_deny_by_default_authorization_boundaries(self) -> None:
        settings = self._test_settings()
        log_buf = io.StringIO()
        logger = configure_logging(LogLevel.INFO, stream=log_buf, logger_name="serviq.unit.authz")
        org_repo = InMemoryOrganizationRepository(
            [OrganizationIdentity("acme-org", "Acme"), OrganizationIdentity("other-org", "Other")]
        )
        membership_repo = InMemoryMembershipRepository(
            [
                Membership("m-empty", "usr-empty", "acme-org", frozenset()),
                Membership("m-agent", "usr-agent", "acme-org", frozenset({Role.SUPPORT_AGENT})),
            ]
        )
        tenant_svc = TenantIsolationService(settings, org_repo, membership_repo, logger)
        authz_svc = AuthorizationService(settings, tenant_svc, logger)

        # Unauthenticated principal fails closed
        anon = AuthenticatedPrincipal.anonymous()
        anon_dec = authz_svc.evaluate(anon, Permission.IDENTITY_SELF_READ)
        self.assertFalse(anon_dec.allowed)
        self.assertEqual(anon_dec.denial_category, "UNAUTHENTICATED")

        # Authenticated user with no roles fails deny-by-default
        empty_principal = AuthenticatedPrincipal(
            principal_id="usr-empty",
            username="empty",
            org_id="acme-org",
            roles=frozenset(),
            permissions=frozenset(),
            auth_method="test",
            is_authenticated=True,
        )
        with self.assertRaises(AuthorizationError) as deny_ctx:
            authz_svc.authorize_required(empty_principal, Permission.TICKET_READ)
        self.assertEqual(deny_ctx.exception.code, "FORBIDDEN_INSUFFICIENT_ROLE")

        # Cross-tenant targeting denied explicitly
        agent_principal = AuthenticatedPrincipal(
            principal_id="usr-agent",
            username="agent",
            org_id="acme-org",
            roles=frozenset({Role.SUPPORT_AGENT}),
            permissions=permissions_for_roles(frozenset({Role.SUPPORT_AGENT})),
            auth_method="test",
            is_authenticated=True,
        )
        with self.assertRaises(AuthorizationError) as tenant_ctx:
            authz_svc.authorize_required(
                agent_principal, Permission.TICKET_READ, target_org_id="other-org"
            )
        self.assertEqual(tenant_ctx.exception.code, "TENANT_ISOLATION_VIOLATION")

    def test_log_redaction_strips_credentials_and_bearer_tokens(self) -> None:
        log_buf = io.StringIO()
        logger = configure_logging(LogLevel.INFO, stream=log_buf, logger_name="serviq.unit.redact")
        secret_bearer = "dev_secret_value_abc123"
        log_event(
            logger,
            logging.WARNING,
            f"Auth failed for Authorization: Bearer {secret_bearer}",
            event="auth_failure_test",
            authorization=f"Bearer {secret_bearer}",
            api_key="sk-should-not-leak",
            nested={"password": "pw-value", "secret_token": "tok-value"},
        )
        output = log_buf.getvalue()
        self.assertNotIn(secret_bearer, output)
        self.assertNotIn("sk-should-not-leak", output)
        self.assertNotIn("pw-value", output)
        self.assertNotIn("tok-value", output)
        self.assertIn("[REDACTED]", output)

    def test_dev_identity_bundle_loader_fails_closed_on_missing_or_malformed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = Path(tmp) / "missing.json"
            with self.assertRaises(ConfigurationError):
                load_dev_identity_bundle_from_file(missing_path)

            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{broken", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_dev_identity_bundle_from_file(bad_json)
