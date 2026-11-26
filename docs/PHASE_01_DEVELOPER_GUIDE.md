# SERVIQ — Phase 01.0 Developer Guide

> **Runtime Scope:** Non-production Implementation Foundation (`Phase 01.0`).
> Security-critical adapters (WORM, External KRL, KMS, Cryptographic Audit Chain) remain intentionally isolated stubs. `/health/ready` fails closed with HTTP `503 NOT_READY` by design.

## 1. Prerequisites

- Windows 10 / 11 workstation (or compatible Python host)
- Python `3.11+` (verified locally on `Python 3.13.1`)
- Installed packages declared in [`requirements.txt`](file:///e:/Project/serviq/requirements.txt):
  `Werkzeug`, `pydantic`, `python-dotenv`, `jsonschema`

## 2. Environment Setup

Copy the template environment file to `.env` (never commit `.env` or real secrets):

```powershell
Copy-Item .env.example .env
```

Required configuration keys:

- `SERVIQ_ENV`: Only `development` or `test` permitted in Phase 01.0 (`production`/`staging` fails closed).
- `SERVIQ_ORG_ID`: Canonical organization slug matching `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$` (no `::` or `/`).
- `SERVIQ_DB_PATH`: Local SQLite database file path (for development; `:memory:` is permitted only under `SERVIQ_ENV=test`).
- `SERVIQ_SECURITY_PROFILE`: Must equal `isolated_nonprod_stub`.
- `SERVIQ_AUTH_MODE`: Defaults to `disabled_fail_closed` (fails closed `503 IDENTITY_PROVIDER_UNAVAILABLE` when credentials are supplied without an IdP). Local development/testing only may opt into `development_static_tokens` paired with `SERVIQ_DEV_IDENTITIES_PATH` (explicitly blocked if `SERVIQ_ENV=production`).

## 3. Dependency Verification & Configuration Check

From repository root (`e:\Project\serviq`):

```powershell
$env:PYTHONPATH = "src"
python -B -m serviq check-config
```

Expected exit code `0` with redacted non-secret JSON output. Missing required variables or invalid values exit with status `2` and structured JSON error output on `stderr`.

## 4. Database Initialization & Migrations

Inspect pending migrations without mutating database state:

```powershell
$env:PYTHONPATH = "src"
python -B -m serviq migrate status
```

Apply pending numbered forward SQL migrations transactionally and record foundation metadata:

```powershell
$env:PYTHONPATH = "src"
python -B -m serviq migrate up
```

## 5. Running the Foundation HTTP Server

```powershell
$env:PYTHONPATH = "src"
python -B -m serviq serve --auto-migrate
```

Default bind: `http://127.0.0.1:8000` (press `Ctrl+C` for graceful shutdown).

### Key Endpoints

- `GET /health/live` — Liveness probe (`200 ALIVE`)
- `GET /health/ready` — Live fail-closed readiness (`503 NOT_READY` until unresolved security dependencies exist)
- `GET /api/v1/system/info` — Runtime metadata and unresolved Phase 00 scope list
- `GET /api/v1/system/config-summary` — Allowlisted non-secret configuration summary
- `GET /api/v1/system/dependencies` — Individual probe results across DB, migrations, sentinel, and isolated stubs
- `POST /api/v1/system/validation-probe` — Strict Pydantic JSON request validation probe
- `GET /api/v1/identity/me` — Authenticated principal, roles, and permissions (`401`/`403`/`503`)
- `POST /api/v1/identity/authorize-check` — Server-side RBAC + tenant policy check (`401`/`403`)
- `GET /api/v1/admin/security-status` — Admin-restricted endpoint (`Admin` role required -> `403` otherwise)
- `GET /api/v1/ops/workbench-access` — Support Agent/Manager/Admin capability gate (`Customer_API` -> `403`)
- `POST /api/v1/ops/tenant-probe` — Tenant-isolated resource operation probe (`403 TENANT_ISOLATION_VIOLATION` cross-tenant)
- `GET /api/v1/openapi.json` — OpenAPI 3.1.0 specification
- `GET /docs` — Local offline API index page

## 6. Running the Automated Test Suite

```powershell
$env:PYTHONPATH = "src"
python -B -m unittest discover -s tests -p "test_*.py" -v
```
