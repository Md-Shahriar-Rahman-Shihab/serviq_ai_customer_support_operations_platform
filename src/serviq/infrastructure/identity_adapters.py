"""Provider-neutral in-memory identity repositories and dev-only auth adapter."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from serviq.application.config import AppSettings
from serviq.domain.enums import EnvironmentMode, SecurityIsolationMode
from serviq.domain.errors import (
    AuthenticationError,
    ConfigurationError,
    IdentityProviderUnavailableError,
    SecurityGateError,
)
from serviq.domain.identity import (
    AuthenticatedPrincipal,
    AuthenticationCredential,
    AuthMode,
    Membership,
    OrganizationIdentity,
    Role,
    UserIdentity,
    permissions_for_roles,
)


def hash_dev_token(raw_token: str) -> str:
    """Compute canonical SHA-256 hex digest for development bearer tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _parse_utc(raw_timestamp: str | None) -> datetime | None:
    if raw_timestamp is None:
        return None
    normalized = raw_timestamp.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class DevTokenCredential:
    """Hashed development-only bearer credential (never persists plaintext secret)."""

    token_id: str
    token_sha256: str
    user_id: str
    org_id: str
    expires_at_utc: str | None = None
    revoked: bool = False


class InMemoryUserRepository:
    """Isolated non-PII user repository adapter for development and testing."""

    def __init__(self, users: Iterable[UserIdentity] = ()) -> None:
        self._users: dict[str, UserIdentity] = {u.user_id: u for u in users}

    def get_by_id(self, user_id: str) -> UserIdentity | None:
        """Look up user by canonical ID."""
        return self._users.get(user_id)


class InMemoryOrganizationRepository:
    """Isolated organization repository adapter for development and testing."""

    def __init__(self, orgs: Iterable[OrganizationIdentity] = ()) -> None:
        self._orgs: dict[str, OrganizationIdentity] = {o.org_id: o for o in orgs}

    def get_by_id(self, org_id: str) -> OrganizationIdentity | None:
        """Look up organization by canonical org_id."""
        return self._orgs.get(org_id)


class InMemoryMembershipRepository:
    """Isolated membership and role assignment store for development and testing."""

    def __init__(self, memberships: Iterable[Membership] = ()) -> None:
        self._by_key: dict[tuple[str, str], Membership] = {
            (m.user_id, m.org_id): m for m in memberships
        }

    def get_membership(self, user_id: str, org_id: str) -> Membership | None:
        """Look up user membership within target organization."""
        return self._by_key.get((user_id, org_id))

    def list_for_user(self, user_id: str) -> tuple[Membership, ...]:
        """List all memberships bound to user_id."""
        return tuple(m for (uid, _), m in self._by_key.items() if uid == user_id)


class InMemoryDevTokenRepository:
    """Stores development bearer token hashes safely for isolated testing/dev runs."""

    def __init__(self, credentials: Iterable[DevTokenCredential] = ()) -> None:
        self._credentials: tuple[DevTokenCredential, ...] = tuple(credentials)

    def match_token_digest(self, supplied_sha256: str) -> DevTokenCredential | None:
        """Perform full constant-time scan against registered SHA-256 digests."""
        matched: DevTokenCredential | None = None
        for cred in self._credentials:
            if hmac.compare_digest(cred.token_sha256.lower(), supplied_sha256.lower()):
                matched = cred
        return matched


class DisabledFailClosedAuthProvider:
    """Default Phase 01.1 fail-closed provider when no IdP has been approved or enabled."""

    def is_configured(self) -> bool:
        """Always False; forces 503 fail-closed when auth verification is needed."""
        return False

    def provider_name(self) -> str:
        """Return safe identifier."""
        return AuthMode.DISABLED_FAIL_CLOSED.value

    def authenticate(
        self, _credential: AuthenticationCredential
    ) -> AuthenticatedPrincipal:
        """Fail closed unconditionally."""
        raise IdentityProviderUnavailableError(
            "Authentication provider is disabled/unconfigured (fail closed)."
        )


class DevelopmentStaticAuthProvider:
    """Isolated non-production bearer token verifier; refused outside development/test."""

    def __init__(
        self,
        settings: AppSettings,
        *,
        user_repo: InMemoryUserRepository,
        membership_repo: InMemoryMembershipRepository,
        token_repo: InMemoryDevTokenRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._settings = settings
        self._user_repo = user_repo
        self._membership_repo = membership_repo
        self._token_repo = token_repo
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._assert_nonprod_isolation()

    def _assert_nonprod_isolation(self) -> None:
        env_raw = str(self._settings.environment.value).lower()
        if env_raw not in {EnvironmentMode.DEVELOPMENT.value, EnvironmentMode.TEST.value}:
            raise SecurityGateError(
                "DEV_AUTH_DISABLED_IN_PRODUCTION: development auth adapter is blocked outside development/test."
            )
        if self._settings.security_profile != SecurityIsolationMode.ISOLATED_NONPROD_STUB:
            raise SecurityGateError(
                "DEV_AUTH_REQUIRES_ISOLATED_STUB_PROFILE."
            )
        if self._settings.auth_mode != AuthMode.DEVELOPMENT_STATIC_TOKENS:
            raise SecurityGateError(
                "Development auth adapter invoked while auth_mode != development_static_tokens."
            )

    def is_configured(self) -> bool:
        """Return True strictly inside allowed isolated non-production environments."""
        self._assert_nonprod_isolation()
        return True

    def provider_name(self) -> str:
        """Return stable non-secret identifier."""
        return "development_static_tokens_isolated"

    def authenticate(
        self, credential: AuthenticationCredential
    ) -> AuthenticatedPrincipal:
        """Verify Bearer SHA-256 token hash, expiry, active account, and resolve server roles."""
        self._assert_nonprod_isolation()

        if credential.scheme.lower() != "bearer" or not credential.secret_token:
            raise AuthenticationError(
                "Invalid authentication credential scheme.",
                code="AUTH_INVALID_CREDENTIALS",
            )

        supplied_digest = hash_dev_token(credential.secret_token)
        token_record = self._token_repo.match_token_digest(supplied_digest)
        if token_record is None or token_record.revoked:
            raise AuthenticationError(
                "Invalid authentication credentials.",
                code="AUTH_INVALID_CREDENTIALS",
            )

        if token_record.expires_at_utc is not None:
            expires_at = _parse_utc(token_record.expires_at_utc)
            if expires_at is None:
                raise AuthenticationError(
                    "Invalid credential expiration metadata.",
                    code="AUTH_INVALID_CREDENTIALS",
                )
            if expires_at <= self._clock().astimezone(timezone.utc):
                raise AuthenticationError(
                    "Authentication token has expired.",
                    code="AUTH_TOKEN_EXPIRED",
                )

        user = self._user_repo.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError(
                "Invalid authentication credentials.",
                code="AUTH_INVALID_CREDENTIALS",
            )

        membership = self._membership_repo.get_membership(
            user.user_id, token_record.org_id
        )
        roles = membership.roles if (membership is not None and membership.is_active) else frozenset()
        permissions = permissions_for_roles(roles)
        return AuthenticatedPrincipal(
            principal_id=user.user_id,
            username=user.username,
            org_id=token_record.org_id,
            roles=roles,
            permissions=permissions,
            auth_method=self.provider_name(),
            is_authenticated=True,
        )


@dataclass(frozen=True, slots=True)
class DevIdentityBundle:
    """In-memory identity store bundle constructed for dev/test runtime."""

    user_repo: InMemoryUserRepository
    org_repo: InMemoryOrganizationRepository
    membership_repo: InMemoryMembershipRepository
    token_repo: InMemoryDevTokenRepository


def load_dev_identity_bundle_from_file(path: Path) -> DevIdentityBundle:
    """Load hashed non-production dev identities JSON cleanly; fail closed on errors."""
    if not path.is_file():
        raise ConfigurationError(
            f"SERVIQ_DEV_IDENTITIES_PATH does not exist: {path.name}"
        )
    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise ConfigurationError(
            f"Failed to parse dev identities file: {type(exc).__name__}"
        ) from exc

    if not isinstance(raw, dict):
        raise ConfigurationError("Dev identities payload must be a JSON object.")

    try:
        users = [
            UserIdentity(
                user_id=str(item["user_id"]),
                username=str(item["username"]),
                display_name=str(item.get("display_name", item["username"])),
                is_active=bool(item.get("is_active", True)),
                is_service_account=bool(item.get("is_service_account", False)),
            )
            for item in raw.get("users", [])
        ]
        orgs = [
            OrganizationIdentity(
                org_id=str(item["org_id"]),
                display_name=str(item.get("display_name", item["org_id"])),
                is_active=bool(item.get("is_active", True)),
            )
            for item in raw.get("organizations", [])
        ]
        memberships = [
            Membership(
                membership_id=str(item["membership_id"]),
                user_id=str(item["user_id"]),
                org_id=str(item["org_id"]),
                roles=frozenset(Role(str(r)) for r in item.get("roles", [])),
                is_active=bool(item.get("is_active", True)),
            )
            for item in raw.get("memberships", [])
        ]
        tokens = [
            DevTokenCredential(
                token_id=str(item["token_id"]),
                token_sha256=str(item["token_sha256"]),
                user_id=str(item["user_id"]),
                org_id=str(item["org_id"]),
                expires_at_utc=(
                    str(item["expires_at_utc"])
                    if item.get("expires_at_utc") is not None
                    else None
                ),
                revoked=bool(item.get("revoked", False)),
            )
            for item in raw.get("tokens", [])
        ]
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError(
            f"Invalid dev identity entry: {type(exc).__name__}"
        ) from exc

    return DevIdentityBundle(
        user_repo=InMemoryUserRepository(users),
        org_repo=InMemoryOrganizationRepository(orgs),
        membership_repo=InMemoryMembershipRepository(memberships),
        token_repo=InMemoryDevTokenRepository(tokens),
    )
