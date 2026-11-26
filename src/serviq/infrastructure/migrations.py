"""Deterministic forward SQL schema migration runner for SQLite."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from serviq.domain.errors import MigrationError, MigrationIntegrityError
from serviq.domain.models import MigrationRecord, MigrationStatus
from serviq.infrastructure.sqlite_db import SQLiteDatabaseAdapter, SQLiteTransactionManager

_MIGRATION_FILENAME_RE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")

_CREATE_MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS _schema_migrations (
    version TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    applied_at_utc TEXT NOT NULL
)
"""


@dataclass(frozen=True, slots=True)
class _MigrationScript:
    version: str
    name: str
    filename: str
    checksum_sha256: str
    statements: tuple[str, ...]


def _split_sql_statements(sql_text: str) -> tuple[str, ...]:
    """Split semicolon-delimited SQL statements safely ignoring comments and string literals."""
    statements: list[str] = []
    buffer: list[str] = []
    i = 0
    n = len(sql_text)
    in_single_quote = False
    in_line_comment = False

    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                buffer.append(ch)
            i += 1
            continue

        if in_single_quote:
            buffer.append(ch)
            if ch == "'" and nxt == "'":
                buffer.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single_quote = False
            i += 1
            continue

        if ch == "-" and nxt == "-":
            in_line_comment = True
            i += 2
            continue

        if ch == "'":
            in_single_quote = True
            buffer.append(ch)
            i += 1
            continue

        if ch == ";":
            stmt = "".join(buffer).strip()
            if stmt:
                statements.append(stmt)
            buffer.clear()
            i += 1
            continue

        buffer.append(ch)
        i += 1

    trailing = "".join(buffer).strip()
    if trailing:
        statements.append(trailing)
    return tuple(statements)


class SQLiteMigrationRunner:
    """Discovers, verifies checksums, and applies numbered forward SQL migrations."""

    def __init__(
        self,
        db: SQLiteDatabaseAdapter,
        tx_manager: SQLiteTransactionManager,
        migrations_dir: Path,
    ) -> None:
        self._db = db
        self._tx_manager = tx_manager
        self._migrations_dir = migrations_dir

    def initialize(self) -> None:
        """Create _schema_migrations table if absent."""
        self._db.execute(_CREATE_MIGRATIONS_TABLE_SQL)

    def _migrations_table_exists(self) -> bool:
        row = self._db.query_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = '_schema_migrations'"
        )
        return row is not None

    def _discover_scripts(self) -> list[_MigrationScript]:
        if not self._migrations_dir.is_dir():
            raise MigrationError(
                f"Migrations directory does not exist: {self._migrations_dir.name}"
            )

        scripts: list[_MigrationScript] = []
        seen_versions: set[str] = set()
        for entry in sorted(self._migrations_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_file():
                continue
            match = _MIGRATION_FILENAME_RE.match(entry.name)
            if match is None:
                raise MigrationError(
                    f"Invalid migration filename format: {entry.name}"
                )
            version, name = match.group(1), match.group(2)
            if version in seen_versions:
                raise MigrationError(
                    f"Duplicate migration version detected: {version}"
                )
            seen_versions.add(version)

            raw_text = entry.read_text(encoding="utf-8")
            normalized = raw_text.replace("\r\n", "\n")
            checksum = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            statements = _split_sql_statements(normalized)
            if not statements:
                raise MigrationError(
                    f"Migration file contains no SQL statements: {entry.name}"
                )
            scripts.append(
                _MigrationScript(
                    version=version,
                    name=name,
                    filename=entry.name,
                    checksum_sha256=checksum,
                    statements=statements,
                )
            )
        return scripts

    def _fetch_applied(self) -> tuple[MigrationRecord, ...]:
        if not self._migrations_table_exists():
            return ()
        rows = self._db.query_all(
            """
            SELECT version, name, checksum_sha256, applied_at_utc
            FROM _schema_migrations
            ORDER BY version ASC
            """
        )
        return tuple(
            MigrationRecord(
                version=str(row["version"]),
                name=str(row["name"]),
                checksum_sha256=str(row["checksum_sha256"]),
                applied_at_utc=str(row["applied_at_utc"]),
            )
            for row in rows
        )

    def status(self) -> MigrationStatus:
        """Inspect applied/pending state and fail closed on checksum drift."""
        scripts = self._discover_scripts()
        by_version = {script.version: script for script in scripts}
        applied = self._fetch_applied()

        for record in applied:
            disk_script = by_version.get(record.version)
            if disk_script is None:
                return MigrationStatus(
                    applied=applied,
                    pending=(),
                    integrity_ok=False,
                    error_reason="MIGRATION_FILE_MISSING",
                )
            if disk_script.checksum_sha256 != record.checksum_sha256:
                return MigrationStatus(
                    applied=applied,
                    pending=(),
                    integrity_ok=False,
                    error_reason="MIGRATION_CHECKSUM_MISMATCH",
                )

        applied_versions = {record.version for record in applied}
        pending = tuple(
            script.filename
            for script in scripts
            if script.version not in applied_versions
        )
        return MigrationStatus(
            applied=applied,
            pending=pending,
            integrity_ok=True,
            error_reason=None,
        )

    def apply_pending(self) -> tuple[MigrationRecord, ...]:
        """Validate applied history and apply pending SQL migrations transactionally."""
        self.initialize()
        current_status = self.status()
        if not current_status.integrity_ok:
            raise MigrationIntegrityError(
                f"Refusing to migrate due to integrity failure: {current_status.error_reason}",
                details={"reason": current_status.error_reason},
            )

        applied_versions = {record.version for record in current_status.applied}
        scripts = self._discover_scripts()
        pending_scripts = [s for s in scripts if s.version not in applied_versions]
        newly_applied: list[MigrationRecord] = []

        for script in pending_scripts:
            applied_at = datetime.now(timezone.utc).isoformat()
            with self._tx_manager.transaction():
                for stmt in script.statements:
                    self._db.execute(stmt)
                self._db.execute(
                    """
                    INSERT INTO _schema_migrations (
                        version, name, checksum_sha256, applied_at_utc
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        script.version,
                        script.name,
                        script.checksum_sha256,
                        applied_at,
                    ),
                )
            newly_applied.append(
                MigrationRecord(
                    version=script.version,
                    name=script.name,
                    checksum_sha256=script.checksum_sha256,
                    applied_at_utc=applied_at,
                )
            )
        return tuple(newly_applied)
