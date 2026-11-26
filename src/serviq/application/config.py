"""Fail-closed typed configuration loader and validator for SERVIQ Phase 01.0."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Mapping

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from serviq import PHASE_ID, __version__
from serviq.domain.enums import EnvironmentMode, LogLevel, SecurityIsolationMode
from serviq.domain.errors import ConfigurationError
from serviq.domain.identity import AuthMode

ORG_ID_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$")

UNRESOLVED_ADRS: tuple[str, ...] = (
    "ADR-001",
    "ADR-002",
    "ADR-003",
    "ADR-004",
    "ADR-005",
    "ADR-006",
    "ADR-007",
)

UNRESOLVED_PHASE00_FINDINGS: tuple[str, ...] = (
    "IA-00.14-01",
    "IA-00.14-02",
    "IA-00.14-03",
    "IA-00.14-04",
    "IA-00.14-05",
    "IA-00.14-06",
    "IA-00.14-07",
    "IA-00.14-RESIDUAL-SENTINEL",
    "OD-01",
)

_SETTING_KEYS: tuple[str, ...] = (
    "SERVIQ_ENV",
    "SERVIQ_ORG_ID",
    "SERVIQ_DB_PATH",
    "SERVIQ_RUNTIME_DIR",
    "SERVIQ_DB_TIMEOUT_MS",
    "SERVIQ_HOST",
    "SERVIQ_PORT",
    "SERVIQ_LOG_LEVEL",
    "SERVIQ_SECURITY_PROFILE",
    "SERVIQ_MIGRATIONS_DIR",
    "SERVIQ_AUTH_MODE",
    "SERVIQ_DEV_IDENTITIES_PATH",
)


def _reject_null_bytes(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty or whitespace.")
    if "\x00" in cleaned:
        raise ValueError(f"{field_name} must not contain null bytes.")
    return cleaned


class AppSettings(BaseModel):
    """Immutable validated settings contract failing closed on invalid inputs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    app_name: str = "SERVIQ"
    app_version: str = __version__
    phase: str = PHASE_ID
    environment: EnvironmentMode = Field(...)
    org_id: str = Field(...)
    db_path: str = Field(...)
    runtime_dir: str = Field(default="./var/runtime")
    db_timeout_ms: int = Field(default=5000, ge=100, le=60000)
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: LogLevel = Field(default=LogLevel.INFO)
    security_profile: SecurityIsolationMode = Field(
        default=SecurityIsolationMode.ISOLATED_NONPROD_STUB
    )
    migrations_dir: str = Field(default="./migrations")
    auth_mode: AuthMode = Field(default=AuthMode.DISABLED_FAIL_CLOSED)
    dev_identities_path: str | None = Field(default=None)

    @field_validator("environment", mode="before")
    @classmethod
    def validate_environment(cls, value: Any) -> Any:
        """Disallow production or staging environments in Phase 01.0."""
        if isinstance(value, EnvironmentMode):
            return value
        normalized = str(value).strip().lower()
        if normalized in {"production", "prod", "staging"}:
            raise ValueError(
                "PHASE_01_0_FORBIDS_PRODUCTION_ENVIRONMENT: "
                "only 'development' or 'test' is permitted."
            )
        return normalized

    @field_validator("org_id")
    @classmethod
    def validate_org_id(cls, value: str) -> str:
        """Enforce canonical SERVIQ_ORG_ID regex and delimiter prohibitions."""
        cleaned = _reject_null_bytes(value, "SERVIQ_ORG_ID")
        if "::" in cleaned or "/" in cleaned:
            raise ValueError("SERVIQ_ORG_ID must not contain '::' or '/'.")
        if not ORG_ID_PATTERN.match(cleaned):
            raise ValueError(
                "SERVIQ_ORG_ID must match ^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$."
            )
        return cleaned

    @field_validator("db_path")
    @classmethod
    def validate_db_path(cls, value: str) -> str:
        """Ensure DB path is explicitly provided and free of null bytes."""
        return _reject_null_bytes(value, "SERVIQ_DB_PATH")

    @field_validator("runtime_dir", "host", "migrations_dir")
    @classmethod
    def validate_non_empty_text(cls, value: str, info: Any) -> str:
        """Ensure path and bind string settings are non-empty."""
        return _reject_null_bytes(value, str(info.field_name))

    @field_validator("log_level", mode="before")
    @classmethod
    def validate_log_level(cls, value: Any) -> Any:
        """Normalize log level case before enum coercion."""
        if isinstance(value, LogLevel):
            return value
        return str(value).strip().upper()

    @field_validator("security_profile", mode="before")
    @classmethod
    def validate_security_profile(cls, value: Any) -> Any:
        """Fail closed if anything other than isolated_nonprod_stub is requested."""
        if isinstance(value, SecurityIsolationMode):
            return value
        normalized = str(value).strip().lower()
        if normalized != SecurityIsolationMode.ISOLATED_NONPROD_STUB.value:
            raise ValueError(
                "PHASE_01_0_SECURITY_PROFILE_RESTRICTED: "
                "must equal 'isolated_nonprod_stub'."
            )
        return normalized

    @field_validator("auth_mode", mode="before")
    @classmethod
    def validate_auth_mode(cls, value: Any) -> Any:
        """Normalize auth mode enum strictly."""
        if isinstance(value, AuthMode):
            return value
        return str(value).strip().lower()

    @field_validator("dev_identities_path")
    @classmethod
    def validate_dev_identities_path(cls, value: str | None) -> str | None:
        """Allow empty/unset path or validate non-empty string without null bytes."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if "\x00" in cleaned:
            raise ValueError("SERVIQ_DEV_IDENTITIES_PATH must not contain null bytes.")
        return cleaned

    @model_validator(mode="after")
    def validate_cross_field_rules(self) -> AppSettings:
        """Reject transient :memory: DB in development and dev auth outside isolated nonprod."""
        if (
            self.environment == EnvironmentMode.DEVELOPMENT
            and self.db_path.lower() == ":memory:"
        ):
            raise ValueError(
                "SERVIQ_DB_PATH cannot be ':memory:' in development environment."
            )
        if self.auth_mode == AuthMode.DEVELOPMENT_STATIC_TOKENS and (
            self.environment not in {EnvironmentMode.DEVELOPMENT, EnvironmentMode.TEST}
            or self.security_profile != SecurityIsolationMode.ISOLATED_NONPROD_STUB
        ):
            raise ValueError(
                "DEV_AUTH_DISABLED_IN_PRODUCTION: "
                "development_static_tokens is allowed only in isolated non-production mode."
            )
        return self

    def resolved_db_path(self, base_dir: Path | None = None) -> Path | str:
        """Resolve database file path relative to base_dir unless :memory:."""
        if self.db_path.lower() == ":memory:":
            return ":memory:"
        root = base_dir or Path.cwd()
        candidate = Path(self.db_path)
        return candidate if candidate.is_absolute() else (root / candidate).resolve()

    def resolved_runtime_dir(self, base_dir: Path | None = None) -> Path:
        """Resolve runtime state directory relative to base_dir."""
        root = base_dir or Path.cwd()
        candidate = Path(self.runtime_dir)
        return candidate if candidate.is_absolute() else (root / candidate).resolve()

    def resolved_migrations_dir(self, base_dir: Path | None = None) -> Path:
        """Resolve SQL migrations directory relative to base_dir."""
        root = base_dir or Path.cwd()
        candidate = Path(self.migrations_dir)
        return candidate if candidate.is_absolute() else (root / candidate).resolve()

    def resolved_dev_identities_path(self, base_dir: Path | None = None) -> Path | None:
        """Resolve optional dev identities file path relative to base_dir."""
        if not self.dev_identities_path:
            return None
        root = base_dir or Path.cwd()
        candidate = Path(self.dev_identities_path)
        return candidate if candidate.is_absolute() else (root / candidate).resolve()

    def to_redacted_summary(self) -> dict[str, Any]:
        """Return safe allowlisted non-secret settings metadata for API/CLI output."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "phase": self.phase,
            "environment": self.environment.value,
            "org_id": self.org_id,
            "db_backend": "sqlite_profile_a_nonprod",
            "db_path_configured": bool(self.db_path),
            "db_is_memory": self.db_path.lower() == ":memory:",
            "db_timeout_ms": self.db_timeout_ms,
            "host": self.host,
            "port": self.port,
            "log_level": self.log_level.value,
            "security_profile": self.security_profile.value,
            "auth_mode": self.auth_mode.value,
            "dev_identities_configured": bool(self.dev_identities_path),
            "secrets_loaded": False,
        }


def _collect_raw_env(
    env_mapping: Mapping[str, str] | None,
    env_file: Path | str | None,
    base_dir: Path,
) -> dict[str, str]:
    merged: dict[str, str] = {}
    if env_file is not None:
        env_path = Path(env_file)
        if not env_path.is_absolute():
            env_path = base_dir / env_path
        if env_path.is_file():
            loaded = dotenv_values(env_path, encoding="utf-8")
            for key, val in loaded.items():
                if key in _SETTING_KEYS and val is not None:
                    merged[key] = val

    source = os.environ if env_mapping is None else env_mapping
    for key in _SETTING_KEYS:
        if key in source:
            merged[key] = source[key]
    return merged


def load_settings(
    env_mapping: Mapping[str, str] | None = None,
    env_file: Path | str | None = ".env",
    base_dir: Path | None = None,
) -> AppSettings:
    """Load and strictly validate SERVIQ settings; fail closed on invalid or missing values."""
    root = (base_dir or Path.cwd()).resolve()
    effective_env_file = (
        None if (env_mapping is not None and env_file == ".env") else env_file
    )
    raw = _collect_raw_env(env_mapping, effective_env_file, root)

    payload: dict[str, Any] = {}
    field_map = {
        "SERVIQ_ENV": "environment",
        "SERVIQ_ORG_ID": "org_id",
        "SERVIQ_DB_PATH": "db_path",
        "SERVIQ_RUNTIME_DIR": "runtime_dir",
        "SERVIQ_DB_TIMEOUT_MS": "db_timeout_ms",
        "SERVIQ_HOST": "host",
        "SERVIQ_PORT": "port",
        "SERVIQ_LOG_LEVEL": "log_level",
        "SERVIQ_SECURITY_PROFILE": "security_profile",
        "SERVIQ_MIGRATIONS_DIR": "migrations_dir",
        "SERVIQ_AUTH_MODE": "auth_mode",
        "SERVIQ_DEV_IDENTITIES_PATH": "dev_identities_path",
    }
    for env_key, model_field in field_map.items():
        if env_key in raw:
            payload[model_field] = raw[env_key]

    try:
        return AppSettings(**payload)
    except ValidationError as exc:
        sanitized_issues = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "type": str(err.get("type", "validation_error")),
                "message": str(err.get("msg", "Invalid configuration value.")),
            }
            for err in exc.errors()
        ]
        missing_fields = [
            issue["field"]
            for issue in sanitized_issues
            if issue["type"] == "missing"
        ]
        summary = (
            f"Configuration validation failed ({len(sanitized_issues)} error(s))"
            + (f"; missing: {', '.join(missing_fields)}" if missing_fields else "")
            + "."
        )
        raise ConfigurationError(summary, details={"issues": sanitized_issues}) from exc
