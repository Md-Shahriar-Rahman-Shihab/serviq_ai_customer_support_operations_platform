"""Integration security tests for authentication, RBAC, tenant isolation, and redaction."""

from __future__ import annotations

import io
import json
import logging
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from serviq.application.config import load_settings
from serviq.container import build_container
from serviq.domain.identity import (
    Membership,
    OrganizationIdentity,
    Role,
    UserIdentity,
)
from serviq.infrastructure.identity_adapters import (
    DevIdentityBundle,
    DevTokenCredential,
    InMemoryDevTokenRepository,
    InMemoryMembershipRepository,
    InMemoryOrganizationRepository,
    InMemoryUserRepository,
    hash_dev_token,
)
from serviq.presentation.http_app import create_app


class TestAuthApiSecurity(unittest.TestCase):
    """Adversarial HTTP integration tests for authn, authz, tenancy, and redaction."""

    _ORG_A = "tenant-alpha"
    _ORG_B = "tenant-beta"

    _ADMIN_TOKEN = "dev_admin_secret_001"
    _MANAGER_TOKEN = "dev_manager_secret_002"
    _AGENT_TOKEN = "dev_agent_secret_003"
    _CUST_TOKEN = "dev_customer_secret_004"
    _OTHER_ORG_TOKEN = "dev_other_org_secret_005"
    _EXPIRED_TOKEN = "dev_expired_secret_006"

    @staticmethod
    def _repo_migrations_dir() -> Path:
        return Path(__file__).resolve().parents[2] / "migrations"

    def _build_bundle(self) -> DevIdentityBundle:
        future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        users = [
            UserIdentity("u-admin", "admin_user", "Admin User"),
            UserIdentity("u-mgr", "mgr_user", "Manager User"),
            UserIdentity("u-agent", "agent_user", "Agent User"),
            UserIdentity("u-cust", "cust_user", "Customer API"),
            UserIdentity("u-other", "other_admin", "Other Tenant Admin"),
        ]
        orgs = [
            OrganizationIdentity(self._ORG_A, "Tenant Alpha", is_active=True),
            OrganizationIdentity(self._ORG_B, "Tenant Beta", is_active=True),
        ]
        memberships = [
            Membership("m-admin", "u-admin", self._ORG_A, frozenset({Role.ADMIN})),
            Membership("m-mgr", "u-mgr", self._ORG_A, frozenset({Role.SUPPORT_MANAGER})),
            Membership("m-agent", "u-agent", self._ORG_A, frozenset({Role.SUPPORT_AGENT})),
            Membership("m-cust", "u-cust", self._ORG_A, frozenset({Role.CUSTOMER_API})),
            Membership("m-other", "u-other", self._ORG_B, frozenset({Role.ADMIN})),
        ]
        tokens = [
            DevTokenCredential("tk-1", hash_dev_token(self._ADMIN_TOKEN), "u-admin", self._ORG_A, future),
            DevTokenCredential("tk-2", hash_dev_token(self._MANAGER_TOKEN), "u-mgr", self._ORG_A, future),
            DevTokenCredential("tk-3", hash_dev_token(self._AGENT_TOKEN), "u-agent", self._ORG_A, future),
            DevTokenCredential("tk-4", hash_dev_token(self._CUST_TOKEN), "u-cust", self._ORG_A, future),
            DevTokenCredential("tk-5", hash_dev_token(self._OTHER_ORG_TOKEN), "u-other", self._ORG_B, future),
            DevTokenCredential("tk-6", hash_dev_token(self._EXPIRED_TOKEN), "u-admin", self._ORG_A, past),
        ]
        return DevIdentityBundle(
            user_repo=InMemoryUserRepository(users),
            org_repo=InMemoryOrganizationRepository(orgs),
            membership_repo=InMemoryMembershipRepository(memberships),
            token_repo=InMemoryDevTokenRepository(tokens),
        )

    def _create_app_context(self, tmp_dir: Path, *, auth_mode: str = "development_static_tokens"):
        mig_dir = tmp_dir / "migrations"
        shutil.copytree(self._repo_migrations_dir(), mig_dir)
        settings = load_settings(
            env_mapping={
                "SERVIQ_ENV": "test",
                "SERVIQ_ORG_ID": self._ORG_A,
                "SERVIQ_DB_PATH": str(tmp_dir / "auth_sec.db"),
                "SERVIQ_RUNTIME_DIR": str(tmp_dir / "runtime"),
                "SERVIQ_MIGRATIONS_DIR": str(mig_dir),
                "SERVIQ_LOG_LEVEL": "INFO",
                "SERVIQ_AUTH_MODE": auth_mode,
            },
            base_dir=tmp_dir,
        )
        bundle = self._build_bundle() if auth_mode == "development_static_tokens" else None
        container = build_container(
            settings,
            base_dir=tmp_dir,
            logger_name=f"serviq.test.sec.{tmp_dir.name}",
            identity_bundle=bundle,
        )
        container.migration_service.apply_pending()

        log_capture = io.StringIO()
        for handler in container.logger.handlers:
            handler.setStream(log_capture)

        return container, create_app(container), log_capture

    def test_missing_identity_provider_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            container, app, _logs = self._create_app_context(
                Path(tmp), auth_mode="disabled_fail_closed"
            )
            try:
                client = app.test_client()

                # Unauthenticated -> 401 UNAUTHENTICATED
                unauth = client.get("/api/v1/identity/me")
                self.assertEqual(unauth.status_code, 401)
                self.assertEqual(unauth.headers["WWW-Authenticate"], "Bearer")
                self.assertEqual(
                    json.loads(unauth.get_data(as_text=True))["error"]["code"],
                    "UNAUTHENTICATED",
                )

                # Supplied credential while provider missing -> 503 IDENTITY_PROVIDER_UNAVAILABLE
                unavail = client.get(
                    "/api/v1/identity/me",
                    headers={
                        "Authorization": f"Bearer {self._ADMIN_TOKEN}",
                        "X-Correlation-ID": "cid-unavail-01",
                    },
                )
                self.assertEqual(unavail.status_code, 503)
                self.assertEqual(unavail.headers["X-Correlation-ID"], "cid-unavail-01")
                body = json.loads(unavail.get_data(as_text=True))
                self.assertEqual(body["error"]["code"], "IDENTITY_PROVIDER_UNAVAILABLE")
                self.assertEqual(body["meta"]["correlation_id"], "cid-unavail-01")
            finally:
                container.close()

    def test_unauthenticated_invalid_expired_and_spoofed_requests_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            container, app, log_capture = self._create_app_context(Path(tmp))
            try:
                client = app.test_client()

                # 1. Protected routes reject anonymous calls with 401
                protected_calls = [
                    client.get("/api/v1/identity/me"),
                    client.get("/api/v1/admin/security-status"),
                    client.get("/api/v1/ops/workbench-access"),
                    client.post(
                        "/api/v1/identity/authorize-check",
                        json={"permission": "ticket:read"},
                    ),
                    client.post(
                        "/api/v1/ops/tenant-probe",
                        json={"org_id": self._ORG_A, "action": "read"},
                    ),
                ]
                for resp in protected_calls:
                    self.assertEqual(resp.status_code, 401)
                    body = json.loads(resp.get_data(as_text=True))
                    self.assertEqual(body["error"]["code"], "UNAUTHENTICATED")
                    self.assertIn("correlation_id", body["meta"])

                # 2. Client-supplied user ID header alone never proves identity
                spoof_only = client.get(
                    "/api/v1/identity/me",
                    headers={"X-User-ID": "u-admin", "X-Tenant-ID": self._ORG_A},
                )
                self.assertEqual(spoof_only.status_code, 401)
                self.assertEqual(
                    json.loads(spoof_only.get_data(as_text=True))["error"]["code"],
                    "UNTRUSTED_IDENTITY_ASSERTION",
                )

                # 3. Authenticated request with spoofed override header fails closed 403
                spoof_with_token = client.get(
                    "/api/v1/identity/me",
                    headers={
                        "Authorization": f"Bearer {self._AGENT_TOKEN}",
                        "X-User-ID": "u-admin",
                    },
                )
                self.assertEqual(spoof_with_token.status_code, 403)
                self.assertEqual(
                    json.loads(spoof_with_token.get_data(as_text=True))["error"]["code"],
                    "IDENTITY_SPOOFING_REJECTED",
                )

                # 4. Bad / malformed / expired credentials rejected cleanly without token echo
                bad_secret = "forged_bearer_secret_999"
                invalid_resp = client.get(
                    "/api/v1/identity/me",
                    headers={"Authorization": f"Bearer {bad_secret}"},
                )
                self.assertEqual(invalid_resp.status_code, 401)
                invalid_text = invalid_resp.get_data(as_text=True)
                self.assertEqual(json.loads(invalid_text)["error"]["code"], "AUTH_INVALID_CREDENTIALS")
                self.assertNotIn(bad_secret, invalid_text)

                basic_resp = client.get(
                    "/api/v1/identity/me",
                    headers={"Authorization": "Basic dXNlcjpwYXNz"},
                )
                self.assertEqual(basic_resp.status_code, 401)

                expired_resp = client.get(
                    "/api/v1/identity/me",
                    headers={"Authorization": f"Bearer {self._EXPIRED_TOKEN}"},
                )
                self.assertEqual(expired_resp.status_code, 401)
                expired_text = expired_resp.get_data(as_text=True)
                self.assertEqual(json.loads(expired_text)["error"]["code"], "AUTH_TOKEN_EXPIRED")
                self.assertNotIn(self._EXPIRED_TOKEN, expired_text)

                # 5. Zero secret tokens present in structured JSON log capture
                logs_text = log_capture.getvalue()
                self.assertNotIn(self._AGENT_TOKEN, logs_text)
                self.assertNotIn(bad_secret, logs_text)
                self.assertNotIn(self._EXPIRED_TOKEN, logs_text)
            finally:
                container.close()

    def test_rbac_enforcement_and_cross_tenant_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            container, app, log_capture = self._create_app_context(Path(tmp))
            try:
                client = app.test_client()

                # Identity self-inspection succeeds for authenticated same-tenant user
                me_agent = client.get(
                    "/api/v1/identity/me",
                    headers={"Authorization": f"Bearer {self._AGENT_TOKEN}"},
                )
                self.assertEqual(me_agent.status_code, 200)
                me_data = json.loads(me_agent.get_data(as_text=True))["data"]
                self.assertEqual(me_data["principal_id"], "u-agent")
                self.assertEqual(me_data["org_id"], self._ORG_A)
                self.assertEqual(me_data["roles"], ["Support_Agent"])

                # Admin granted /admin/security-status; Agent, Manager, Customer denied 403
                admin_ok = client.get(
                    "/api/v1/admin/security-status",
                    headers={"Authorization": f"Bearer {self._ADMIN_TOKEN}"},
                )
                self.assertEqual(admin_ok.status_code, 200)

                for denied_token in (self._AGENT_TOKEN, self._MANAGER_TOKEN, self._CUST_TOKEN):
                    denied = client.get(
                        "/api/v1/admin/security-status",
                        headers={"Authorization": f"Bearer {denied_token}"},
                    )
                    self.assertEqual(denied.status_code, 403)
                    self.assertEqual(
                        json.loads(denied.get_data(as_text=True))["error"]["code"],
                        "FORBIDDEN_INSUFFICIENT_ROLE",
                    )

                # Workbench route allowed for Admin/Manager/Agent, denied 403 for Customer_API
                for allowed_token in (self._ADMIN_TOKEN, self._MANAGER_TOKEN, self._AGENT_TOKEN):
                    wb_ok = client.get(
                        "/api/v1/ops/workbench-access",
                        headers={"Authorization": f"Bearer {allowed_token}"},
                    )
                    self.assertEqual(wb_ok.status_code, 200)

                wb_cust = client.get(
                    "/api/v1/ops/workbench-access",
                    headers={"Authorization": f"Bearer {self._CUST_TOKEN}"},
                )
                self.assertEqual(wb_cust.status_code, 403)

                # Unknown permission in authorize-check denied by default (403)
                unknown_perm = client.post(
                    "/api/v1/identity/authorize-check",
                    headers={"Authorization": f"Bearer {self._ADMIN_TOKEN}"},
                    json={"permission": "unapproved:root:override"},
                )
                self.assertEqual(unknown_perm.status_code, 403)
                self.assertEqual(
                    json.loads(unknown_perm.get_data(as_text=True))["error"]["code"],
                    "FORBIDDEN_UNKNOWN_PERMISSION",
                )

                # Same-tenant allowed for permitted action; Cross-tenant rejected 403
                same_tenant_probe = client.post(
                    "/api/v1/ops/tenant-probe",
                    headers={"Authorization": f"Bearer {self._CUST_TOKEN}"},
                    json={"org_id": self._ORG_A, "action": "create"},
                )
                self.assertEqual(same_tenant_probe.status_code, 200)

                cross_tenant_query = client.get(
                    f"/api/v1/identity/me?org_id={self._ORG_B}",
                    headers={"Authorization": f"Bearer {self._ADMIN_TOKEN}"},
                )
                self.assertEqual(cross_tenant_query.status_code, 403)
                self.assertEqual(
                    json.loads(cross_tenant_query.get_data(as_text=True))["error"]["code"],
                    "TENANT_ISOLATION_VIOLATION",
                )

                cross_tenant_probe = client.post(
                    "/api/v1/ops/tenant-probe",
                    headers={"Authorization": f"Bearer {self._ADMIN_TOKEN}"},
                    json={"org_id": self._ORG_B, "action": "read"},
                )
                self.assertEqual(cross_tenant_probe.status_code, 403)
                self.assertEqual(
                    json.loads(cross_tenant_probe.get_data(as_text=True))["error"]["code"],
                    "TENANT_ISOLATION_VIOLATION",
                )

                # Principal authenticated to tenant-beta hitting runtime tenant-alpha denied 403
                wrong_org_token_resp = client.get(
                    "/api/v1/identity/me",
                    headers={"Authorization": f"Bearer {self._OTHER_ORG_TOKEN}"},
                )
                self.assertEqual(wrong_org_token_resp.status_code, 403)
                self.assertEqual(
                    json.loads(wrong_org_token_resp.get_data(as_text=True))["error"]["code"],
                    "TENANT_ISOLATION_VIOLATION",
                )

                # Confirm zero tokens appear anywhere in structured JSON logs
                logs_text = log_capture.getvalue()
                for secret in (
                    self._ADMIN_TOKEN,
                    self._MANAGER_TOKEN,
                    self._AGENT_TOKEN,
                    self._CUST_TOKEN,
                    self._OTHER_ORG_TOKEN,
                ):
                    self.assertNotIn(secret, logs_text)
            finally:
                container.close()
