"""Werkzeug WSGI HTTP presentation adapter for SERVIQ Phase 01.0–01.1."""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, TypeVar

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError
from werkzeug.exceptions import HTTPException
from werkzeug.routing import Map, Rule
from werkzeug.test import Client
from werkzeug.wrappers import Request, Response

from serviq.application.logging_setup import (
    log_event,
    normalize_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)
from serviq.container import AppContainer
from serviq.domain.errors import AuthorizationError, ServiqError, ValidationError
from serviq.domain.identity import (
    AuthenticatedPrincipal,
    AuthorizationDecision,
    Permission,
)
from serviq.presentation.schemas import (
    AuthorizeCheckRequest,
    TenantProbeRequest,
    ValidationProbeRequest,
    build_openapi_document,
)

_TModel = TypeVar("_TModel", bound=BaseModel)
_LOCAL_ORIGIN_RE = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")

_DOCS_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>SERVIQ Phase 01.1 API Reference</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 2rem; line-height: 1.5; max-width: 840px; }
    code { background: #f3f4f6; padding: 0.15rem 0.35rem; border-radius: 4px; }
    .warn { border-left: 4px solid #d97706; background: #fffbeb; padding: 0.75rem 1rem; margin: 1rem 0; }
  </style>
</head>
<body>
  <h1>SERVIQ Foundation API (Phase 01.1)</h1>
  <div class="warn">
    <strong>Non-Production Isolation Notice:</strong> Security-critical dependencies (WORM, KRL, KMS, Cryptographic Audit Chain) remain isolated stubs. <code>GET /health/ready</code> fails closed with <code>503 NOT_READY</code>.
  </div>
  <ul>
    <li><code>GET /health/live</code> — Liveness probe (200 ALIVE)</li>
    <li><code>GET /health/ready</code> — Live fail-closed readiness probe (TTL=0ms)</li>
    <li><code>GET /api/v1/system/info</code> — Service metadata &amp; unresolved Phase 00 scope</li>
    <li><code>GET /api/v1/system/config-summary</code> — Redacted configuration summary</li>
    <li><code>GET /api/v1/system/dependencies</code> — Storage and isolated dependency states</li>
    <li><code>POST /api/v1/system/validation-probe</code> — Strict schema validation probe</li>
    <li><code>GET /api/v1/identity/me</code> — Authenticated principal, roles &amp; permissions (401/403/503)</li>
    <li><code>POST /api/v1/identity/authorize-check</code> — Server-side RBAC + tenant policy check</li>
    <li><code>GET /api/v1/admin/security-status</code> — Admin-only security summary (RBAC gated)</li>
    <li><code>GET /api/v1/ops/workbench-access</code> — Agent/Manager/Admin workbench capability gate</li>
    <li><code>POST /api/v1/ops/tenant-probe</code> — Tenant-isolated resource operation probe</li>
    <li><code>GET <a href="/api/v1/openapi.json">/api/v1/openapi.json</a></code> — OpenAPI 3.1.0 JSON schema</li>
  </ul>
</body>
</html>
"""


def _meta_block(correlation_id: str) -> dict[str, str]:
    return {
        "correlation_id": correlation_id,
        "api_version": "v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def _json_response(
    payload: Any, *, status: int, headers: dict[str, str] | None = None
) -> Response:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    response = Response(body, status=status, mimetype="application/json")
    if headers:
        for key, value in headers.items():
            response.headers[key] = value
    return response


def _error_response(
    *,
    code: str,
    message: str,
    http_status: int,
    correlation_id: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> Response:
    payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        },
        "meta": _meta_block(correlation_id),
    }
    return _json_response(payload, status=http_status, headers=headers)


def _parse_json_model(req: Request, model_cls: type[_TModel]) -> _TModel:
    content_type = (req.content_type or "").split(";")[0].strip().lower()
    if content_type != "application/json":
        raise ValidationError(
            "Content-Type must be application/json with a valid JSON object body."
        )
    raw_bytes = req.get_data(cache=False)
    try:
        raw_body = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Request body must be valid UTF-8 JSON.") from exc

    if not isinstance(raw_body, dict):
        raise ValidationError("Request body must be a JSON object.")

    try:
        return model_cls.model_validate(raw_body)
    except PydanticValidationError as exc:
        issues = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", ())),
                "message": str(err.get("msg", "Invalid field value.")),
                "type": str(err.get("type", "validation_error")),
            }
            for err in exc.errors()
        ]
        raise ValidationError("Request validation failed.", details={"issues": issues}) from exc


class ServiqWsgiApp:
    """Hexagonal HTTP/WSGI presentation adapter backed by Werkzeug routing."""

    def __init__(self, container: AppContainer) -> None:
        self.container = container
        self._openapi_doc = build_openapi_document(container.settings.app_version)
        self._url_map = Map(
            [
                Rule("/health/live", endpoint="health_live", methods=["GET"]),
                Rule("/health/ready", endpoint="health_ready", methods=["GET"]),
                Rule("/api/v1/system/info", endpoint="system_info", methods=["GET"]),
                Rule(
                    "/api/v1/system/config-summary",
                    endpoint="config_summary",
                    methods=["GET"],
                ),
                Rule(
                    "/api/v1/system/dependencies",
                    endpoint="dependencies_summary",
                    methods=["GET"],
                ),
                Rule(
                    "/api/v1/system/validation-probe",
                    endpoint="validation_probe",
                    methods=["POST"],
                ),
                Rule("/api/v1/identity/me", endpoint="identity_me", methods=["GET"]),
                Rule(
                    "/api/v1/identity/authorize-check",
                    endpoint="identity_authorize_check",
                    methods=["POST"],
                ),
                Rule(
                    "/api/v1/admin/security-status",
                    endpoint="admin_security_status",
                    methods=["GET"],
                ),
                Rule(
                    "/api/v1/ops/workbench-access",
                    endpoint="ops_workbench_access",
                    methods=["GET"],
                ),
                Rule(
                    "/api/v1/ops/tenant-probe",
                    endpoint="ops_tenant_probe",
                    methods=["POST"],
                ),
                Rule("/api/v1/openapi.json", endpoint="openapi_json", methods=["GET"]),
                Rule("/docs", endpoint="api_docs", methods=["GET"]),
            ]
        )
        self._handlers: dict[str, Callable[[Request, str], Response]] = {
            "health_live": self._health_live,
            "health_ready": self._health_ready,
            "system_info": self._system_info,
            "config_summary": self._config_summary,
            "dependencies_summary": self._dependencies_summary,
            "validation_probe": self._validation_probe,
            "identity_me": self._identity_me,
            "identity_authorize_check": self._identity_authorize_check,
            "admin_security_status": self._admin_security_status,
            "ops_workbench_access": self._ops_workbench_access,
            "ops_tenant_probe": self._ops_tenant_probe,
            "openapi_json": self._openapi_json,
            "api_docs": self._api_docs,
        }

    def test_client(self) -> Client:
        """Return an in-process Werkzeug test client returning Response objects."""
        return Client(self, Response)

    def _authenticate_request(self, req: Request) -> AuthenticatedPrincipal:
        return self.container.authentication_service.authenticate_request(
            req.headers.get("Authorization"),
            headers=dict(req.headers.items()),
        )

    def _authenticate_and_authorize(
        self,
        req: Request,
        permission: Permission,
        *,
        target_org_id: str | None = None,
    ) -> tuple[AuthenticatedPrincipal, AuthorizationDecision]:
        principal = self._authenticate_request(req)
        req.environ["serviq.principal_id"] = principal.principal_id
        decision = self.container.authorization_service.authorize_required(
            principal,
            permission,
            target_org_id=target_org_id,
        )
        return principal, decision

    def _health_live(self, _req: Request, correlation_id: str) -> Response:
        liveness = self.container.health_service.liveness()
        return _json_response(
            {
                "status": liveness["status"],
                "data": liveness,
                "meta": _meta_block(correlation_id),
            },
            status=200,
        )

    def _health_ready(self, _req: Request, correlation_id: str) -> Response:
        evaluation = self.container.health_service.check_readiness()
        checks_payload = [asdict(check) for check in evaluation.checks]
        for item in checks_payload:
            item["state"] = str(item["state"])

        data_payload = {
            "status": evaluation.status.value,
            "is_ready": evaluation.is_ready,
            "reason": evaluation.reason,
            "checks": checks_payload,
            "unresolved_governance_gates": list(evaluation.unresolved_governance_gates),
            "evaluated_at_utc": evaluation.evaluated_at_utc,
        }
        status_code = 200 if evaluation.is_ready else 503
        body: dict[str, Any] = {
            "status": evaluation.status.value,
            "reason": evaluation.reason,
            "data": data_payload,
            "meta": _meta_block(correlation_id),
        }
        if not evaluation.is_ready:
            body["error"] = {
                "code": evaluation.reason,
                "message": "Service is not ready for traffic; fail-closed gate active.",
                "details": {
                    "non_operational": [
                        c["name"] for c in checks_payload if not c["operational"]
                    ]
                },
            }
        return _json_response(body, status=status_code)

    def _system_info(self, _req: Request, correlation_id: str) -> Response:
        metadata = self.container.system_service.get_metadata()
        data = {
            "service_name": metadata.service_name,
            "version": metadata.version,
            "phase": metadata.phase,
            "environment": metadata.environment,
            "org_id": metadata.org_id,
            "storage_adapter": metadata.storage_adapter,
            "security_isolation_mode": metadata.security_isolation_mode,
            "unresolved_adrs": list(metadata.unresolved_adrs),
            "unresolved_audit_findings": list(metadata.unresolved_audit_findings),
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _config_summary(self, _req: Request, correlation_id: str) -> Response:
        summary = self.container.system_service.get_redacted_config_summary()
        return _json_response(
            {"status": "OK", "data": summary, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _dependencies_summary(self, _req: Request, correlation_id: str) -> Response:
        evaluation = self.container.health_service.check_readiness()
        checks_payload = [asdict(check) for check in evaluation.checks]
        for item in checks_payload:
            item["state"] = str(item["state"])
        operational_count = sum(1 for item in checks_payload if item["operational"])
        data = {
            "ready": evaluation.is_ready,
            "overall_status": evaluation.status.value,
            "reason": evaluation.reason,
            "operational_count": operational_count,
            "non_operational_count": len(checks_payload) - operational_count,
            "checks": checks_payload,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _validation_probe(self, req: Request, correlation_id: str) -> Response:
        validated = _parse_json_model(req, ValidationProbeRequest)
        data = {
            "accepted": True,
            "probe_id": validated.probe_id,
            "echo_message": validated.echo_message,
            "check_only": validated.check_only,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _identity_me(self, req: Request, correlation_id: str) -> Response:
        target_org = req.args.get("org_id")
        principal, _decision = self._authenticate_and_authorize(
            req,
            Permission.IDENTITY_SELF_READ,
            target_org_id=target_org,
        )
        data = {
            "principal_id": principal.principal_id,
            "username": principal.username,
            "org_id": principal.org_id,
            "roles": sorted(role.value for role in principal.roles),
            "permissions": sorted(perm.value for perm in principal.permissions),
            "auth_method": principal.auth_method,
            "is_authenticated": principal.is_authenticated,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _identity_authorize_check(self, req: Request, correlation_id: str) -> Response:
        principal = self._authenticate_request(req)
        req.environ["serviq.principal_id"] = principal.principal_id
        validated = _parse_json_model(req, AuthorizeCheckRequest)

        target_org = validated.target_org_id or self.container.settings.org_id
        try:
            perm = Permission(validated.permission)
        except ValueError as exc:
            self.container.tenant_isolation_service.enforce_tenant_access(
                principal, target_org_id=target_org
            )
            if validated.enforce:
                raise AuthorizationError(
                    "Unknown permission denied by default.",
                    code="FORBIDDEN_UNKNOWN_PERMISSION",
                    details={"required_permission": validated.permission},
                ) from exc
            denied_data = {
                "allowed": False,
                "reason": "FORBIDDEN_UNKNOWN_PERMISSION",
                "principal_id": principal.principal_id,
                "required_permission": validated.permission,
                "target_org_id": target_org,
                "effective_roles": sorted(r.value for r in principal.roles),
                "denial_category": "PERMISSION_DENIED",
            }
            return _json_response(
                {"status": "OK", "data": denied_data, "meta": _meta_block(correlation_id)},
                status=200,
            )

        decision = (
            self.container.authorization_service.authorize_required(
                principal, perm, target_org_id=target_org
            )
            if validated.enforce
            else self.container.authorization_service.evaluate(
                principal, perm, target_org_id=target_org
            )
        )
        data = {
            "allowed": decision.allowed,
            "reason": decision.reason,
            "principal_id": decision.principal_id,
            "required_permission": decision.required_permission.value,
            "target_org_id": decision.target_org_id,
            "effective_roles": list(decision.effective_roles),
            "denial_category": decision.denial_category,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _admin_security_status(self, req: Request, correlation_id: str) -> Response:
        self._authenticate_and_authorize(req, Permission.ADMIN_SECURITY_READ)
        return self._system_info(req, correlation_id)

    def _ops_workbench_access(self, req: Request, correlation_id: str) -> Response:
        _principal, decision = self._authenticate_and_authorize(
            req, Permission.TICKET_REVIEW
        )
        data = {
            "allowed": decision.allowed,
            "reason": decision.reason,
            "principal_id": decision.principal_id,
            "required_permission": decision.required_permission.value,
            "target_org_id": decision.target_org_id,
            "effective_roles": list(decision.effective_roles),
            "denial_category": decision.denial_category,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _ops_tenant_probe(self, req: Request, correlation_id: str) -> Response:
        principal = self._authenticate_request(req)
        req.environ["serviq.principal_id"] = principal.principal_id
        validated = _parse_json_model(req, TenantProbeRequest)
        action_perm = (
            Permission.TICKET_CREATE
            if validated.action == "create"
            else Permission.TICKET_READ
        )
        self.container.authorization_service.authorize_required(
            principal,
            action_perm,
            target_org_id=validated.org_id,
        )
        data = {
            "granted": True,
            "org_id": validated.org_id,
            "action": validated.action,
            "principal_id": principal.principal_id,
        }
        return _json_response(
            {"status": "OK", "data": data, "meta": _meta_block(correlation_id)},
            status=200,
        )

    def _openapi_json(self, _req: Request, _correlation_id: str) -> Response:
        return _json_response(self._openapi_doc, status=200)

    def _api_docs(self, _req: Request, _correlation_id: str) -> Response:
        return Response(_DOCS_HTML, status=200, mimetype="text/html")

    def _dispatch(self, req: Request, correlation_id: str) -> Response:
        adapter = self._url_map.bind_to_environ(req.environ)
        try:
            endpoint, _values = adapter.match()
            handler = self._handlers[endpoint]
            return handler(req, correlation_id)
        except ServiqError as exc:
            headers = (
                {"WWW-Authenticate": "Bearer"} if exc.http_status == 401 else None
            )
            return _error_response(
                code=exc.code,
                message=exc.message,
                http_status=exc.http_status,
                correlation_id=correlation_id,
                details=exc.details,
                headers=headers,
            )
        except HTTPException as exc:
            code_map = {
                400: "BAD_REQUEST",
                404: "NOT_FOUND",
                405: "METHOD_NOT_ALLOWED",
                415: "UNSUPPORTED_MEDIA_TYPE",
            }
            status_code = exc.code or 500
            allowed_header = next(
                (v for k, v in exc.get_headers(req.environ) if k.lower() == "allow"),
                None,
            )
            headers = {"Allow": allowed_header} if allowed_header else None
            return _error_response(
                code=code_map.get(status_code, f"HTTP_{status_code}"),
                message=exc.description or exc.name or "HTTP error",
                http_status=status_code,
                correlation_id=correlation_id,
                headers=headers,
            )
        except Exception as exc:
            log_event(
                self.container.logger,
                logging.ERROR,
                "Unhandled internal server error.",
                event="unhandled_http_exception",
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
            return _error_response(
                code="INTERNAL_SERVER_ERROR",
                message="An internal error occurred.",
                http_status=500,
                correlation_id=correlation_id,
            )

    def __call__(
        self, environ: dict[str, Any], start_response: Callable[..., Any]
    ) -> Iterable[bytes]:
        req = Request(environ)
        correlation_id = normalize_correlation_id(req.headers.get("X-Correlation-ID"))
        token = set_correlation_id(correlation_id)
        started_ns = time.monotonic_ns()
        try:
            response = self._dispatch(req, correlation_id)
            response.headers["X-Correlation-ID"] = correlation_id
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            origin = req.headers.get("Origin", "")
            if origin and _LOCAL_ORIGIN_RE.match(origin):
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Headers"] = (
                    "Authorization, Content-Type, X-Correlation-ID"
                )
                response.headers["Vary"] = "Origin"

            duration_ms = round((time.monotonic_ns() - started_ns) / 1_000_000.0, 2)
            log_event(
                self.container.logger,
                logging.INFO,
                f"{req.method} {req.path} -> {response.status_code}",
                event="http_request_completed",
                method=req.method,
                path=req.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
                principal_id=req.environ.get("serviq.principal_id"),
            )
            return response(environ, start_response)
        finally:
            reset_correlation_id(token)


def create_app(container: AppContainer) -> ServiqWsgiApp:
    """Create and configure the SERVIQ WSGI application adapter."""
    return ServiqWsgiApp(container)
