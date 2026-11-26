"""Pure identity, RBAC role/permission, principal, and authorization domain models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AuthMode(StrEnum):
    """Supported authentication provider activation modes during Phase 01.1."""

    DISABLED_FAIL_CLOSED = "disabled_fail_closed"
    DEVELOPMENT_STATIC_TOKENS = "development_static_tokens"


class Role(StrEnum):
    """Approved canonical Phase 00 RBAC roles (FR-AUTH-002)."""

    ADMIN = "Admin"
    SUPPORT_MANAGER = "Support_Manager"
    SUPPORT_AGENT = "Support_Agent"
    CUSTOMER_API = "Customer_API"


class Permission(StrEnum):
    """Granular server-side permissions mapped deterministically from canonical roles."""

    ADMIN_SECURITY_READ = "admin:security:read"
    ADMIN_CONFIG_MANAGE = "admin:config:manage"
    KB_MANAGE = "kb:manage"
    EVAL_RUN = "eval:run"
    TICKET_READ = "ticket:read"
    TICKET_CREATE = "ticket:create"
    TICKET_REVIEW = "ticket:review"
    TICKET_RESOLVE = "ticket:resolve"
    AUDIT_DIFF_READ = "audit:diff:read"
    IDENTITY_SELF_READ = "identity:self:read"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(
        {
            Permission.ADMIN_SECURITY_READ,
            Permission.ADMIN_CONFIG_MANAGE,
            Permission.KB_MANAGE,
            Permission.EVAL_RUN,
            Permission.TICKET_READ,
            Permission.TICKET_REVIEW,
            Permission.TICKET_RESOLVE,
            Permission.AUDIT_DIFF_READ,
            Permission.IDENTITY_SELF_READ,
        }
    ),
    Role.SUPPORT_MANAGER: frozenset(
        {
            Permission.TICKET_READ,
            Permission.TICKET_REVIEW,
            Permission.TICKET_RESOLVE,
            Permission.AUDIT_DIFF_READ,
            Permission.IDENTITY_SELF_READ,
        }
    ),
    Role.SUPPORT_AGENT: frozenset(
        {
            Permission.TICKET_READ,
            Permission.TICKET_REVIEW,
            Permission.TICKET_RESOLVE,
            Permission.IDENTITY_SELF_READ,
        }
    ),
    Role.CUSTOMER_API: frozenset(
        {
            Permission.TICKET_CREATE,
            Permission.TICKET_RESOLVE,
            Permission.IDENTITY_SELF_READ,
        }
    ),
}


def permissions_for_roles(roles: frozenset[Role]) -> frozenset[Permission]:
    """Resolve union of permissions for a role set; empty/unknown yields empty set."""
    resolved: set[Permission] = set()
    for role in roles:
        resolved.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(resolved)


@dataclass(frozen=True, slots=True)
class UserIdentity:
    """Framework-neutral user account identity (non-PII foundation representation)."""

    user_id: str
    username: str
    display_name: str
    is_active: bool = True
    is_service_account: bool = False


@dataclass(frozen=True, slots=True)
class OrganizationIdentity:
    """Canonical tenant/organization descriptor aligned with ASM-07 org_id policy."""

    org_id: str
    display_name: str
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class Membership:
    """Binds a user identity to an organization with authoritative server roles."""

    membership_id: str
    user_id: str
    org_id: str
    roles: frozenset[Role]
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class AuthenticationCredential:
    """Provider-neutral credential container extracted from an inbound request."""

    scheme: str
    secret_token: str


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Explicit authenticated vs anonymous security principal context."""

    principal_id: str | None
    username: str | None
    org_id: str | None
    roles: frozenset[Role]
    permissions: frozenset[Permission]
    auth_method: str
    is_authenticated: bool

    @classmethod
    def anonymous(cls) -> AuthenticatedPrincipal:
        """Return explicit unauthenticated principal with zero roles or permissions."""
        return cls(
            principal_id=None,
            username=None,
            org_id=None,
            roles=frozenset(),
            permissions=frozenset(),
            auth_method="anonymous",
            is_authenticated=False,
        )


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    """Structured server-side authorization & tenant-isolation outcome."""

    allowed: bool
    reason: str
    principal_id: str | None
    required_permission: Permission
    target_org_id: str
    effective_roles: tuple[str, ...]
    denial_category: str | None = None
