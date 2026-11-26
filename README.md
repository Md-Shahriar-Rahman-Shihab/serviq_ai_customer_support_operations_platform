# SERVIQ

**AI-Powered Support Operations Platform**

Evidence-grounded, fail-closed customer support operations workbench engineered as a Hexagonal modular monolith for resource-constrained single-node workstations (8 GB RAM, CPU-only). Designed so generative AI never sends unverified answers without source provenance and human approval.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B%20(3.13.1%20verified)-3776AB?logo=python&logoColor=white)](#technology-stack)
[![WSGI Runtime](https://img.shields.io/badge/Backend-Werkzeug%20WSGI%20%C2%B7%20Pydantic%20v2-0F172A)](#technology-stack)
[![Phase Status](https://img.shields.io/badge/Phase-01.1%20Identity%20%26%20Auth-16A34A)](#project-status-at-a-glance)
[![Readiness](https://img.shields.io/badge/Readiness-503%20Fail--Closed%20Non--Prod-D97706)](#security-engineering)

**Author:** [Md Shahriar Rahman Shihab](https://github.com/Md-Shahriar-Rahman-Shihab) · **Repository:** [GitHub](https://github.com/Md-Shahriar-Rahman-Shihab/serviq_ai_customer_support_operations_platform) · **License:** Not Specified (`TBD`)

---

## Project Status at a Glance

| Milestone Stage | Scope & Verified Repository State | Classification |
| :--- | :--- | :---: |
| **Phase 00** | Product vision, functional (`32` FR) & non-functional (`24` NFR) specs, evaluation targets (`15` metrics), and RTM | **Completed** *(Specs Frozen)* |
| **Phases 00.1–00.15** | Security, RFC 8785 JCS, WAL, and readiness sentinel remediations (`docs/`, `scratch/`) | **Requires Verification** *(Pre-Audit Override)* |
| **Phase 01.0** | Modular monolith bootstrap, fail-closed config, SQLite WAL migrations, JSON logging, OpenAPI `3.1.0`, health probes | **Completed** |
| **Phase 01.1** | Identity domain, fail-closed auth (`401`/`503`), 4-role RBAC (`403`), tenant isolation, log redaction | **Completed** |
| **Phase 01.2** | Formal resolution of `ADR-001`–`007` & `OD-01`; authenticated knowledge collection persistence | **Current Priority** *(Planned / Gate)* |
| **Phases 02–05** | Document ingestion, Hybrid RAG, 5-stage citation verification, HITL Workbench UI, empirical benchmarks, packaging | **Planned** |

> **Non-Production Notice:** Security-critical components (WORM anchoring, External KRL, KMS, Cryptographic Audit Chain) and AI/RAG pipelines (`llm_orchestrator`, `vector_rag_index`) remain isolated stubs. `SERVIQ_ENV=production` is blocked, and `GET /health/ready` fails closed with HTTP `503 NOT_READY` by design.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Core Features](#core-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Security Engineering](#security-engineering)
- [Development History](#development-history)
- [Project Directory Structure](#project-directory-structure)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [Testing and Quality Assurance](#testing-and-quality-assurance)
- [AI and RAG Pipeline](#ai-and-rag-pipeline)
- [Roadmap](#roadmap)
- [Engineering Principles](#engineering-principles)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)
- [Acknowledgements](#acknowledgements)

---

## Project Overview

**SERVIQ** bridges the reliability gap between generative AI and enterprise customer support. Standard chatbots hallucinate policies and invent citations without auditability, while naive enterprise RAG deployments require expensive GPU clusters or fragmented microservices.

SERVIQ addresses this through an **auditable support workbench** serving four personas ([`docs/00_product_definition.md`](docs/00_product_definition.md)):

- **End-Customer (`Customer_API`):** Submits inquiries, marks resolved tickets, and receives transparent escalations rather than fabricated guidance.
- **Support Agent (`Support_Agent`):** Reviews, edits, approves, or escalates AI drafts backed by side-by-side citations under a 100% Human-in-the-Loop (HITL) dispatch gate.
- **Support Manager (`Support_Manager`):** Monitors review queues, agent override diffs, escalations, and knowledge-gap trends.
- **Administrator / AI Ops (`Admin`):** Governs runtime configuration, ingests versioned documentation, runs automated evaluations, and audits security gates.

Designed around [`docs/07_constraints_assumptions_unresolved_questions.md`](docs/07_constraints_assumptions_unresolved_questions.md), the platform avoids heavyweight infrastructure (`CON-08`), targets native execution within an **8 GB host RAM ceiling** and **zero dedicated GPU** (`CON-02`–`CON-04`), and fails closed whenever security guarantees are uninitialized.

---

## Core Features

Capabilities below strictly separate verified code from pending design and planned milestones (per [`docs/10_documentation_maintenance_policy.md`](docs/10_documentation_maintenance_policy.md)).

### Implemented (Phases 01.0–01.1)

- **Hexagonal Modular Monolith (`src/serviq/`):** Isolates `domain/`, `application/`, `infrastructure/`, and `presentation/`, verified by automated AST import-boundary tests.
- **Fail-Closed Startup Configuration (`application/config.py`):** Strict Pydantic (`extra="forbid"`) env validation blocking `production`/`staging`, enforcing `SERVIQ_ORG_ID` slug syntax (`^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$`), and emitting redacted summaries.
- **SQLite WAL Persistence & Tamper-Checked Migrations (`infrastructure/`):** Thread-safe SQLite adapter (`WAL` mode, `foreign_keys = ON`, `synchronous = FULL`), explicit `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` transactions, and SHA-256 checksum verification (`migrations/0001_foundation_bootstrap.sql`).
- **Structured Logging & Redaction (`application/logging_setup.py`):** Single-line UTC JSON records to `stderr` carrying context-propagated `correlation_id`, CRLF injection stripping, and recursive secret/token redaction.
- **Health Probes, OpenAPI 3.1.0 & CLI (`presentation/`, `cli.py`):** Live `/health/live` (`200`) and `TTL=0ms` `/health/ready` (`503 NOT_READY` across DB, migrations, `ENOENT` sentinel, and isolated stubs), `/api/v1/openapi.json`, `/docs`, and CLI commands (`check-config`, `migrate`, `serve`).
- **Identity Domain, Auth & RBAC (`domain/identity.py`, `application/auth_services.py`):** Canonical Phase 00 roles (`Admin`, `Support_Manager`, `Support_Agent`, `Customer_API`), server-side deny-by-default `AuthorizationService`, `TenantIsolationService`, `DisabledFailClosedAuthProvider` (`401`/`503`), non-prod-only `DevelopmentStaticAuthProvider` (constant-time SHA-256), and spoofing header rejection.

### In Progress

- **Architecture & Governance Resolution (`ADR-001`–`007`, `OD-01`):** Permanent runtime, storage, embedding, NLI verifier, frontend UI, LLM provider, and KMS/WORM boundaries remain quarantined behind Hexagonal ports ([`docs/PHASE_01_IMPLEMENTATION_RISK_REGISTER.md`](docs/PHASE_01_IMPLEMENTATION_RISK_REGISTER.md)).
- **Phase 01.2 Preparation:** Advancing toward formal ADR closure and authorization-guarded knowledge collection repositories.

### Planned (Phases 02–05 & Post-MVP)

*The subsystems below are specified in [`docs/`](docs/) and **not yet implemented**:*

- **Knowledge Ingestion & Hybrid RAG (`FR-KBM-*`, `FR-ING-*`, `FR-RET-*`):** `.md`/`.txt`/`.pdf` parsing ($\le 15\text{ MB}$), semantic chunking (300–600 tokens, char offsets), dense vector + sparse BM25 indexing, and Reciprocal Rank Fusion ($k=60$).
- **Verification & Cite-or-Abstain (`FR-CTX-*`, `FR-GEN-*`, `FR-CIT-*`, `FR-ABS-*`):** Pre-flight PII redaction, `<CHUNK>` context packing ($\le 2,000$ tokens), 5-stage citation verification (ID, span, invariants, NLI entailment, completeness), and deterministic abstention when evidence is missing or conflicting.
- **Ticketing & HITL Workbench UI (`FR-TCK-*`, `FR-HITL-*`):** Canonical 8-state ticket workflow, 5-minute agent review concurrency lock, and web UI highlighting source spans (`ADR-005`).
- **Cryptographic Audit & Erasure (`NFR-SEC-002`, `NFR-SEC-004`):** Seven-key KMS envelope (`KWK -> PS-DEK`), RFC 8785 JCS HMAC audit chaining, External WORM checkpoints, Key Revocation Ledger (`KRL`), and archival manifests (`M_K`).
- **Evaluation Harness (`FR-EVAL-*`, `docs/05`):** Automated CLI runner scoring 15 quality and latency metrics across Tier 1 ($N=30$) and Tier 2 ($N=100$) Golden Datasets.

---

## System Architecture

SERVIQ enforces strict **Hexagonal (Ports and Adapters)** boundaries: pure domain contracts (`domain/`) own identity, RBAC rules, errors, and interfaces; `application/` coordinates configuration, logging, authn/authz/tenant checks, health, and migrations; `infrastructure/` and `presentation/` adapt SQLite, filesystem sentinels, Werkzeug WSGI, and CLI commands.

```mermaid
flowchart TB
    Client(["API Client / Operator CLI"])

    subgraph Implemented["Implemented Runtime (Phases 01.0 - 01.1)"]
        HTTP["Presentation: ServiqWsgiApp & CLI (Werkzeug WSGI + Pydantic DTOs)"]
        Auth["AuthenticationService (Header Validation, Spoof Rejection, 401/503 Fail-Closed)"]
        Tenant["TenantIsolationService (Org Slug, Affinity & Membership Check -> 403)"]
        Authz["AuthorizationService (Deny-by-Default Server RBAC -> 403)"]
        Health["Health & Migration Services (TTL=0ms Probe & Checksum Guard)"]
        DevAuth["DisabledFailClosedAuthProvider / Non-Prod DevelopmentStaticAuthProvider"]
        SQLite["SQLiteDatabaseAdapter (WAL, FK=ON) & Foundation Tables (0001)"]
        Sentinel["FileLockoutSentinelAdapter (ENOENT-Only Safe Absence)"]
    end

    subgraph IsolatedStubs["Isolated Non-Operational Stubs (Phase 01 Isolation)"]
        StubSec["Security Stubs: worm_anchor, external_krl, kms_key_provider, cryptographic_audit_chain"]
        StubAI["AI Stubs: llm_orchestrator, vector_rag_index"]
    end

    subgraph Planned["Planned Subsystems (Phases 02 - 05)"]
        RAG["Ingestion, Dual Index (Vector + BM25), RRF, NLI Verifier & Cite-or-Abstain"]
        HITL["8-State Ticket Engine & Agent HITL Workbench UI (ADR-005)"]
    end

    Client -->|"HTTP / CLI"| HTTP
    HTTP -->|"Public Health & System Routes"| Health
    HTTP -->|"Protected Identity / Admin / Ops Routes"| Auth
    Auth -->|"Verified Principal"| Tenant
    Tenant -->|"Tenant Verified"| Authz
    Auth -.->|"Mode Gate"| DevAuth
    Health --> SQLite
    Health --> Sentinel
    Health -->|"UNINITIALIZED_NONPROD_STUB -> 503"| StubSec
    Health -->|"UNINITIALIZED_NONPROD_STUB"| StubAI
    Authz -.->|"Phase 02+ Operations"| RAG
    Authz -.->|"Phase 03+ Ticketing"| HITL
```

### Specification vs. Implementation Reality Check

- **Specification Freeze vs. Active Codebase:** Frozen [`docs/00`](docs/00_product_definition.md)–[`docs/10`](docs/10_documentation_maintenance_policy.md) headers still describe the pre-implementation HOLD state (`zero src/`); controlled authorization later delivered Phases `01.0` and `01.1` in `src/`, `migrations/`, and `tests/`.
- **Web Framework Selection (`ADR-001` Open):** [`docs/07`](docs/07_constraints_assumptions_unresolved_questions.md) lists FastAPI, Fastify, and Go as `ADR-001` candidates. Because host `Flask 3.1.3` failed import (`ModuleNotFoundError: No module named 'flask.templating'`) and `fastapi`/`uvicorn`/`pytest` were unavailable offline, the foundation adapter runs directly on **Werkzeug 3.1.8 WSGI + Pydantic 2.13.4** inside [`http_app.py`](src/serviq/presentation/http_app.py), preserving full reversibility.
- **Persistence Boundary (`ADR-002`, `OD-01` Open):** Only non-governance foundation tables (`_schema_migrations`, `foundation_runtime_state`, `foundation_health_audit`) exist in SQLite. Persistent user PII, credentials, ticket rows, and crypto-erasure ledgers are deferred behind repository ports until `OD-01` and `ADR-002`/`007` are decided.

---

## Technology Stack

| Layer | Current Verified Stack | Planned / Unresolved ADRs |
| :--- | :--- | :--- |
| **Language** | Python `3.11+` (`3.13.1` verified); Node.js `v20.20.0` (`scratch/` JCS parity helper) | Final language & RFC 8785 package selection (`ADR-001`) |
| **Backend & Validation** | `Werkzeug >= 3.1.0`, `pydantic >= 2.13.0`, `python-dotenv >= 1.2.0`, `jsonschema >= 4.26.0` | Final web framework choice (`ADR-001`) |
| **Frontend** | *Not implemented* (offline HTML route index at `GET /docs` only) | React / SvelteKit / HTMX (`ADR-005`, Phase 03) |
| **Database** | Python built-in `sqlite3` (`3.45.3`, WAL mode, FK=ON) + custom forward `.sql` runner | Primary relational/dual-index engine (`ADR-002`) |
| **Vector Search & Retrieval** | *Stubbed* (`vector_rag_index` stub in `security_stubs.py`) | Vector index + BM25 + RRF (`ADR-002`, Phase 02) |
| **AI / LLM** | *Stubbed* (`llm_orchestrator` stub) | Embeddings (`ADR-003`), Citation NLI (`ADR-004`), LLM API (`ADR-006`) |
| **Authentication** | `DisabledFailClosedAuthProvider`, non-prod `DevelopmentStaticAuthProvider`, server RBAC & Tenant Isolation | Production IdP/SSO (`v1.2`), Argon2/bcrypt, KMS/KRL token lifecycle (`ADR-007`) |
| **Testing** | Python stdlib `unittest` (`tests/unit/`, `tests/integration/`) + AST boundary tests | Automated NLI/eval benchmark runner (`ADR-001`, Phase 04) |
| **Infrastructure & Packaging** | Local Windows workstation process (`make_server` WSGI), `pyproject.toml`, `requirements.txt`, `.env.example` | Cloud KMS/WORM (`ADR-007`), CI lint/secret scans, container packaging (Phase 05) |

---

## Security Engineering

### Enforced Controls in Current Implementation

- **Fail-Closed Startup & Prod Lockout:** [`load_settings()`](src/serviq/application/config.py) rejects missing required keys (`SERVIQ_ORG_ID`, `SERVIQ_DB_PATH`, `SERVIQ_ENV`), forbidden `SERVIQ_ORG_ID` delimiters (`::`, `/`, uppercase), `:memory:` under `development`, and `production`/`staging` modes (CLI exit `2`). `DevelopmentStaticAuthProvider` also raises `SecurityGateError` if invoked outside isolated non-production configuration.
- **Separated AuthN, Tenant Isolation & Server RBAC ([`auth_services.py`](src/serviq/application/auth_services.py)):**
  - *Authentication:* Missing credentials return `401 UNAUTHENTICATED` (`WWW-Authenticate: Bearer`). Client-supplied identity headers (`X-User-ID`, `X-Acting-User`, `X-Forwarded-User`, `X-Authenticated-User`, `X-Remote-User`, `X-Tenant-ID`, `X-Org-ID`) are rejected (`401 UNTRUSTED_IDENTITY_ASSERTION` alone; `403 IDENTITY_SPOOFING_REJECTED` with a token). Unconfigured default auth fails closed (`503 IDENTITY_PROVIDER_UNAVAILABLE`).
  - *Tenant Isolation:* Enforces single-org deployment match (`SERVIQ_ORG_ID`), org slug validation, and active `Membership` + `OrganizationIdentity` (`403 TENANT_ISOLATION_VIOLATION` cross-tenant).
  - *Authorization:* Evaluates permissions server-side strictly from `ROLE_PERMISSIONS` (`Admin`, `Support_Manager`, `Support_Agent`, `Customer_API`); empty roles and unknown permission names deny by default (`403`).
- **API & Input Hygiene:** Request DTOs forbid extra fields (`ConfigDict(extra="forbid")`), standardize JSON error envelopes (`error`, `meta.correlation_id`), set `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`, scope CORS to localhost/127.0.0.1, and withhold tokens or stack traces from responses.
- **Database Integrity:** Uses parameterized queries exclusively and validates normalized SQL SHA-256 digests in `_schema_migrations` before migrating (`MIGRATION_CHECKSUM_MISMATCH` / `MIGRATION_FILE_MISSING`).
- **Log Redaction:** [`logging_setup.py`](src/serviq/application/logging_setup.py) sanitizes control characters and masks credential/token fields (`authorization`, `api_key`, `password`, `token`, `secret`, `credential`) and `Bearer <token>` substrings across both messages and `extra_fields`.
- **Fail-Closed Readiness & Sentinel Guard:** `GET /health/ready` (`TTL=0ms`) inspects live DB ping, migrations, `system_emergency_lockout.json` (`ENOENT`-only safe absence; corrupt, unreadable, active, or stale files fail closed `503`), and security stubs, returning `503 NOT_READY` until real security dependencies are operational.

### Planned Security Controls (Not Yet Implemented)

TLS 1.3 transport enforcement, Argon2/bcrypt password hashing, signed `<= 8h` sessions, brute-force account lockouts (`FR-AUTH-001`), AES-256-GCM Per-Subject DEK encryption (`PS-DEK`), RFC 8785 HMAC audit chains, External WORM checkpoints, KRL enforcement, irreversible crypto-erasure (`OD-01`), and prompt-injection LLM boundary filtering (`NFR-SEC-003`).

---

## Development History

Statuses follow strict evidence classification (`Completed`, `In Progress`, `Planned`, `Blocked`, `Requires Verification`):

| Phase | Objective & Deliverables | Status | Engineering & Governance Notes |
| :--- | :--- | :---: | :--- |
| **Phase 00** | Product discovery, requirements (`32` FR / `24` NFR), metric framework, threat model, RTM ([`docs/00`](docs/00_product_definition.md)–[`10`](docs/10_documentation_maintenance_policy.md)) | **Completed** | Established immutable requirements baseline, constraints (`CON-01`–`08`), and ADR/UQ registry (`ADR-001`–`007`). |
| **Phases 00.1–00.15** | Iterative security, JCS, WAL recovery, and readiness sentinel specification remediation + audit history (`SERVIQ_PHASE_00_7..15_REPORT.md`, `scratch/`) | **Requires Verification** | [`SERVIQ_PHASE_00_15_REMEDIATION_REPORT.md`](SERVIQ_PHASE_00_15_REMEDIATION_REPORT.md) aligned specs/analytical verifiers; independent `IA-00.16` re-audit was skipped before controlled Phase 01 bootstrap, keeping Phase 00 crypto/WORM controls isolated. |
| **Phase 01.0** | Modular monolith bootstrap, Pydantic config, SQLite WAL migrations (`0001`), JSON logs, OpenAPI `3.1.0`, health probes ([Report](SERVIQ_PHASE_01_0_IMPLEMENTATION_REPORT.md)) | **Completed** | Selected temporary Werkzeug WSGI + SQLite Profile A behind Hexagonal ports; enforced `503` fail-closed readiness. |
| **Phase 01.1** | Identity domain, fail-closed auth providers, 4-role RBAC, tenant isolation, spoofing guards, log redaction ([Report](SERVIQ_PHASE_01_1_IMPLEMENTATION_REPORT.md)) | **Completed** | Added `domain/identity.py`, `auth_services.py`, `identity_adapters.py`, protected API routes; zero PII user/credential DB tables added pending `OD-01`. |

---

## Project Directory Structure

```text
serviq/
├── .env.example                                  # Safe environment variable template
├── .gitignore                                    # Ignores __pycache__, .env, .venv, var/, *.db*
├── pyproject.toml                                # Package metadata and `serviq` console entrypoint
├── requirements.txt                              # Minimal verified runtime dependencies
├── README.md                                     # Project documentation overview (this file)
├── docs/
│   ├── 00..10_*.md                               # Frozen Phase 00 specifications & RTM
│   ├── PHASE_01_DEVELOPER_GUIDE.md               # Phase 01 setup and local CLI reference
│   └── PHASE_01_IMPLEMENTATION_RISK_REGISTER.md  # Active isolation tracker for open ADRs & OD-01
├── migrations/
│   └── 0001_foundation_bootstrap.sql             # Initial non-governance SQLite tables
├── src/serviq/
│   ├── __init__.py / __main__.py                 # Package version and module runner
│   ├── cli.py                                    # CLI: check-config, migrate status|up, serve
│   ├── container.py                              # Hexagonal composition root
│   ├── domain/                                   # Entities, RBAC enums/policy, errors, repository/auth ports
│   ├── application/                              # Settings loader, JSON logger/redactor, health, auth/tenant/RBAC services
│   ├── infrastructure/                           # SQLite WAL adapter, migrations, sentinel, security stubs, dev auth
│   └── presentation/                             # Werkzeug WSGI app, Pydantic DTOs, OpenAPI 3.1.0 schema builder
├── tests/
│   ├── unit/                                     # Config, AST layer boundaries, logging/sentinel, stubs, RBAC/redaction
│   └── integration/                              # SQLite/migrations, API contracts, auth/tenant security, live CLI/HTTP E2E
├── scratch/                                      # Non-authoritative Phase 00 analytical verifiers (not runtime tests)
└── SERVIQ_PHASE_00_7..15_*.md & 01_0..01_1_*.md  # Historical phase audit, remediation & implementation reports
```

---

## Getting Started

*No frontend UI exists yet; steps below configure and launch the backend foundation and SQLite storage locally.*

### 1. Prerequisites

- Python `3.11+` (verified on Python `3.13.1`)
- Packages from [`requirements.txt`](requirements.txt) (`Werkzeug`, `pydantic`, `python-dotenv`, `jsonschema`)

### 2. Clone Repository & Prepare Environment

**Windows (PowerShell):**

```powershell
git clone https://github.com/Md-Shahriar-Rahman-Shihab/serviq_ai_customer_support_operations_platform.git
cd serviq_ai_customer_support_operations_platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps
Copy-Item .env.example .env
```

**Linux / macOS (Bash/Zsh):**

```bash
git clone https://github.com/Md-Shahriar-Rahman-Shihab/serviq_ai_customer_support_operations_platform.git
cd serviq_ai_customer_support_operations_platform
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
cp .env.example .env
```

### 3. Verify Config, Apply Migrations & Run Server

Without editable installation, prefix runs with `PYTHONPATH=src` (`$env:PYTHONPATH = "src"` in PowerShell). Once editable-installed, invoke via `python -B -m serviq` (or `serviq`):

```bash
python -B -m serviq check-config
python -B -m serviq migrate status
python -B -m serviq migrate up
python -B -m serviq serve --auto-migrate
```

Default HTTP bind: `http://127.0.0.1:8000` (use `Ctrl+C` for graceful LIFO shutdown).

---

## Environment Variables

Configured via environment or local `.env` ([`src/serviq/application/config.py`](src/serviq/application/config.py), [`.env.example`](.env.example)). **Never commit `.env` or secret material.**

| Variable | Required | Default | Purpose & Validation Rules | Example Placeholder |
| :--- | :---: | :--- | :--- | :--- |
| `SERVIQ_ENV` | Yes | — | Permitted values: `development` or `test` (`production`/`staging` fails closed). | `development` |
| `SERVIQ_ORG_ID` | Yes | — | Single-org tenant slug (`^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$`, no `::` or `/`). | `local-dev-org` |
| `SERVIQ_DB_PATH` | Yes | — | Local SQLite file path (`:memory:` allowed strictly when `SERVIQ_ENV=test`). | `./var/data/serviq_dev.db` |
| `SERVIQ_RUNTIME_DIR` | No | `./var/runtime` | Directory checked for `system_emergency_lockout.json` sentinel. | `./var/runtime` |
| `SERVIQ_DB_TIMEOUT_MS` | No | `5000` | SQLite busy timeout in ms (`100`–`60000`). | `5000` |
| `SERVIQ_HOST` | No | `127.0.0.1` | HTTP server bind host. | `127.0.0.1` |
| `SERVIQ_PORT` | No | `8000` | HTTP server TCP port (`1`–`65535`). | `8000` |
| `SERVIQ_LOG_LEVEL` | No | `INFO` | JSON log verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`). | `INFO` |
| `SERVIQ_SECURITY_PROFILE` | No | `isolated_nonprod_stub` | Isolation guard; rejects any non-stub value in Phase 01.0–01.1. | `isolated_nonprod_stub` |
| `SERVIQ_AUTH_MODE` | No | `disabled_fail_closed` | `disabled_fail_closed` (default) or non-prod-only `development_static_tokens`. | `disabled_fail_closed` |
| `SERVIQ_DEV_IDENTITIES_PATH` | No | Unset | Non-prod JSON file storing SHA-256 dev token hashes, users, orgs, and memberships. | `./var/dev_identities.json` |
| `SERVIQ_MIGRATIONS_DIR` | No | `./migrations` | Directory containing numbered `NNNN_*.sql` migration scripts. | `./migrations` |

---

## API Reference

Implemented inside [`src/serviq/presentation/http_app.py`](src/serviq/presentation/http_app.py) and modeled in OpenAPI `3.1.0` via [`src/serviq/presentation/schemas.py`](src/serviq/presentation/schemas.py).

| Method | Endpoint | Auth / Permission Gate | Status Codes | Summary |
| :--- | :--- | :--- | :---: | :--- |
| `GET` | `/health/live` | Public | `200` | Process liveness probe (`ALIVE`). |
| `GET` | `/health/ready` | Public | `503` *(or `200`)* | Live `TTL=0ms` readiness check across DB, migrations, `ENOENT` sentinel & isolated stubs. |
| `GET` | `/api/v1/system/info` | Public | `200` | Service version, `org_id`, isolation mode, and open ADR/finding IDs. |
| `GET` | `/api/v1/system/config-summary` | Public | `200` | Redacted settings summary (`secrets_loaded: false`). |
| `GET` | `/api/v1/system/dependencies` | Public | `200` | Detailed probe states (`3` operational storage/safety, `6` isolated stubs). |
| `POST` | `/api/v1/system/validation-probe` | Public | `200`, `422` | Schema-strict `ValidationProbeRequest` (`extra="forbid"`) test endpoint. |
| `GET` | `/api/v1/identity/me` | Authenticated (`identity:self:read`) | `200`, `401`, `403`, `503` | Verified caller principal, org, roles & permissions; checks `?org_id=` tenant match. |
| `POST` | `/api/v1/identity/authorize-check` | Authenticated | `200`, `401`, `403`, `422`, `503` | Server-side permission + tenant evaluation probe. |
| `GET` | `/api/v1/admin/security-status` | `Admin` (`admin:security:read`) | `200`, `401`, `403`, `503` | Admin-only view; denies `Support_Agent`, `Support_Manager`, and `Customer_API` (`403`). |
| `GET` | `/api/v1/ops/workbench-access` | `Admin` / `Support_Manager` / `Support_Agent` (`ticket:review`) | `200`, `401`, `403`, `503` | Verifies workbench permission; denies `Customer_API` (`403`). |
| `POST` | `/api/v1/ops/tenant-probe` | Authenticated (`ticket:read` \| `ticket:create`) | `200`, `401`, `403`, `422`, `503` | Enforces target `org_id` tenant boundary (`403 TENANT_ISOLATION_VIOLATION` cross-tenant). |
| `GET` | `/api/v1/openapi.json` | Public | `200` | Live OpenAPI `3.1.0` JSON contract. |
| `GET` | `/docs` | Public | `200` | Minimal offline HTML endpoint index. |

Every error response uses one consistent envelope carrying `error` (`code`, `message`, `details`) and `meta` (`correlation_id`, `api_version`, `timestamp_utc`).

---

## Testing and Quality Assurance

- **Test Suite:** Built on Python stdlib `unittest` across `7` modules (`tests/unit/` and `tests/integration/`):
  - *Unit Tests (`24` cases across 5 modules):* [`test_config.py`](tests/unit/test_config.py), [`test_domain_and_errors.py`](tests/unit/test_domain_and_errors.py), [`test_logging_and_sentinel.py`](tests/unit/test_logging_and_sentinel.py), [`test_security_isolation.py`](tests/unit/test_security_isolation.py), and [`test_identity_and_rbac.py`](tests/unit/test_identity_and_rbac.py).
  - *Integration Tests (`9` suites/cases across 4 modules):* [`test_database_and_migrations.py`](tests/integration/test_database_and_migrations.py), [`test_api_endpoints.py`](tests/integration/test_api_endpoints.py), [`test_auth_api_security.py`](tests/integration/test_auth_api_security.py), and [`test_live_server_and_cli.py`](tests/integration/test_live_server_and_cli.py).
- **Exact Execution Command:**

  **Windows (PowerShell):**
  ```powershell
  $env:PYTHONPATH = "src"
  $env:PYTHONPYCACHEPREFIX = "$env:TEMP\serviq_pycache"
  python -B -m unittest discover -s tests -p "test_*.py" -v
  ```

  **Linux / macOS (Bash/Zsh):**
  ```bash
  PYTHONPATH=src python3 -B -m unittest discover -s tests -p "test_*.py" -v
  ```

- **Recorded Verification Baseline:** As recorded in the Phase 01.1 verification report ([`SERVIQ_PHASE_01_1_IMPLEMENTATION_REPORT.md`](SERVIQ_PHASE_01_1_IMPLEMENTATION_REPORT.md)), the documented run executed **33 tests in 12.635s (`OK`, `0` failures, `0` errors, `0` skipped)** (`python -B -m pip check` clean). Note that documentation-only edits do not alter executable test logic; re-run the command above locally after code changes.
- **Spec Helpers (`scratch/`):** [`scratch/verify_phase00_7.py`](scratch/verify_phase00_7.py) and [`scratch/test_jcs_node.js`](scratch/test_jcs_node.js) verify Phase 00 RFC 8785 JCS and spec invariants separately from runtime tests.
- **RAG Benchmark Metrics (`docs/05`):** Quantitative evaluation of the 15 retrieval/citation metrics awaits Phase 04 implementation (`Actual: TBD`).

---

## AI and RAG Pipeline

All 13 stages below are defined in [`docs/01_functional_requirements.md`](docs/01_functional_requirements.md) and [`docs/05_evaluation_framework_and_targets.md`](docs/05_evaluation_framework_and_targets.md). Currently, `llm_orchestrator` and `vector_rag_index` are isolated stubs (`PHASE_01_0_ISOLATED_NON_OPERATIONAL`).

| Stage | Target Capability | Current State |
| :--- | :--- | :---: |
| **1–3. Ingestion & Chunking** | `.md`/`.txt`/`.pdf` ($\le 15\text{ MB}$), SHA-256 dedup, PII masking, 300–600 token chunks with char offsets (`FR-ING-001/002`) | **Planned** |
| **4–6. Dual Indexing** | Synchronized dense vector embeddings (`ADR-003`) + sparse BM25 lexical index (`FR-ING-003`, `ADR-002`) | **Planned** *(Stubbed)* |
| **7–9. Hybrid Retrieval & Context** | Parallel dense ($K_d=10$) + BM25 ($K_s=10$), RRF ($k=60$), dedup, `<CHUNK>` packing ($\le 2000$ tokens) (`FR-RET-*`, `FR-CTX-*`) | **Planned** |
| **10. Constrained Generation** | Evidence-only JSON output with inline `[CIT:CHUNK_UUID]` tags via external LLM API (`ADR-006`, `FR-GEN-*`) | **Planned** *(Stubbed)* |
| **11. Citation Verification** | 5-stage syntactic ID, byte-span, invariant, NLI entailment, and completeness checks (`ADR-004`, `FR-CIT-*`) | **Planned** |
| **12. Cite-or-Abstain** | Deterministic abstention on zero retrieval hits, failed entailment, $\tau_{conf} < 0.75$, or contradiction (`FR-ABS-*`) | **Planned** |
| **13. Empirical Benchmarking** | Offline Tier 1 ($N=30$, $\le 45\text{s}$) & Tier 2 ($N=100$) evaluation across 15 metrics (`FR-EVAL-*`) | **Planned** |

---

## Roadmap

*No calendar delivery dates are promised; milestones progress strictly upon verification gates.*

- **Current Priority (`Phase 01.2`):** Formally resolve `ADR-001`–`007` (`docs/adr/`) and `OD-01`, introduce authorization-guarded Knowledge Collection repositories (`FR-KBM-001`), and prepare approved session/credential paths.
- **Upcoming Phases:**
  - `Phase 02`: Document ingestion, dual vector/BM25 indexing, RRF retrieval, external LLM adapter, 5-stage citation verification, Cite-or-Abstain routing.
  - `Phase 03`: Canonical 8-state ticket lifecycle, agent review leases, HITL Workbench UI (`ADR-005`), HMAC audit chaining (`FR-OBS-002`).
  - `Phase 04`: Automated 15-metric Golden Dataset empirical benchmarking.
  - `Phase 05`: Packaging, external KMS/WORM enforcement, deployment readiness.
- **Long-Term Post-MVP ([`docs/04_scope_and_boundaries.md`](docs/04_scope_and_boundaries.md)):** `v1.1` OCR ingestion; `v1.2` Enterprise SSO/SCIM & multi-lingual RAG; `v1.3` multi-tenant DB partitioning & Graph-RAG; `v2.0` telephony and transactional agent workflows.

---

## Engineering Principles

1. **Fail-Closed by Default:** Missing configuration, disabled auth providers, untrusted identity headers, unmapped permissions, corrupt sentinels, and uninitialized security stubs deny access cleanly.
2. **Evidence-Grounded AI:** Generation without verifiable source spans or entailment routes deterministically to abstention and human escalation.
3. **AuthN / Tenant / AuthZ Separation:** Who is calling, which organization owns the target resource, and which RBAC permission applies are verified independently on the server.
4. **Human-in-the-Loop Control:** MVP requires explicit human agent inspection prior to customer dispatch.
5. **Hexagonal Maintainability:** Domain contracts stay decoupled from HTTP frameworks and SQL drivers, verified programmatically via AST boundary tests.

---

## Limitations

- **Non-Production Foundation Only:** `SERVIQ_ENV=production` is blocked; `/health/ready` fails closed with `503 NOT_READY` (`SECURITY_DEPENDENCIES_UNINITIALIZED`).
- **Default Disabled Auth & Zero User DB Tables:** `SERVIQ_AUTH_MODE` defaults to `disabled_fail_closed`; login workflows, password hashing, account lockout counters, and persistent user/PII tables await `ADR-002`, `ADR-007`, and `OD-01`.
- **AI, Ticketing & Frontend Unimplemented:** No ingestion parser, BM25/vector index, LLM client, ticket workflow, or web UI runs yet.
- **Unresolved Governance & Missing Repo Metadata:** `ADR-001`–`007` remain open (current Werkzeug/SQLite choices are isolated adapters); no `LICENSE`, `CONTRIBUTING.md`, or `.github/workflows` CI exists yet; Phase 00 historical specs await external `IA-00.16` re-audit.

---

## Contributing

No standalone `CONTRIBUTING.md` has been added yet. Changes adhere to [`docs/10_documentation_maintenance_policy.md`](docs/10_documentation_maintenance_policy.md) and [`docs/PHASE_01_DEVELOPER_GUIDE.md`](docs/PHASE_01_DEVELOPER_GUIDE.md):

1. Keep frozen Phase 00 specifications (`docs/00`–`10`) unmodified unless executing an approved formal change request.
2. Preserve Hexagonal dependencies (`domain/` imports zero infrastructure/presentation dependencies).
3. Never commit `.env`, SQLite DBs, tokens, or secrets.
4. Run the full `unittest` suite locally and keep documentation synchronized with code before submitting changes.

---

## License

No `LICENSE` file is currently defined in this repository (`Not Specified / TBD`).

---

## Author

**Md Shahriar Rahman Shihab**  
GitHub: [github.com/Md-Shahriar-Rahman-Shihab](https://github.com/Md-Shahriar-Rahman-Shihab)

---

## Acknowledgements

Built with verified open-source software inspected in the workspace: [Python](https://www.python.org/), built-in `sqlite3`, [Werkzeug](https://werkzeug.palletsprojects.com/), [Pydantic](https://docs.pydantic.dev/), [python-dotenv](https://github.com/theskumar/python-dotenv), [jsonschema](https://python-jsonschema.readthedocs.io/), and [Mermaid](https://mermaid.js.org/).
