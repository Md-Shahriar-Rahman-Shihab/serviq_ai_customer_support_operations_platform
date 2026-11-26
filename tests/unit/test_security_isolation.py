"""Unit tests verifying non-operational security stubs and Phase 00 boundary tracking."""

from __future__ import annotations

import unittest

from serviq.application.config import load_settings
from serviq.application.services import SystemQueryService
from serviq.domain.enums import CheckState
from serviq.domain.errors import SecurityGateError
from serviq.infrastructure.security_stubs import build_isolated_dependency_ports


class TestSecurityIsolation(unittest.TestCase):
    """Ensure Phase 01.0 never claims security-critical dependencies are active."""

    def test_isolated_stubs_always_report_non_operational(self) -> None:
        ports = build_isolated_dependency_ports()
        names = {port.name for port in ports}
        self.assertEqual(
            names,
            {
                "worm_anchor",
                "external_krl",
                "kms_key_provider",
                "cryptographic_audit_chain",
                "llm_orchestrator",
                "vector_rag_index",
            },
        )
        for port in ports:
            check = port.probe()
            self.assertFalse(check.healthy)
            self.assertFalse(check.operational)
            self.assertEqual(check.state, CheckState.UNINITIALIZED_NONPROD_STUB)
            with self.assertRaises(SecurityGateError):
                port.require_operational()

    def test_system_metadata_lists_unresolved_adrs_and_findings(self) -> None:
        settings = load_settings(
            env_mapping={
                "SERVIQ_ENV": "test",
                "SERVIQ_ORG_ID": "test-org",
                "SERVIQ_DB_PATH": ":memory:",
            }
        )
        meta = SystemQueryService(settings).get_metadata()
        self.assertEqual(len(meta.unresolved_adrs), 7)
        self.assertIn("IA-00.14-01", meta.unresolved_audit_findings)
        self.assertIn("OD-01", meta.unresolved_audit_findings)
        self.assertEqual(meta.security_isolation_mode, "isolated_nonprod_stub")
