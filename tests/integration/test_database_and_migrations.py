"""Integration tests for SQLite adapter, transactions, and versioned migrations."""

from __future__ import annotations

import logging
import shutil
import tempfile
import unittest
from pathlib import Path

from serviq.application.config import load_settings
from serviq.application.logging_setup import configure_logging
from serviq.application.services import MigrationService
from serviq.domain.errors import DatabaseError, MigrationIntegrityError
from serviq.infrastructure.migrations import SQLiteMigrationRunner
from serviq.infrastructure.sqlite_db import SQLiteDatabaseAdapter, SQLiteTransactionManager


class TestDatabaseAndMigrations(unittest.TestCase):
    """Verify real SQLite WAL durability, transaction rollback, and migration safety."""

    @staticmethod
    def _repo_migrations_dir() -> Path:
        return Path(__file__).resolve().parents[2] / "migrations"

    def test_sqlite_wal_mode_foreign_keys_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "nested" / "foundation.db"
            db = SQLiteDatabaseAdapter(db_path, timeout_ms=2000)
            tx = SQLiteTransactionManager(db)
            try:
                self.assertTrue(db.ping())
                self.assertEqual(db.journal_mode(), "wal")
                fk_row = db.query_one("PRAGMA foreign_keys")
                self.assertEqual(fk_row, {"foreign_keys": 1})

                runner = SQLiteMigrationRunner(db, tx, self._repo_migrations_dir())
                runner.initialize()
                applied = runner.apply_pending()
                self.assertEqual(len(applied), 1)

                with self.assertRaises(RuntimeError):
                    with tx.transaction():
                        db.execute(
                            """
                            INSERT INTO foundation_health_audit (
                                event_id, recorded_at_utc, event_type, status, details_json
                            ) VALUES (?, ?, ?, ?, ?)
                            """,
                            ("evt-rollback", "2026-01-01T00:00:00+00:00", "TEST", "OK", "{}"),
                        )
                        raise RuntimeError("Force transaction rollback")

                row = db.query_one(
                    "SELECT event_id FROM foundation_health_audit WHERE event_id = ?",
                    ("evt-rollback",),
                )
                self.assertIsNone(row)
            finally:
                db.close()

            with self.assertRaises(DatabaseError):
                db.ping()

    def test_migration_status_readonly_apply_idempotency_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mig_dir = root / "migrations"
            shutil.copytree(self._repo_migrations_dir(), mig_dir)
            db_path = root / "serviq_test.db"

            settings = load_settings(
                env_mapping={
                    "SERVIQ_ENV": "test",
                    "SERVIQ_ORG_ID": "test-org",
                    "SERVIQ_DB_PATH": str(db_path),
                    "SERVIQ_RUNTIME_DIR": str(root / "runtime"),
                    "SERVIQ_MIGRATIONS_DIR": str(mig_dir),
                },
                base_dir=root,
            )
            db = SQLiteDatabaseAdapter(db_path, timeout_ms=settings.db_timeout_ms)
            tx = SQLiteTransactionManager(db)
            runner = SQLiteMigrationRunner(db, tx, mig_dir)
            logger = configure_logging(settings.log_level, logger_name="serviq.test.mig")
            service = MigrationService(settings, db, tx, runner, logger)
            try:
                # Before apply: read-only status does not create _schema_migrations
                initial_status = runner.status()
                self.assertTrue(initial_status.integrity_ok)
                self.assertEqual(initial_status.applied, ())
                self.assertEqual(initial_status.pending, ("0001_foundation_bootstrap.sql",))
                table_row = db.query_one(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='_schema_migrations'"
                )
                self.assertIsNone(table_row)

                # Apply pending cleanly
                applied = service.apply_pending()
                self.assertEqual(len(applied), 1)
                self.assertEqual(applied[0].version, "0001")

                # Re-running apply is idempotent
                second_apply = service.apply_pending()
                self.assertEqual(second_apply, ())

                # Foundation metadata row written
                runtime_row = db.query_one(
                    "SELECT org_id, phase, security_isolation_mode FROM foundation_runtime_state WHERE id = 1"
                )
                self.assertIsNotNone(runtime_row)
                self.assertEqual(runtime_row["org_id"], "test-org")
                self.assertEqual(runtime_row["security_isolation_mode"], "isolated_nonprod_stub")

                # Ensure no unauthorized governance-locked tables created
                tables = {
                    r["name"]
                    for r in db.query_all("SELECT name FROM sqlite_master WHERE type='table'")
                }
                self.assertEqual(
                    tables,
                    {"_schema_migrations", "foundation_runtime_state", "foundation_health_audit"},
                )

                # Tamper detection on already-applied migration script
                target_sql = mig_dir / "0001_foundation_bootstrap.sql"
                target_sql.write_text(
                    target_sql.read_text(encoding="utf-8") + "\n-- tampered\n",
                    encoding="utf-8",
                )
                tampered_status = runner.status()
                self.assertFalse(tampered_status.integrity_ok)
                self.assertEqual(tampered_status.error_reason, "MIGRATION_CHECKSUM_MISMATCH")
                with self.assertRaises(MigrationIntegrityError):
                    runner.apply_pending()

                # Missing applied script also fails closed
                target_sql.unlink()
                missing_status = runner.status()
                self.assertFalse(missing_status.integrity_ok)
                self.assertEqual(missing_status.error_reason, "MIGRATION_FILE_MISSING")
            finally:
                db.close()
