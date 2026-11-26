"""Graceful lifecycle and shutdown coordinator for SERVIQ Phase 01.0."""

from __future__ import annotations

import logging
import signal
import threading
from typing import Callable

from serviq.application.logging_setup import log_event


class RuntimeLifecycleManager:
    """Coordinates idempotent resource cleanup on graceful shutdown."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger
        self._callbacks: list[tuple[str, Callable[[], None]]] = []
        self._lock = threading.Lock()
        self._shutdown_triggered = False

    def register_shutdown_hook(self, name: str, callback: Callable[[], None]) -> None:
        """Register cleanup callback executed once during shutdown."""
        with self._lock:
            self._callbacks.append((name, callback))

    @property
    def is_shutting_down(self) -> bool:
        """Return whether graceful shutdown has started."""
        with self._lock:
            return self._shutdown_triggered

    def shutdown(self, *, reason: str = "requested") -> None:
        """Execute all registered shutdown hooks in LIFO order, idempotently."""
        with self._lock:
            if self._shutdown_triggered:
                return
            self._shutdown_triggered = True
            hooks = list(reversed(self._callbacks))

        log_event(
            self._logger,
            logging.INFO,
            "Graceful shutdown started.",
            event="shutdown_started",
            reason=reason,
            hook_count=len(hooks),
        )
        for name, callback in hooks:
            try:
                callback()
            except Exception as exc:  # pragma: no cover - defensive shutdown guard
                log_event(
                    self._logger,
                    logging.ERROR,
                    f"Shutdown hook failed: {name}",
                    event="shutdown_hook_error",
                    hook_name=name,
                    error_type=type(exc).__name__,
                )
        log_event(
            self._logger,
            logging.INFO,
            "Graceful shutdown completed.",
            event="shutdown_completed",
            reason=reason,
        )

    def install_signal_handlers(self) -> dict[int, object]:
        """Install SIGINT/SIGTERM handlers triggering graceful shutdown."""
        previous: dict[int, object] = {}

        def _handle(signum: int, _frame: object) -> None:
            self.shutdown(reason=f"signal_{signum}")

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                previous[sig] = signal.getsignal(sig)
                signal.signal(sig, _handle)
            except (ValueError, OSError):
                continue
        return previous
