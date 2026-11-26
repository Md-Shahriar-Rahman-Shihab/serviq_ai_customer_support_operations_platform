"""CLI entrypoint for SERVIQ Phase 01.0 operational and developer tasks."""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
import threading
from typing import Sequence

from werkzeug.serving import make_server

from serviq.application.config import load_settings
from serviq.application.logging_setup import log_event
from serviq.container import build_container
from serviq.domain.errors import ServiqError
from serviq.presentation.http_app import create_app


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _cmd_check_config() -> int:
    settings = load_settings()
    _print_json({"status": "VALID", "config": settings.to_redacted_summary()})
    return 0


def _cmd_migrate(action: str) -> int:
    settings = load_settings()
    container = build_container(settings)
    try:
        if action == "status":
            status = container.migration_service.get_status()
            _print_json(
                {
                    "integrity_ok": status.integrity_ok,
                    "error_reason": status.error_reason,
                    "applied": [dataclasses.asdict(rec) for rec in status.applied],
                    "pending": list(status.pending),
                }
            )
            return 0 if status.integrity_ok else 1

        applied = container.migration_service.apply_pending()
        _print_json(
            {
                "status": "SYNCHRONIZED",
                "newly_applied": [dataclasses.asdict(rec) for rec in applied],
            }
        )
        return 0
    finally:
        container.close()


def _cmd_serve(auto_migrate: bool) -> int:
    settings = load_settings()
    container = build_container(settings)
    stop_event = threading.Event()

    try:
        if not container.db.ping():
            raise ServiqError(
                "Database connectivity check failed on startup.",
                code="DATABASE_UNAVAILABLE",
                http_status=503,
            )

        if auto_migrate:
            container.migration_service.apply_pending()

        app = create_app(container)
        server = make_server(settings.host, settings.port, app, threaded=True)
        actual_port = int(server.server_port)
        container.lifecycle.register_shutdown_hook("http_server_close", server.server_close)
        container.lifecycle.register_shutdown_hook("http_server_stop", server.shutdown)
        container.lifecycle.install_signal_handlers()

        serve_thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.25},
            name="serviq-http-server",
            daemon=True,
        )
        serve_thread.start()

        log_event(
            container.logger,
            logging.INFO,
            f"SERVIQ listening on http://{settings.host}:{actual_port}",
            event="server_started",
            host=settings.host,
            port=actual_port,
            environment=settings.environment.value,
            security_profile=settings.security_profile.value,
        )

        while serve_thread.is_alive() and not container.lifecycle.is_shutting_down:
            if stop_event.wait(timeout=0.3):
                break
        return 0
    except KeyboardInterrupt:
        log_event(
            container.logger,
            logging.INFO,
            "KeyboardInterrupt received; initiating shutdown.",
            event="keyboard_interrupt",
        )
        return 0
    finally:
        container.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serviq",
        description="SERVIQ Phase 01.0 foundation CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check-config", help="Validate environment settings fail-closed.")

    migrate_parser = sub.add_parser("migrate", help="Inspect or run SQL migrations.")
    migrate_parser.add_argument(
        "action",
        choices=("status", "up"),
        help="Check migration state ('status') or apply pending migrations ('up').",
    )

    serve_parser = sub.add_parser("serve", help="Run the HTTP foundation server.")
    serve_parser.add_argument(
        "--auto-migrate",
        action="store_true",
        help="Apply pending SQL migrations automatically before binding HTTP port.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit code."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "check-config":
            return _cmd_check_config()
        if args.command == "migrate":
            return _cmd_migrate(str(args.action))
        if args.command == "serve":
            return _cmd_serve(bool(args.auto_migrate))
        parser.print_help()
        return 2
    except ServiqError as exc:
        err_payload = {
            "status": "FAILED",
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        }
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
