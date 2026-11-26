"""SQLite storage and transactional management adapter (Phase 01.0 Profile A)."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

from serviq.domain.errors import DatabaseError


class SQLiteDatabaseAdapter:
    """Thread-safe SQLite adapter configured with WAL durability and FK enforcement."""

    def __init__(self, db_path: Path | str, *, timeout_ms: int = 5000) -> None:
        self._db_target = str(db_path)
        self._timeout_ms = timeout_ms
        self._lock = threading.RLock()
        self._closed = False
        self._tx_depth = 0
        self._conn = self._open_connection(db_path, timeout_ms)

    @staticmethod
    def _open_connection(db_path: Path | str, timeout_ms: int) -> sqlite3.Connection:
        try:
            if isinstance(db_path, Path):
                db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(
                str(db_path),
                timeout=max(timeout_ms / 1000.0, 0.1),
                isolation_level=None,
                check_same_thread=False,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute(f"PRAGMA busy_timeout = {int(timeout_ms)}")
            if str(db_path).lower() != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = FULL")
            return conn
        except sqlite3.Error as exc:
            raise DatabaseError(
                f"Failed to initialize SQLite database: {exc}",
                details={"error_type": type(exc).__name__},
            ) from exc
        except OSError as exc:
            raise DatabaseError(
                f"Failed to prepare database directory: {exc}",
                details={"error_type": type(exc).__name__},
            ) from exc

    def _ensure_open(self) -> sqlite3.Connection:
        if self._closed:
            raise DatabaseError("Database connection is closed.")
        return self._conn

    @property
    def lock(self) -> threading.RLock:
        """Expose adapter re-entrant lock for atomic transaction coordination."""
        return self._lock

    def begin_transaction(self) -> None:
        """Start an explicit transaction or increase nesting depth cleanly."""
        with self._lock:
            conn = self._ensure_open()
            try:
                if self._tx_depth == 0:
                    conn.execute("BEGIN IMMEDIATE")
                self._tx_depth += 1
            except sqlite3.Error as exc:
                raise DatabaseError(f"Failed to begin transaction: {exc}") from exc

    def commit_transaction(self) -> None:
        """Commit outermost explicit transaction."""
        with self._lock:
            conn = self._ensure_open()
            if self._tx_depth <= 0:
                raise DatabaseError("Cannot commit without an active transaction.")
            try:
                if self._tx_depth == 1:
                    conn.execute("COMMIT")
                self._tx_depth -= 1
            except sqlite3.Error as exc:
                raise DatabaseError(f"Failed to commit transaction: {exc}") from exc

    def rollback_transaction(self) -> None:
        """Roll back outermost active transaction cleanly."""
        with self._lock:
            if self._closed:
                self._tx_depth = 0
                return
            try:
                if self._tx_depth == 1 and self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
            except sqlite3.Error as exc:
                raise DatabaseError(f"Failed to rollback transaction: {exc}") from exc
            finally:
                if self._tx_depth > 0:
                    self._tx_depth -= 1

    def ping(self) -> bool:
        """Verify live DB connectivity via SELECT 1."""
        row = self.query_one("SELECT 1 AS ok")
        return row is not None and row.get("ok") == 1

    def journal_mode(self) -> str:
        """Inspect active SQLite journal mode."""
        with self._lock:
            conn = self._ensure_open()
            try:
                cursor = conn.execute("PRAGMA journal_mode")
                row = cursor.fetchone()
                return str(row[0]).lower() if row else "unknown"
            except sqlite3.Error as exc:
                raise DatabaseError(f"Failed to query SQLite journal mode: {exc}") from exc

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Execute a parameterized write or DDL statement."""
        with self._lock:
            conn = self._ensure_open()
            try:
                cursor = conn.execute(sql, tuple(params))
                return cursor.rowcount
            except sqlite3.Error as exc:
                raise DatabaseError(f"SQLite execute failed: {exc}") from exc

    def query_one(
        self, sql: str, params: Sequence[Any] = ()
    ) -> dict[str, Any] | None:
        """Execute a parameterized SELECT returning zero or one dictionary row."""
        with self._lock:
            conn = self._ensure_open()
            try:
                cursor = conn.execute(sql, tuple(params))
                row = cursor.fetchone()
                return dict(row) if row is not None else None
            except sqlite3.Error as exc:
                raise DatabaseError(f"SQLite query_one failed: {exc}") from exc

    def query_all(
        self, sql: str, params: Sequence[Any] = ()
    ) -> list[dict[str, Any]]:
        """Execute a parameterized SELECT returning zero or more dictionary rows."""
        with self._lock:
            conn = self._ensure_open()
            try:
                cursor = conn.execute(sql, tuple(params))
                return [dict(row) for row in cursor.fetchall()]
            except sqlite3.Error as exc:
                raise DatabaseError(f"SQLite query_all failed: {exc}") from exc

    def close(self) -> None:
        """Close the SQLite connection idempotently."""
        with self._lock:
            if not self._closed:
                self._closed = True
                self._tx_depth = 0
                self._conn.close()


class SQLiteTransactionManager:
    """Transaction manager implementing atomic BEGIN/COMMIT/ROLLBACK semantics."""

    def __init__(self, db: SQLiteDatabaseAdapter) -> None:
        self._db = db

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Execute enclosed operations inside an atomic SQLite transaction."""
        self._db.begin_transaction()
        committed = False
        try:
            yield
            self._db.commit_transaction()
            committed = True
        finally:
            if not committed:
                self._db.rollback_transaction()
