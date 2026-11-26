"""Unit tests enforcing Hexagonal boundaries and domain error contracts."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from serviq.domain.errors import (
    ConfigurationError,
    DatabaseError,
    MethodNotAllowedError,
    MigrationIntegrityError,
    NotFoundError,
    SecurityGateError,
    ValidationError,
)


def _imported_roots(directory: Path) -> set[str]:
    roots: set[str] = set()
    for py_file in directory.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots.add(node.module)
    return roots


class TestHexagonalBoundariesAndErrors(unittest.TestCase):
    """Verify architectural layer dependency directions and exception metadata."""

    def test_domain_has_zero_infrastructure_or_framework_imports(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        domain_imports = _imported_roots(repo_root / "src" / "serviq" / "domain")
        forbidden_prefixes = (
            "sqlite3",
            "flask",
            "werkzeug",
            "pydantic",
            "dotenv",
            "serviq.application",
            "serviq.infrastructure",
            "serviq.presentation",
        )
        for mod in domain_imports:
            for forbidden in forbidden_prefixes:
                self.assertFalse(
                    mod == forbidden or mod.startswith(forbidden + "."),
                    msg=f"Domain layer must not import '{mod}'",
                )

    def test_application_does_not_import_infrastructure_or_presentation(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        app_imports = _imported_roots(repo_root / "src" / "serviq" / "application")
        for mod in app_imports:
            self.assertFalse(
                mod.startswith(("flask", "sqlite3", "serviq.infrastructure", "serviq.presentation")),
                msg=f"Application layer must not import '{mod}'",
            )

    def test_domain_errors_carry_deterministic_codes_and_statuses(self) -> None:
        cases = [
            (ConfigurationError("bad cfg"), "CONFIGURATION_ERROR", 500),
            (DatabaseError("db down"), "DATABASE_ERROR", 503),
            (MigrationIntegrityError("drift"), "MIGRATION_INTEGRITY_ERROR", 503),
            (ValidationError("bad input"), "VALIDATION_ERROR", 422),
            (NotFoundError("missing"), "NOT_FOUND", 404),
            (MethodNotAllowedError("no delete"), "METHOD_NOT_ALLOWED", 405),
            (SecurityGateError("isolated"), "SECURITY_GATE_CLOSED", 503),
        ]
        for err, expected_code, expected_status in cases:
            self.assertEqual(err.code, expected_code)
            self.assertEqual(err.http_status, expected_status)
