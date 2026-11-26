"""Unit tests for structured JSON logging and fail-closed sentinel evaluation."""

from __future__ import annotations

import io
import json
import logging
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from serviq.application.logging_setup import (
    configure_logging,
    log_event,
    normalize_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)
from serviq.domain.enums import LockoutSentinelState, LogLevel
from serviq.infrastructure.security_stubs import (
    SENTINEL_FILENAME,
    FileLockoutSentinelAdapter,
)


class TestStructuredLoggingAndSentinel(unittest.TestCase):
    """Verify log injection prevention, JSON format, and ENOENT-only sentinel checks."""

    def test_json_logger_emits_correlation_id_and_strips_control_chars(self) -> None:
        buffer = io.StringIO()
        logger = configure_logging(
            LogLevel.INFO,
            stream=buffer,
            logger_name="serviq.test.json",
        )
        token = set_correlation_id("req-safe-01")
        try:
            log_event(
                logger,
                logging.INFO,
                "hello\nforged_line",
                event="test_event",
                user_agent="agent\r\ninjected",
            )
        finally:
            reset_correlation_id(token)

        raw = buffer.getvalue().strip()
        lines = raw.splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["correlation_id"], "req-safe-01")
        self.assertEqual(record["event"], "test_event")
        self.assertNotIn("\n", record["message"])
        self.assertNotIn("\r", record["user_agent"])

    def test_normalize_correlation_id_rejects_unsafe_values(self) -> None:
        self.assertEqual(normalize_correlation_id("valid_corr-ID.1"), "valid_corr-ID.1")
        generated = normalize_correlation_id("bad\nheader with spaces!")
        self.assertEqual(len(generated), 32)
        self.assertTrue(generated.isalnum())

    def test_sentinel_missing_enoent_is_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FileLockoutSentinelAdapter(Path(tmp))
            report = adapter.inspect()
            self.assertEqual(report.state, LockoutSentinelState.ABSENT_ENOENT)
            self.assertTrue(report.safe_to_proceed)
            self.assertEqual(report.reason, "EMERGENCY_SENTINEL_ABSENT_SAFE")

    def test_sentinel_corrupt_stale_active_and_unreadable_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runtime_dir = Path(tmp)
            sentinel = runtime_dir / SENTINEL_FILENAME
            adapter = FileLockoutSentinelAdapter(runtime_dir)

            # Corrupt non-JSON
            sentinel.write_text("{broken json", encoding="utf-8")
            corrupt_report = adapter.inspect()
            self.assertEqual(corrupt_report.state, LockoutSentinelState.CORRUPT_SENTINEL)
            self.assertFalse(corrupt_report.safe_to_proceed)
            self.assertEqual(corrupt_report.reason, "EMERGENCY_SENTINEL_CORRUPT")

            # Corrupt wrong schema (missing bool active)
            sentinel.write_text('{"active": "no"}', encoding="utf-8")
            self.assertEqual(adapter.inspect().reason, "EMERGENCY_SENTINEL_CORRUPT")

            # Stale expired sentinel fails closed
            past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
            sentinel.write_text(
                json.dumps({"active": True, "expires_at_utc": past}),
                encoding="utf-8",
            )
            stale_report = adapter.inspect()
            self.assertEqual(stale_report.state, LockoutSentinelState.STALE_SENTINEL)
            self.assertFalse(stale_report.safe_to_proceed)
            self.assertEqual(stale_report.reason, "STALE_EMERGENCY_SENTINEL_PRESENT")

            # Active lockout sentinel fails closed
            future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
            sentinel.write_text(
                json.dumps({"active": True, "expires_at_utc": future}),
                encoding="utf-8",
            )
            active_report = adapter.inspect()
            self.assertEqual(active_report.state, LockoutSentinelState.ACTIVE_LOCKOUT)
            self.assertFalse(active_report.safe_to_proceed)
            self.assertEqual(active_report.reason, "EMERGENCY_LOCKOUT_ACTIVE")

            # Directory colliding with sentinel path -> UNREADABLE_SENTINEL
            sentinel.unlink()
            sentinel.mkdir()
            unreadable_report = adapter.inspect()
            self.assertEqual(unreadable_report.state, LockoutSentinelState.UNREADABLE_SENTINEL)
            self.assertFalse(unreadable_report.safe_to_proceed)
            self.assertEqual(unreadable_report.reason, "EMERGENCY_SENTINEL_UNREADABLE")
