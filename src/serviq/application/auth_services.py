"""Fail-closed authentication, tenant isolation, and RBAC authorization services."""

from __future__ import annotations

import logging
from typing import Mapping

from serviq.application.config import ORG_ID_PATTERN, AppSettings
from serviq.application.logging_setup import log_event
from serviq.domain.errors import (
    AuthenticationError,
    AuthorizationError,
    IdentityProviderUnavailableError,
)
from serviq.domain.identity import (
    AuthenticatedPrincipal,
    AuthenticationCredential,
    AuthorizationDecision,
    OrganizationIdentity,
    Permission,
    permissions_for_roles,
)
from serviq.domain.ports import (
    AuthenticationProviderPort,
    MembershipRepositoryPort,
    OrganizationRepositoryPort,
)

SPOOFING_IDENTITY_HEADERS: frozenset[str] = frozenset(
    {
        "x-user-id",
        "x-acting-user",
        "x-forwarded-user",
        "x-authenticated-user",
        "x-remote-user",
        "x-tenant-id",
        "x-org-id",
    }
)


def _lowercase_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    if not headers:
        return {}
    return {str(k).strip().lower(): str(v) for k, v in headers.items()}


def _has_spoof_headers(lower_headers: Mapping[str, str]) -> tuple[str, ...]:
    return tuple(sorted(name for name in SPOOFING_IDENTITY_HEADERS if name in lower_headers))


class AuthenticationService:
    """Verifies who is making the request; fails closed on missing or spoofed proofs."""

    def __init__(
        self,
        provider: AuthenticationProviderPort,
        logger: logging.Logger,
    ) -> None:
        self._provider = provider
        self._logger = logger

    def authenticate_request(
        self,
        authorization_header: str | None,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> AuthenticatedPrincipal:
        """Authenticate an inbound request; never accept raw user IDs as proof."""
        lower_headers = _lowercase_headers(headers)
        spoof_headers = _has_spoof_headers(lower_headers)

        if authorization_header is None or not authorization_header.strip():
            if spoof_headers:
                log_event(
                    self._logger,
                    logging.WARNING,
                    "Rejected unauthenticated request attempting client identity assertion.",
                    event="auth_untrusted_client_assertion",
                    rejected_headers=list(spoof_headers),
                )
                raise AuthenticationError(
                    "Client-supplied identity headers are not valid authentication proof.",
                    code="UNTRUSTED_IDENTITY_ASSERTION",
                )
            raise AuthenticationError(
                "Authentication credentials are required.",
                code="UNAUTHENTICATED",
            )

        if spoof_headers:
            log_event(
                self._logger,
                logging.WARNING,
                "Rejected request supplying disallowed identity/tenant override headers.",
                event="auth_spoof_header_rejected",
                rejected_headers=list(spoof_headers),
            )
            raise AuthorizationError(
                "Client-supplied identity or tenant override headers are forbidden.",
                code="IDENTITY_SPOOFING_REJECTED",
            )

        if not self._provider.is_configured():
            log_event(
                self._logger,
                logging.ERROR,
                "Authentication attempted while no identity provider is configured.",
                event="auth_provider_unavailable",
                provider=self._provider.provider_name(),
            )
            raise IdentityProviderUnavailableError(
                "Identity provider is unavailable or disabled (fail closed)."
            )

        credential = self._parse_authorization_header(authorization_header)
        return self._provider.authenticate(credential)

    @staticmethod
    def _parse_authorization_header(raw_header: str) -> AuthenticationCredential:
        parts = raw_header.strip().split(None, 1)
        if len(parts) != 2:
            raise AuthenticationError(
                "Malformed Authorization header; expected 'Bearer <token>'.",
                code="AUTH_INVALID_CREDENTIALS",
            )
        scheme, token = parts[0], parts[1].strip()
        if scheme.lower() != "bearer" or not token or any(ch.isspace() for ch in token):
            raise AuthenticationError(
                "Unsupported or malformed Bearer credential.",
                code="AUTH_INVALID_CREDENTIALS",
            )
        return AuthenticationCredential(scheme="Bearer", secret_token=token)


class TenantIsolationService:
    """Enforces single-organization and membership tenant boundaries (ASM-07)."""

    def __init__(
        self,
        settings: AppSettings,
        org_repo: OrganizationRepositoryPort,
        membership_repo: MembershipRepositoryPort,
        logger: logging.Logger,
    ) -> None:
        self._settings = settings
        self._org_repo = org_repo
        self._membership_repo = membership_repo
        self._logger = logger

    def enforce_tenant_access(
        self,
        principal: AuthenticatedPrincipal,
        *,
        target_org_id: str | None = None,
    ) -> OrganizationIdentity:
        """Verify principal has active membership inside active target organization."""
        if not principal.is_authenticated or not principal.principal_id:
            raise AuthenticationError(
                "Authenticated principal required for tenant resolution.",
                code="UNAUTHENTICATED",
            )

        effective_target = (
            self._settings.org_id if target_org_id is None else target_org_id.strip()
        )
        if not ORG_ID_PATTERN.match(effective_target):
            raise AuthorizationError(
                "Invalid target organization identifier.",
                code="TENANT_ISOLATION_VIOLATION",
            )

        # Phase 01 ASM-07 deploys strictly scoped to configured SERVIQ_ORG_ID.
        if effective_target != self._settings.org_id or principal.org_id != effective_target:
            log_event(
                self._logger,
                logging.WARNING,
                "Blocked cross-tenant access attempt.",
                event="tenant_isolation_denied",
                principal_id=principal.principal_id,
                principal_org_id=principal.org_id,
                target_org_id=effective_target,
                configured_org_id=self._settings.org_id,
            )
            raise AuthorizationError(
                "Cross-tenant access denied.",
                code="TENANT_ISOLATION_VIOLATION",
                details={"target_org_id": effective_target},
            )

        org = self._org_repo.get_by_id(effective_target)
        if org is None or not org.is_active:
            raise AuthorizationError(
                "Target organization is inactive or unavailable.",
                code="TENANT_ISOLATION_VIOLATION",
            )

        membership = self._membership_repo.get_membership(
            principal.principal_id, effective_target
        )
        if membership is None or not membership.is_active:
            log_event(
                self._logger,
                logging.WARNING,
                "Blocked request without active tenant membership.",
                event="tenant_membership_denied",
                principal_id=principal.principal_id,
                target_org_id=effective_target,
            )
            raise AuthorizationError(
                "Active organization membership required.",
                code="TENANT_ISOLATION_VIOLATION",
            )

        return org


class AuthorizationService:
    """Centralized server-side RBAC + tenant-isolation policy enforcement (deny-by-default)."""

    def __init__(
        self,
        settings: AppSettings,
        tenant_service: TenantIsolationService,
        logger: logging.Logger,
    ) -> None:
        self._settings = settings
        self._tenant_service = tenant_service
        self._logger = logger

    def evaluate(
        self,
        principal: AuthenticatedPrincipal,
        required_permission: Permission,
        *,
        target_org_id: str | None = None,
    ) -> AuthorizationDecision:
        """Compute explicit allow/deny decision without raising AuthorizationError."""
        effective_target = (
            self._settings.org_id if target_org_id is None else target_org_id.strip()
        )
        roles_tuple = tuple(sorted(role.value for role in principal.roles))

        if not principal.is_authenticated or not principal.principal_id:
            return AuthorizationDecision(
                allowed=False,
                reason="UNAUTHENTICATED",
                principal_id=None,
                required_permission=required_permission,
                target_org_id=effective_target,
                effective_roles=(),
                denial_category="UNAUTHENTICATED",
            )

        try:
            self._tenant_service.enforce_tenant_access(
                principal, target_org_id=effective_target
            )
        except AuthorizationError as exc:
            return AuthorizationDecision(
                allowed=False,
                reason=exc.code,
                principal_id=principal.principal_id,
                required_permission=required_permission,
                target_org_id=effective_target,
                effective_roles=roles_tuple,
                denial_category="TENANT_ISOLATION_VIOLATION",
            )

        effective_permissions = permissions_for_roles(principal.roles)
        if required_permission not in effective_permissions:
            return AuthorizationDecision(
                allowed=False,
                reason="FORBIDDEN_INSUFFICIENT_ROLE",
                principal_id=principal.principal_id,
                required_permission=required_permission,
                target_org_id=effective_target,
                effective_roles=roles_tuple,
                denial_category="PERMISSION_DENIED",
            )

        return AuthorizationDecision(
            allowed=True,
            reason="ALLOWED",
            principal_id=principal.principal_id,
            required_permission=required_permission,
            target_org_id=effective_target,
            effective_roles=roles_tuple,
            denial_category=None,
        )

    def authorize_required(
        self,
        principal: AuthenticatedPrincipal,
        required_permission: Permission,
        *,
        target_org_id: str | None = None,
    ) -> AuthorizationDecision:
        """Enforce deny-by-default authorization server-side; raise 401/403 on deny."""
        decision = self.evaluate(
            principal,
            required_permission,
            target_org_id=target_org_id,
        )
        if not decision.allowed:
            if decision.denial_category == "UNAUTHENTICATED":
                raise AuthenticationError(
                    "Authentication credentials are required.",
                    code="UNAUTHENTICATED",
                )
            log_event(
                self._logger,
                logging.WARNING,
                "Authorization denied.",
                event="authorization_denied",
                principal_id=decision.principal_id,
                required_permission=required_permission.value,
                target_org_id=decision.target_org_id,
                denial_category=decision.denial_category,
                reason=decision.reason,
            )
            raise AuthorizationError(
                f"Access denied for permission '{required_permission.value}'.",
                code=decision.reason,
                details={
                    "required_permission": required_permission.value,
                    "target_org_id": decision.target_org_id,
                    "denial_category": decision.denial_category,
                },
            )
        return decision
