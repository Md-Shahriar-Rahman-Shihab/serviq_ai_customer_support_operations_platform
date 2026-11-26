"""Integration tests for HTTP health/readiness, API envelopes, validation, and OpenAPI."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from serviq.application.config import load_settings
from serviq.container import build_container
from serviq.infrastructure.security_stubs import SENTINEL_FILENAME
from serviq.presentation.http_app import create_app


class TestApiEndpoints(unittest.TestCase):
    """Test WSGI routes, fail-closed readiness gates, validation, and error envelopes."""

    @staticmethod
    def _repo_migrations_dir() -> Path:
        return Path(__file__).resolve().parents[2] / "migrations"

    def _create_isolated_context(self, tmp_dir: Path):
        mig_dir = tmp_dir / "migrations"
        shutil.copytree(self._repo_migrations_dir(), mig_dir)
        settings = load_settings(
            env_mapping={
                "SERVIQ_ENV": "test",
                "SERVIQ_ORG_ID": "api-test-org",
                "SERVIQ_DB_PATH": str(tmp_dir / "api_test.db"),
                "SERVIQ_RUNTIME_DIR": str(tmp_dir / "runtime"),
                "SERVIQ_MIGRATIONS_DIR": str(mig_dir),
                "SERVIQ_LOG_LEVEL": "WARNING",
            },
            base_dir=tmp_dir,
        )
        container = build_container(
            settings,
            base_dir=tmp_dir,
            logger_name=f"serviq.test.api.{tmp_dir.name}",
        )
        app = create_app(container)
        return container, app, tmp_dir

    def test_health_live_and_readiness_fail_closed_transitions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            container, app, tmp_dir = self._create_isolated_context(Path(tmp))
            try:
                client = app.test_client()

                # Liveness 200 ALIVE + safe correlation header echo
                live_resp = client.get(
                    "/health/live", headers={"X-Correlation-ID": "corr-live-123"}
                )
                self.assertEqual(live_resp.status_code, 200)
                self.assertEqual(live_resp.headers["X-Correlation-ID"], "corr-live-123")
                live_body = json.loads(live_resp.get_data(as_text=True))
                self.assertEqual(live_body["status"], "ALIVE")
                self.assertEqual(live_body["meta"]["correlation_id"], "corr-live-123")

                # Before migration: /health/ready fails closed with MIGRATIONS_PENDING
                ready_pre = client.get("/health/ready")
                self.assertEqual(ready_pre.status_code, 503)
                pre_body = json.loads(ready_pre.get_data(as_text=True))
                self.assertEqual(pre_body["status"], "NOT_READY")
                self.assertEqual(pre_body["reason"], "MIGRATIONS_PENDING")

                # Apply migrations -> storage is healthy, but security stubs keep readiness 503
                container.migration_service.apply_pending()
                ready_post = client.get("/health/ready")
                self.assertEqual(ready_post.status_code, 503)
                post_body = json.loads(ready_post.get_data(as_text=True))
                self.assertEqual(post_body["status"], "NOT_READY")
                self.assertFalse(post_body["data"]["is_ready"])
                self.assertEqual(post_body["reason"], "SECURITY_DEPENDENCIES_UNINITIALIZED")
                checks_by_name = {c["name"]: c for c in post_body["data"]["checks"]}
                self.assertEqual(checks_by_name["database"]["state"], "UP")
                self.assertEqual(checks_by_name["migrations"]["state"], "CURRENT")
                self.assertEqual(
                    checks_by_name["emergency_lockout_sentinel"]["state"], "ABSENT_SAFE"
                )
                self.assertEqual(
                    checks_by_name["worm_anchor"]["state"], "UNINITIALIZED_NONPROD_STUB"
                )
                self.assertFalse(checks_by_name["worm_anchor"]["operational"])

                # Corrupt sentinel supersedes with EMERGENCY_SENTINEL_CORRUPT (503)
                runtime_dir = tmp_dir / "runtime"
                runtime_dir.mkdir(parents=True, exist_ok=True)
                (runtime_dir / SENTINEL_FILENAME).write_text("{invalid", encoding="utf-8")
                ready_sentinel = client.get("/health/ready")
                self.assertEqual(ready_sentinel.status_code, 503)
                self.assertEqual(
                    json.loads(ready_sentinel.get_data(as_text=True))["reason"],
                    "EMERGENCY_SENTINEL_CORRUPT",
                )
                (runtime_dir / SENTINEL_FILENAME).unlink()

                # Closing DB causes DATABASE_UNAVAILABLE 503 instead of crashing with 500
                container.db.close()
                ready_db_down = client.get("/health/ready")
                self.assertEqual(ready_db_down.status_code, 503)
                self.assertEqual(
                    json.loads(ready_db_down.get_data(as_text=True))["reason"],
                    "DATABASE_UNAVAILABLE",
                )
            finally:
                container.close()

    def test_system_endpoints_validation_errors_and_openapi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            container, app, _ = self._create_isolated_context(Path(tmp))
            try:
                container.migration_service.apply_pending()
                client = app.test_client()

                info_resp = client.get("/api/v1/system/info")
                self.assertEqual(info_resp.status_code, 200)
                info_data = json.loads(info_resp.get_data(as_text=True))["data"]
                self.assertEqual(info_data["org_id"], "api-test-org")
                self.assertEqual(len(info_data["unresolved_adrs"]), 7)

                cfg_resp = client.get("/api/v1/system/config-summary")
                self.assertEqual(cfg_resp.status_code, 200)
                cfg_data = json.loads(cfg_resp.get_data(as_text=True))["data"]
                self.assertFalse(cfg_data["secrets_loaded"])
                self.assertNotIn("db_path", cfg_data)

                deps_resp = client.get("/api/v1/system/dependencies")
                self.assertEqual(deps_resp.status_code, 200)
                deps_data = json.loads(deps_resp.get_data(as_text=True))["data"]
                self.assertFalse(deps_data["ready"])
                self.assertEqual(deps_data["operational_count"], 3)
                self.assertEqual(deps_data["non_operational_count"], 6)

                # Valid validation-probe payload
                valid_probe = client.post(
                    "/api/v1/system/validation-probe",
                    json={"probe_id": "probe_01", "echo_message": "ok", "check_only": True},
                )
                self.assertEqual(valid_probe.status_code, 200)
                self.assertTrue(
                    json.loads(valid_probe.get_data(as_text=True))["data"]["accepted"]
                )

                # Invalid extra field -> structured 422 VALIDATION_ERROR
                extra_probe = client.post(
                    "/api/v1/system/validation-probe",
                    json={"probe_id": "probe_01", "echo_message": "ok", "unexpected": 1},
                )
                self.assertEqual(extra_probe.status_code, 422)
                self.assertEqual(
                    json.loads(extra_probe.get_data(as_text=True))["error"]["code"],
                    "VALIDATION_ERROR",
                )

                # Malformed JSON -> 422
                bad_json = client.post(
                    "/api/v1/system/validation-probe",
                    data="{bad",
                    content_type="application/json",
                )
                self.assertEqual(bad_json.status_code, 422)

                # Unknown route -> structured JSON 404
                not_found = client.get("/api/v1/nonexistent")
                self.assertEqual(not_found.status_code, 404)
                self.assertEqual(
                    json.loads(not_found.get_data(as_text=True))["error"]["code"],
                    "NOT_FOUND",
                )

                # Disallowed method -> structured JSON 405
                method_not_allowed = client.delete("/health/live")
                self.assertEqual(method_not_allowed.status_code, 405)
                self.assertEqual(
                    json.loads(method_not_allowed.get_data(as_text=True))["error"]["code"],
                    "METHOD_NOT_ALLOWED",
                )

                # OpenAPI 3.1.0 & validate embedded component schema against jsonschema
                spec_resp = client.get("/api/v1/openapi.json")
                self.assertEqual(spec_resp.status_code, 200)
                spec = json.loads(spec_resp.get_data(as_text=True))
                self.assertEqual(spec["openapi"], "3.1.0")
                self.assertIn("/health/live", spec["paths"])
                self.assertIn("/health/ready", spec["paths"])
                self.assertIn("ValidationProbeRequest", spec["components"]["schemas"])
                Draft202012Validator.check_schema(
                    spec["components"]["schemas"]["ValidationProbeRequest"]
                )

                docs_resp = client.get("/docs")
                self.assertEqual(docs_resp.status_code, 200)
                self.assertIn("text/html", docs_resp.content_type)
            finally:
                container.close()
