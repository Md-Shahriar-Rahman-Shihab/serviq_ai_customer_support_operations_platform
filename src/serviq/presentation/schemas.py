"""Pydantic API DTO schemas and OpenAPI 3.1 specification builder."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResponseMeta(BaseModel):
    """Consistent metadata block attached to every HTTP response."""

    correlation_id: str
    api_version: str = "v1"
    timestamp_utc: str


class ApiErrorDetail(BaseModel):
    """Structured error object returned for 4xx/5xx/503 responses."""

    code: str
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    """Standard error envelope across all SERVIQ API endpoints."""

    error: ApiErrorDetail
    meta: ResponseMeta


class LivenessData(BaseModel):
    """Payload describing process liveness."""

    status: str
    service: str
    version: str
    phase: str
    environment: str
    timestamp_utc: str


class LivenessResponse(BaseModel):
    """Liveness endpoint response envelope."""

    status: str
    data: LivenessData
    meta: ResponseMeta


class ComponentCheckSchema(BaseModel):
    """Serialized state of a single dependency or security port probe."""

    name: str
    category: str
    healthy: bool
    operational: bool
    state: str
    reason: str
    details: dict[str, Any] = Field(default_factory=dict)


class ReadinessData(BaseModel):
    """Aggregated live fail-closed readiness breakdown."""

    status: str
    is_ready: bool
    reason: str
    checks: list[ComponentCheckSchema]
    unresolved_governance_gates: list[str]
    evaluated_at_utc: str


class ReadinessResponse(BaseModel):
    """Readiness probe envelope for GET /health/ready."""

    status: str
    reason: str
    data: ReadinessData
    error: ApiErrorDetail | None = None
    meta: ResponseMeta


class SystemInfoData(BaseModel):
    """Non-secret runtime and governance boundary information."""

    service_name: str
    version: str
    phase: str
    environment: str
    org_id: str
    storage_adapter: str
    security_isolation_mode: str
    unresolved_adrs: list[str]
    unresolved_audit_findings: list[str]


class SystemInfoResponse(BaseModel):
    """Envelope for GET /api/v1/system/info."""

    status: str = "OK"
    data: SystemInfoData
    meta: ResponseMeta


class ConfigSummaryData(BaseModel):
    """Redacted non-secret environment configuration summary."""

    app_name: str
    app_version: str
    phase: str
    environment: str
    org_id: str
    db_backend: str
    db_path_configured: bool
    db_is_memory: bool
    db_timeout_ms: int
    host: str
    port: int
    log_level: str
    security_profile: str
    auth_mode: str
    dev_identities_configured: bool
    secrets_loaded: bool


class ConfigSummaryResponse(BaseModel):
    """Envelope for GET /api/v1/system/config-summary."""

    status: str = "OK"
    data: ConfigSummaryData
    meta: ResponseMeta


class DependenciesSummaryData(BaseModel):
    """Aggregated isolated dependency status overview."""

    ready: bool
    overall_status: str
    reason: str
    operational_count: int
    non_operational_count: int
    checks: list[ComponentCheckSchema]


class DependenciesResponse(BaseModel):
    """Envelope for GET /api/v1/system/dependencies."""

    status: str = "OK"
    data: DependenciesSummaryData
    meta: ResponseMeta


class ValidationProbeRequest(BaseModel):
    """Inbound payload validating API schema enforcement (rejects extra fields)."""

    model_config = ConfigDict(extra="forbid")

    probe_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    echo_message: str = Field(..., min_length=1, max_length=256)
    check_only: bool = Field(default=True)


class ValidationProbeData(BaseModel):
    """Echo response confirming valid strict schema validation."""

    accepted: bool
    probe_id: str
    echo_message: str
    check_only: bool


class ValidationProbeResponse(BaseModel):
    """Envelope for POST /api/v1/system/validation-probe."""

    status: str = "OK"
    data: ValidationProbeData
    meta: ResponseMeta


class IdentityPrincipalData(BaseModel):
    """Non-secret authenticated principal metadata exposed by /api/v1/identity/me."""

    principal_id: str
    username: str
    org_id: str
    roles: list[str]
    permissions: list[str]
    auth_method: str
    is_authenticated: bool


class IdentityMeResponse(BaseModel):
    """Envelope for GET /api/v1/identity/me."""

    status: str = "OK"
    data: IdentityPrincipalData
    meta: ResponseMeta


class AuthorizeCheckRequest(BaseModel):
    """Request DTO for server-side permission and tenant policy verification."""

    model_config = ConfigDict(extra="forbid")

    permission: str = Field(..., min_length=3, max_length=64)
    target_org_id: str | None = Field(default=None, min_length=1, max_length=64)
    enforce: bool = Field(default=True)


class AuthorizationDecisionData(BaseModel):
    """Serialized server-side authorization decision outcome."""

    allowed: bool
    reason: str
    principal_id: str | None
    required_permission: str
    target_org_id: str
    effective_roles: list[str]
    denial_category: str | None = None


class AuthorizeCheckResponse(BaseModel):
    """Envelope for POST /api/v1/identity/authorize-check."""

    status: str = "OK"
    data: AuthorizationDecisionData
    meta: ResponseMeta


class TenantProbeRequest(BaseModel):
    """Request DTO testing tenant-isolated protected operations."""

    model_config = ConfigDict(extra="forbid")

    org_id: str = Field(..., min_length=1, max_length=64)
    action: str = Field(..., pattern=r"^(read|create)$")


class TenantProbeData(BaseModel):
    """Outcome of tenant-isolated protected resource probe."""

    granted: bool
    org_id: str
    action: str
    principal_id: str


class TenantProbeResponse(BaseModel):
    """Envelope for POST /api/v1/ops/tenant-probe."""

    status: str = "OK"
    data: TenantProbeData
    meta: ResponseMeta


def _collect_component_schemas() -> dict[str, Any]:
    models: tuple[type[BaseModel], ...] = (
        ResponseMeta,
        ApiErrorDetail,
        ErrorEnvelope,
        LivenessData,
        LivenessResponse,
        ComponentCheckSchema,
        ReadinessData,
        ReadinessResponse,
        SystemInfoData,
        SystemInfoResponse,
        ConfigSummaryData,
        ConfigSummaryResponse,
        DependenciesSummaryData,
        DependenciesResponse,
        ValidationProbeRequest,
        ValidationProbeData,
        ValidationProbeResponse,
        IdentityPrincipalData,
        IdentityMeResponse,
        AuthorizeCheckRequest,
        AuthorizationDecisionData,
        AuthorizeCheckResponse,
        TenantProbeRequest,
        TenantProbeData,
        TenantProbeResponse,
    )
    schemas: dict[str, Any] = {}
    for model in models:
        raw = model.model_json_schema(ref_template="#/components/schemas/{model}")
        defs = raw.pop("$defs", {})
        for def_name, def_schema in defs.items():
            schemas.setdefault(def_name, def_schema)
        schemas[model.__name__] = raw
    return schemas


def _json_response_ref(schema_name: str, description: str) -> dict[str, Any]:
    return {
        "description": description,
        "content": {
            "application/json": {
                "schema": {"$ref": f"#/components/schemas/{schema_name}"}
            }
        },
    }


def build_openapi_document(version: str) -> dict[str, Any]:
    """Generate a deterministic OpenAPI 3.1.0 specification from Pydantic schemas."""
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "SERVIQ Foundation API (Phase 01.0)",
            "version": version,
            "description": (
                "Non-production Phase 01.0 implementation foundation exposing "
                "liveness, fail-closed readiness, system metadata, and schema validation."
            ),
        },
        "paths": {
            "/health/live": {
                "get": {
                    "summary": "Liveness probe",
                    "operationId": "getHealthLive",
                    "responses": {
                        "200": _json_response_ref("LivenessResponse", "Process is alive.")
                    },
                }
            },
            "/health/ready": {
                "get": {
                    "summary": "Fail-closed readiness probe (TTL=0ms)",
                    "operationId": "getHealthReady",
                    "responses": {
                        "200": _json_response_ref("ReadinessResponse", "All checks operational."),
                        "503": _json_response_ref(
                            "ReadinessResponse",
                            "Fail-closed: storage, sentinel, or isolated security deps unavailable.",
                        ),
                    },
                }
            },
            "/api/v1/system/info": {
                "get": {
                    "summary": "Foundation metadata and unresolved governance boundaries",
                    "operationId": "getSystemInfo",
                    "responses": {
                        "200": _json_response_ref("SystemInfoResponse", "System metadata.")
                    },
                }
            },
            "/api/v1/system/config-summary": {
                "get": {
                    "summary": "Redacted non-secret runtime settings summary",
                    "operationId": "getConfigSummary",
                    "responses": {
                        "200": _json_response_ref("ConfigSummaryResponse", "Redacted config.")
                    },
                }
            },
            "/api/v1/system/dependencies": {
                "get": {
                    "summary": "Live dependency and isolated port inventory",
                    "operationId": "getDependencies",
                    "responses": {
                        "200": _json_response_ref("DependenciesResponse", "Dependency status.")
                    },
                }
            },
            "/api/v1/system/validation-probe": {
                "post": {
                    "summary": "Strict JSON request validation probe",
                    "operationId": "postValidationProbe",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ValidationProbeRequest"}
                            }
                        },
                    },
                    "responses": {
                        "200": _json_response_ref("ValidationProbeResponse", "Payload accepted."),
                        "400": _json_response_ref("ErrorEnvelope", "Malformed JSON body."),
                        "422": _json_response_ref("ErrorEnvelope", "Schema validation failed."),
                    },
                }
            },
            "/api/v1/identity/me": {
                "get": {
                    "summary": "Return authenticated caller principal, roles, and permissions",
                    "operationId": "getIdentityMe",
                    "responses": {
                        "200": _json_response_ref("IdentityMeResponse", "Authenticated principal."),
                        "401": _json_response_ref("ErrorEnvelope", "Authentication missing/invalid."),
                        "403": _json_response_ref("ErrorEnvelope", "Tenant/spoofing policy denied."),
                        "503": _json_response_ref("ErrorEnvelope", "Identity provider unavailable."),
                    },
                }
            },
            "/api/v1/identity/authorize-check": {
                "post": {
                    "summary": "Server-side RBAC + tenant-isolation policy evaluation",
                    "operationId": "postAuthorizeCheck",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/AuthorizeCheckRequest"}
                            }
                        },
                    },
                    "responses": {
                        "200": _json_response_ref("AuthorizeCheckResponse", "Decision computed."),
                        "401": _json_response_ref("ErrorEnvelope", "Unauthenticated."),
                        "403": _json_response_ref("ErrorEnvelope", "Forbidden / cross-tenant denied."),
                        "422": _json_response_ref("ErrorEnvelope", "Validation error."),
                    },
                }
            },
            "/api/v1/admin/security-status": {
                "get": {
                    "summary": "Admin-restricted security boundary status",
                    "operationId": "getAdminSecurityStatus",
                    "responses": {
                        "200": _json_response_ref("SystemInfoResponse", "Admin status."),
                        "401": _json_response_ref("ErrorEnvelope", "Unauthenticated."),
                        "403": _json_response_ref("ErrorEnvelope", "Admin role required."),
                    },
                }
            },
            "/api/v1/ops/workbench-access": {
                "get": {
                    "summary": "Support agent/manager/admin workbench capability check",
                    "operationId": "getWorkbenchAccess",
                    "responses": {
                        "200": _json_response_ref("AuthorizeCheckResponse", "Access granted."),
                        "401": _json_response_ref("ErrorEnvelope", "Unauthenticated."),
                        "403": _json_response_ref("ErrorEnvelope", "Ticket review role required."),
                    },
                }
            },
            "/api/v1/ops/tenant-probe": {
                "post": {
                    "summary": "Tenant-isolated protected operation check",
                    "operationId": "postTenantProbe",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/TenantProbeRequest"}
                            }
                        },
                    },
                    "responses": {
                        "200": _json_response_ref("TenantProbeResponse", "Tenant operation permitted."),
                        "401": _json_response_ref("ErrorEnvelope", "Unauthenticated."),
                        "403": _json_response_ref("ErrorEnvelope", "Tenant or RBAC denied."),
                        "422": _json_response_ref("ErrorEnvelope", "Validation error."),
                    },
                }
            },
            "/api/v1/openapi.json": {
                "get": {
                    "summary": "OpenAPI 3.1.0 specification document",
                    "operationId": "getOpenApiSpec",
                    "responses": {
                        "200": {
                            "description": "OpenAPI schema JSON.",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        }
                    },
                }
            },
        },
        "components": {"schemas": _collect_component_schemas()},
    }
