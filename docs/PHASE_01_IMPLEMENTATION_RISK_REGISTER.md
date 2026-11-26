# SERVIQ — Phase 01 Implementation Risk Register & Governance Isolation

**Baseline Document Status:** Living Phase 01 Implementation Risk Tracker (Phase 00 docs `docs/00`–`10` and `SERVIQ_PHASE_00_7..15` remain **FROZEN** and authoritative for historical Phase 00 records).

---

## 1. Core Architectural Rule for Phase 01

Phase 01.0 authorizes an executable application foundation **only with strict fail-closed isolation** around all unresolved Phase 00 security findings and Architecture Decision Records (`ADR-001` through `ADR-007`).

No component implemented in Phase 01.0 may:

1. Claim production readiness on `/health/ready` while security dependencies remain non-operational stubs.
2. Mutate or silently lock unresolved Phase 00 schemas (`OD-01`, `ADR-007` domain tables, cryptographic audit ledger, KRL/WORM schemas).
3. Accept `SERVIQ_ENV=production` or bypass `ConfigurationError` validation gates.

---

## 2. Carried-Forward Unresolved Phase 00 Findings & Controls

| Source ID | Summary Risk / Unresolved Question | Phase 01.0 Isolation Control | Location in Code | Gate to Unblock in Later Phases |
| :--- | :--- | :--- | :--- | :--- |
| `IA-00.14-01` | Cryptographic audit log / `ArchiveExpiryManifest` linkage & epoch recovery gaps | Isolated behind `cryptographic_audit_chain` stub; NOT falsely activated; `_schema_migrations` + `foundation_health_audit` strictly non-cryptographic bootstrap tables | [`security_stubs.py`](file:///e:/Project/serviq/src/serviq/infrastructure/security_stubs.py) | Formal resolution of cryptographic chain & WORM linkage spec + verified implementation |
| `IA-00.14-02` | Envelope KMS / Master KEK key hierarchy & rotation mechanics | Isolated behind `kms_key_provider` stub (`operational=False`); zero real keys or secrets stored | [`security_stubs.py`](file:///e:/Project/serviq/src/serviq/infrastructure/security_stubs.py) | Approved key management architecture & OS/HSM/KMS implementation |
| `IA-00.14-03` | Startup clock / monotonic step / WAL reconciliation invariants | Zero unverified clock-bound WAL security claims in Phase 01.0; only timestamped metadata emitted | [`migrations.py`](file:///e:/Project/serviq/src/serviq/infrastructure/migrations.py) | Verified WAL reconciliation engine + fault-injection tests |
| `IA-00.14-04` | External WORM storage immutability / object lock verification | Isolated behind `worm_anchor` stub; `/health/ready` reports `UNINITIALIZED_NONPROD_STUB` -> `503 NOT_READY` | [`services.py`](file:///e:/Project/serviq/src/serviq/application/services.py) | Real WORM adapter + `ADR-006` decision |
| `IA-00.14-05` | External Key Revocation Ledger (`KRL`) verification & cache fail-closed gates | Isolated behind `external_krl` stub (`operational=False`) | [`security_stubs.py`](file:///e:/Project/serviq/src/serviq/infrastructure/security_stubs.py) | Approved external KRL sync protocol & verifier tests |
| `IA-00.14-06` | `SERVIQ_ORG_ID` grammar & delimiter injection boundary across artifacts | Strict Pydantic validator enforces `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$` and rejects `::` / `/` at process startup | [`config.py`](file:///e:/Project/serviq/src/serviq/application/config.py) | Enforced across all future auth, RAG namespace, and DB adapters |
| `IA-00.14-07` | Verifier / specification parity & edge-case coverage gaps | Phase 01 tests independently test real failures (rollback, checksum drift, corrupt sentinel, DB down, CLI fail-closed) | `tests/` | Continuous CI regression suite across each feature phase |
| `IA-00.14-RESIDUAL-SENTINEL` | Corrupt/unreadable/stale `system_emergency_lockout.json` sentinel handling | `FileLockoutSentinelAdapter` treats ONLY `FileNotFoundError` (`ENOENT`) as safe; corrupt/stale/unreadable fail closed `503 NOT_READY` | [`security_stubs.py`](file:///e:/Project/serviq/src/serviq/infrastructure/security_stubs.py) | Preserve exact `ENOENT`-only rule when real operational lockout controller is added |
| `OD-01` | Irreversible PII crypto-erasure vs audit chain immutability conflict | No customer PII, user, or erasure tables created in Migration `0001`; irreversible deletion unimplemented | [`0001_foundation_bootstrap.sql`](file:///e:/Project/serviq/migrations/0001_foundation_bootstrap.sql) | Explicit governance sign-off on erasure architecture before PII schemas |

---

## 3. Unresolved Phase 00 Architecture Decisions (`ADR-001`–`ADR-007`)

| ADR / UQ | Pending Decision | Phase 01.0 Temporary Binding & Reversibility Boundary |
| :--- | :--- | :--- |
| `ADR-001 / UQ-01` | Final Backend Framework (`FastAPI` vs `Fastify` vs `Go`) | Temporary Flask WSGI adapter confined strictly inside `src/serviq/presentation/` behind domain/application services; zero framework types inside `domain/` or `application/`. |
| `ADR-002 / UQ-02` | Primary DB (`SQLite Profile A` vs `PostgreSQL`) | `SQLiteDatabaseAdapter` & `SQLiteTransactionManager` sit behind `DatabasePort` / `TransactionManagerPort`; SQL migrations use clean standard DDL in `migrations/`. |
| `ADR-003 / UQ-03` | LLM Runtime (`Local Ollama` vs Cloud API) | No LLM runtime loaded; isolated `llm_orchestrator` stub only. |
| `ADR-004 / UQ-04` | Vector Database / RAG Hybrid Engine | No vector index loaded; isolated `vector_rag_index` stub only. |
| `ADR-005 / UQ-05` | Frontend Framework (`React` vs `SvelteKit` vs `HTMX`) | No frontend application bootstrapped in Phase 01.0; API exposes OpenAPI 3.1.0 + `/docs`. |
| `ADR-006 / UQ-06` | Object / Attachment / WORM Store | No filesystem or S3 WORM store activated; `worm_anchor` isolated stub. |
| `ADR-007 / UQ-07` | Full Schema Governance & Auth / RBAC Strategy | Foundation tables (`_schema_migrations`, `foundation_runtime_state`, `foundation_health_audit`) exclude unapproved user/credential PII tables (`OD-01`). Phase 01.1 adds Hexagonal identity/auth ports, RBAC roles (`Admin`, `Support_Manager`, `Support_Agent`, `Customer_API`), deny-by-default server authorization, tenant isolation, and fail-closed `DisabledFailClosedAuthProvider` alongside a non-prod-only `DevelopmentStaticAuthProvider`. |
