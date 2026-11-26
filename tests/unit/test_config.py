"""Unit tests for fail-closed configuration loading and validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from serviq.application.config import load_settings
from serviq.domain.enums import EnvironmentMode, LogLevel, SecurityIsolationMode
from serviq.domain.errors import ConfigurationError


class TestConfigValidation(unittest.TestCase):
    """Verify strict typed configuration and fail-closed startup rules."""

    @staticmethod
    def _base_env(**overrides: str) -> dict[str, str]:
        env = {
            "SERVIQ_ENV": "test",
            "SERVIQ_ORG_ID": "acme-support_01",
            "SERVIQ_DB_PATH": "./test_db.sqlite",
            "SERVIQ_RUNTIME_DIR": "./runtime",
            "SERVIQ_DB_TIMEOUT_MS": "2500",
            "SERVIQ_HOST": "127.0.0.1",
            "SERVIQ_PORT": "8085",
            "SERVIQ_LOG_LEVEL": "INFO",
            "SERVIQ_SECURITY_PROFILE": "isolated_nonprod_stub",
            "SERVIQ_MIGRATIONS_DIR": "./migrations",
        }
        env.update(overrides)
        return env

    def test_valid_test_settings_load_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            settings = load_settings(env_mapping=self._base_env(), base_dir=Path(tmp))
            self.assertEqual(settings.environment, EnvironmentMode.TEST)
            self.assertEqual(settings.org_id, "acme-support_01")
            self.assertEqual(settings.log_level, LogLevel.INFO)
            self.assertEqual(
                settings.security_profile, SecurityIsolationMode.ISOLATED_NONPROD_STUB
            )
            self.assertEqual(settings.port, 8085)

    def test_missing_required_fields_fail_closed(self) -> None:
        with self.assertRaises(ConfigurationError) as ctx:
            load_settings(env_mapping={"SERVIQ_ENV": "test"})
        self.assertEqual(ctx.exception.code, "CONFIGURATION_ERROR")
        self.assertIn("org_id", ctx.exception.message)
        self.assertIn("db_path", ctx.exception.message)

    def test_production_and_staging_environments_rejected(self) -> None:
        for forbidden_env in ("production", "prod", "staging", "PRODUCTION"):
            with self.subTest(env=forbidden_env):
                with self.assertRaises(ConfigurationError) as ctx:
                    load_settings(env_mapping=self._base_env(SERVIQ_ENV=forbidden_env))
                issues = ctx.exception.details["issues"]
                self.assertTrue(
                    any("PHASE_01_0_FORBIDS_PRODUCTION_ENVIRONMENT" in i["message"] for i in issues)
                )

    def test_org_id_grammar_enforced(self) -> None:
        valid_ids = ("a", "ab", "acme-org_12", "x" * 63)
        for org_id in valid_ids:
            settings = load_settings(env_mapping=self._base_env(SERVIQ_ORG_ID=org_id))
            self.assertEqual(settings.org_id, org_id)

        invalid_ids = ("", "Uppercase", "-leading-dash", "trailing_", "bad::delimiter", "a/b", "x" * 64)
        for org_id in invalid_ids:
            with self.subTest(org_id=org_id):
                with self.assertRaises(ConfigurationError):
                    load_settings(env_mapping=self._base_env(SERVIQ_ORG_ID=org_id))

    def test_memory_db_disallowed_in_development_allowed_in_test(self) -> None:
        test_settings = load_settings(
            env_mapping=self._base_env(SERVIQ_ENV="test", SERVIQ_DB_PATH=":memory:")
        )
        self.assertEqual(test_settings.resolved_db_path(), ":memory:")

        with self.assertRaises(ConfigurationError):
            load_settings(
                env_mapping=self._base_env(SERVIQ_ENV="development", SERVIQ_DB_PATH=":memory:")
            )

    def test_non_isolated_security_profile_rejected(self) -> None:
        with self.assertRaises(ConfigurationError) as ctx:
            load_settings(
                env_mapping=self._base_env(SERVIQ_SECURITY_PROFILE="production_kms")
            )
        issues = ctx.exception.details["issues"]
        self.assertTrue(
            any("PHASE_01_0_SECURITY_PROFILE_RESTRICTED" in i["message"] for i in issues)
        )

    def test_port_and_timeout_bounds(self) -> None:
        for bad_port in ("0", "65536", "not-an-int"):
            with self.assertRaises(ConfigurationError):
                load_settings(env_mapping=self._base_env(SERVIQ_PORT=bad_port))
        for bad_timeout in ("99", "60001"):
            with self.assertRaises(ConfigurationError):
                load_settings(env_mapping=self._base_env(SERVIQ_DB_TIMEOUT_MS=bad_timeout))

    def test_dotenv_loading_and_override_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                "SERVIQ_ENV=test\nSERVIQ_ORG_ID=from-dotenv\nSERVIQ_DB_PATH=./a.db\n",
                encoding="utf-8",
            )
            settings = load_settings(
                env_mapping={"SERVIQ_ORG_ID": "from-override"},
                env_file=env_file,
                base_dir=Path(tmp),
            )
            self.assertEqual(settings.org_id, "from-override")
            summary = settings.to_redacted_summary()
            self.assertEqual(summary["secrets_loaded"], False)
            self.assertNotIn("db_path", summary)
