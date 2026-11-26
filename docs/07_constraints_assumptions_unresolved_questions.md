# SERVIQ: AI Support Operations Platform
## Document 07: Constraints, Assumptions & Unresolved Questions

**Document Identifier:** SERVIQ-DOC-07-CONSTR-ASSUMP  
**Version:** 1.5.0-REMEDIATED  
**Status:** Remediated for Phase 00.15 Targeted Surgical Remediation (`D_total` Conservation, `lease_epoch` KRL Fences, Contiguous KRL Prefix, Writer-Lock `WAL_tip == DB_tip` & Fail-Closed Corrupt Emergency Sentinel; All `ADR-001`–`007` & `UQ-01`–`07` Remain `UNRESOLVED`)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (Principal Architect, Security Architect, Senior PM, Business Analyst)

---

### 1. Hard Engineering Constraints

The development and operational design of Serviq are strictly bounded by eight mandatory engineering constraints:

| Constraint ID | Constraint Category | Description & Operational Impact |
| :--- | :--- | :--- |
| **CON-01** | **Team Size** | **Solo Developer:** All architecture, development, testing, documentation, and evaluation are executed by a single engineer. Complex multi-service orchestration (e.g., distributed Kubernetes, separate microservice repositories) is prohibited. |
| **CON-02** | **Host Operating System** | **Windows Environment:** Development, builds, and test runs execute natively in a Windows 10/11 environment. Scripts, path handling, and background processes must be fully cross-platform compatible without relying on Linux-only binaries. |
| **CON-03** | **Physical Memory Ceiling** | **8GB RAM Host:** The host machine has only 8GB total physical RAM. Combined Serviq processes (backend, frontend, local indices, test runners) must consume $\le 3.5\text{ GB}$ peak memory to avoid thrashing or crashing the host operating system. |
| **CON-04** | **Compute Acceleration** | **Zero Dedicated GPU:** The host machine has no dedicated NVIDIA/CUDA hardware. All local computations (tokenization, chunking, lexical search, vector similarity, evaluation scoring) must run efficiently on standard x86 CPU. |
| **CON-05** | **Technology Stack Neutrality** | **No Premature Tech Decisions in Phase 00:** The final programming language, web framework, database, vector library, and frontend stack are intentionally uncommitted in Phase 00 to preserve architectural objectivity. |
| **CON-06** | **Cost & Service Tier** | **Free-Tier / Low-Cost Services:** Platform design must favor open-source components and free-tier/low-cost external APIs (e.g., free-tier LLM API access) to ensure zero required capital expenditure for development and demonstration. |
| **CON-07** | **Inference Sourcing** | **External LLM API Permitted:** Since high-parameter LLM inference cannot run locally on an 8GB RAM CPU-only machine without extreme latency, generation and high-level NLI reasoning may leverage external commercial/open-weight LLM APIs. |
| **CON-08** | **Infrastructure Simplicity** | **Minimal Operational Surface:** Eliminate heavy external infrastructure dependencies (e.g., Apache Kafka, Redis clusters, multi-node Elasticsearch) in favor of lightweight, embedded or single-process alternatives. |

---

### 2. Confirmed Product & Domain Assumptions

The following operational assumptions are validated and agreed upon as the basis for requirements:

1. **ASM-01: Document Format Primacy:** Enterprise customer support knowledge primarily resides in textual documentation—specifically Markdown files, plain text policies, and standard digital text PDF manuals. Scanned image PDFs requiring heavy OCR are outliers and can be excluded from MVP.
2. **ASM-02: Document Language:** In Phase 01 MVP, all ingested customer support documentation and incoming customer tickets are written in English. Multi-lingual translation layers are deferred to post-MVP.
3. **ASM-03: External API Availability:** Stable, internet-accessible external LLM APIs (e.g., Google Gemini API, OpenAI API, Anthropic Claude API, or Groq) are reachable from the development host for answer generation and embedding generation (if remote embeddings are used).
4. **ASM-04: Human Review Availability:** Support organizations employing Serviq have qualified human agents available during business hours to inspect, edit, and approve response drafts in the HITL workbench.
5. **ASM-05: Ingestion Frequency:** Knowledge base updates in customer support are periodic (e.g., weekly or monthly product release updates), not continuous real-time streaming updates (e.g., financial tickers). Batch ingestion is therefore fully acceptable.
6. **ASM-06: Query Length & Complexity:** Most customer support tickets range between 15 and 200 words. Extremely long multi-page customer essays will be truncated or summarized prior to retrieval.
7. **ASM-07: Single-Organization Deployment for MVP (`OrgID` Delimiter Policy & Slug Grammar Safety — `IA-00.12-09`):** The initial MVP deployment targets a single organization or product suite configured via `SERVIQ_ORG_ID` strictly matching `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$` (min length `1`, max `63`, lookahead-free RE2/Python/JS portable under `CON-05`/`ADR-001` Option C). Policy enforces alphanumeric first and last characters `[a-z0-9]`, **forbids leading/trailing `-`/`_` AND forbids field/path separators (`"::"`, `"/"`, spaces, non-ASCII, uppercase)**, while **explicitly permitting single or consecutive internal hyphens/underscores** (`"org-1"`, `"a_b"`, `"a--b"`). Combined with single configurable `SERVIQ_DEFAULT_PHONE_REGION`, slash-free UUID `record_id` components, and canonical `.ffffffZ` timestamps (`NFR-SEC-002`), this eliminates multi-tenant SaaS DB partitioning in Phase 01–02 while preserving clean post-MVP (`v1.3`) tenant isolation.

---

### 3. Canonical Architecture Decision Record (ADR) Registry & Unresolved Questions (P0.4 Reconciled)

To eliminate earlier cross-document numbering collisions involving `ADR-004` and `ADR-005`, SERVIQ establishes **one canonical seven-entry ADR/UQ registry** for Phase 01. All architectural selections remain strictly **`UNRESOLVED`** under Phase 00 governance HOLD.

#### 3.1 Canonical ADR Registry & Legacy Identifier Reconciliation

| Canonical ADR | Linked UQ | Canonical Decision Domain | Decision Owner | Current Status | Reconciled Historical References (Do Not Reuse Legacy Numbers) |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **ADR-001** | `UQ-01` | Backend Language, Runtime Ecosystem, RFC 8785 Serializer & Key-Handling Memory Model | Principal Architect & AppSec Engineer | **UNRESOLVED** | Formerly also split across `ADR-001/004` (`docs/02:111`) and `ADR-004` (`docs/02:206`) for JCS serializer & native memory arenas; consolidated into `ADR-001`. |
| **ADR-002** | `UQ-02` | Primary Database, Audit Log Store, WAL Persistence & Dual-Index Storage | Principal Architect & RAG Engineer | **UNRESOLVED** | Consistent across all documents (`docs/02`, `docs/06`, `README.md`). |
| **ADR-003** | `UQ-03` | Dense Embedding Model & Inference Location (Local CPU vs. Remote API) | AI/ML Engineer | **UNRESOLVED** | Consistent across all documents. |
| **ADR-004** | `UQ-04` | Citation Verification & Semantic Entailment Mechanism | AI/ML Engineer & QA Architect | **UNRESOLVED** | Canonical ownership reserved strictly for **Citation Verification** (detached from legacy runtime/JCS references now mapped to `ADR-001`). |
| **ADR-005** | `UQ-05` | Agent HITL Workbench Frontend UI Framework | Principal Architect & Frontend Lead | **UNRESOLVED** | Canonical ownership reserved strictly for **Agent UI Framework** (detached from legacy KMS/WORM references now mapped to `ADR-007`). |
| **ADR-006** | `UQ-06` | External LLM Inference Provider, Retention SLA & Fallback Adapter | AI/ML Engineer & AppSec Engineer | **UNRESOLVED** | Added to `docs/07` in Phase 00.7 to match `README.md` Section 9. |
| **ADR-007** | `UQ-07` | KMS, Key Wrapping Store, Durable Tombstone Registry & WORM Checkpoint Infrastructure | AppSec Engineer & Systems Architect | **UNRESOLVED** | Created in Phase 00.7 to resolve prior collision where Cloud KMS and WORM storage were misreferenced as `ADR-005` (`docs/02:123, 144, 212`, `README.md` §16). |

---

#### 3.2 Unresolved Questions Deferred to Phase 01

#### UQ-01 (ADR-001): Backend Programming Language, Runtime Ecosystem, JCS Serializer & Key-Handling Model
- **Question:** Which backend language, web framework, strict RFC 8785 serializer package, and key-handling memory model balance 8GB RAM CPU performance, typing safety, solo-developer velocity, and secret-zeroization defense-in-depth?
- **Why It Matters:** Governs runtime memory overhead (`CON-03`), cross-language JCS conformance (`NFR-SEC-004`), and whether PS-DEK/HMAC keys live solely in garbage-collected managed memory or inside isolated native memory buffers (`AUD-032`).
- **Available Options:**
  - *Option A:* Python 3.11+ (FastAPI + audited `rfc8785` library + optional C/Rust FFI or `ctypes` buffer isolation).
  - *Option B:* TypeScript / Node.js (Fastify + native V8 ES6 `Number.toString()` + strict duplicate-key/surrogate JCS wrapper; subject to JS string immutability caveats).
  - *Option C:* Go (low memory baseline, single Windows binary, explicit byte-slice zeroing, `zerolog`/strict typing, fewer mature local RAG libraries).
- **Constraints:** `CON-01` (solo developer), `CON-02` (Windows 10/11 build/runtime compatibility without fragile native compiler toolchains unless prebuilt), `CON-03` ($\le 1.2\text{ GB}$ idle / $\le 3.5\text{ GB}$ peak RAM), `CON-04` (0 GPU).
- **Dependencies:** Drives adapter implementation for `ADR-002`, `ADR-003`, `ADR-004`, and FFI boundaries for `ADR-007`.
- **Evidence Required:** Windows 8GB RAM idle/peak benchmark; RFC 8785 conformance verification across Vectors 1–10 (including duplicate-key and lone-surrogate rejection); evaluation of `VirtualLock` quota & native zeroizable buffer trade-offs; E.164 `libphonenumber` port availability.
- **Decision Owner:** Principal Software Architect & Application Security Engineer.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-02 (ADR-002): Primary Persistence, Audit Store, WAL & Dual-Index Storage Architecture
- **Question:** How should relational tickets, audit log chains, shared single-node `system_runtime_state`, single-row `UNIQUE(erasure_op_id)` `erasure_reservations` (`lease_epoch` & unified `D_total = S_spooled + R_4b + R_4a <= 100` accounting), `startup_coord_lock`, readiness/KRL/clock coordination (`max_seen_utc` server-only, `first_unanchored_utc`, contiguous `local_audited_krl_seq` prefix, `tombstone_sync_incomplete`, `erasure_recovery_spool`), local staging WAL/durability guarantees, dense vectors, and sparse BM25 lexical postings be persisted with atomic consistency under the 8GB RAM ceiling and `CON-08` (excluding Redis/Kafka)?
- **Why It Matters:** Must enforce atomic dual-index commits (`NFR-REL-002`), satisfy either conditional WAL/DB **Profile A** (single ACID file DB/WAL tx) or **Profile B** (**Cross-Worker Serialized Writer Lock** enforcing pre-write **`WAL_tip == DB_tip`** reconciliation + single atomic `k`-event `SHA-256` WAL frame `fsync -> idempotent DB commit with independent UNIQUE(seq) & UNIQUE(audit_idempotency_key) -> ACK`, strictly ordered WAL-ahead replay BEFORE `N_local == N_anchored`) at `N_unanchored + R_4a + k <= 500` (`NFR-SEC-004`, `IA-00.14-01/03`), execute **Step 0 atomic unified conservation reservation** BEFORE External KRL commits, serialize cold-boot reconciliation via `startup_coord_lock`, provide **`TTL=0ms` shared cross-worker `/health/ready` (`<= 100ms`, fail-closed under lock contention `READINESS_STATE_UNAVAILABLE`, paired with shared host emergency sentinel `system_emergency_lockout.json` where `ENOENT` is the ONLY safe absent signal and corrupt/truncated/unreadable/stale sentinels fail closed `503 NOT_READY`)**, support `TICKET_BODY` vs slash-delimited `TICKET_MESSAGE` `AAD` encryption (`IA-00.12-09`), support async Phase B index compaction (`NFR-SEC-002`), and avoid multi-daemon memory bloat.
- **Available Options:**
  - *Option A:* Embedded SQLite (with `sqlite-vec` / FAISS + FTS5 + transactional WAL audit staging, `PRAGMA secure_delete=ON`, periodic `VACUUM`) — single-file, zero external daemon.
  - *Option B:* Embedded ChromaDB/Qdrant + BM25 file store + SQLite relational/audit DB (requires two-phase transactional compensation across stores).
  - *Option C:* PostgreSQL (`pgvector` + `tsvector`) — strong ACID/row-locking concurrency, higher background RAM and Windows setup overhead.
- **Constraints:** `CON-03` ($\le 1.5\text{ GB}$ for 50k chunks), `CON-08` (minimal infra surface), `NFR-REL-002` (0 orphaned chunks), `NFR-SCAL-002` (5 concurrent sessions).
- **Dependencies:** Depends on `ADR-001` language drivers; constrains backup/purge procedures in `NFR-SEC-002`.
- **Evidence Required:** 50,000-chunk storage footprint measurement; p95 hybrid retrieval latency ($\le 300\text{ms}$); abrupt kill-process crash rollback POC; atomic boundary lock test under 5 concurrent writers at $N=499$.
- **Decision Owner:** Principal Software Architect & RAG Systems Engineer.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-03 (ADR-003): Dense Embedding Model: Local CPU vs. Remote API
- **Question:** Should dense vector embeddings be computed locally on host CPU or via an external managed embedding API?
- **Why It Matters:** Local embeddings eliminate outbound text exposure before retrieval indexing and carry zero token cost, whereas remote APIs avoid ~250–300MB local RAM residency (`CON-03`) at the expense of API rate limits and external privacy boundaries.
- **Available Options:**
  - *Option A:* Lightweight quantized local CPU model (e.g., ONNX `all-MiniLM-L6-v2` / `bge-small-en-v1.5`).
  - *Option B:* Remote Embedding API (paired with pre-flight PII masking under `NFR-SEC-002`).
- **Constraints:** `CON-03` (8GB RAM), `CON-04` (0 GPU), `CON-06` (free/low-cost), `NFR-PERF-001/004` ($\le 300\text{ms}$ retrieval p95, $\ge 5\text{ pgs/s}$ ingestion).
- **Dependencies:** `ADR-001` runtime bindings, `ADR-002` vector dimension compatibility, `ADR-006` API provider credentials (if remote).
- **Evidence Required:** CPU memory working-set delta and throughput benchmark on Windows; retrieval recall (`Hit@5`) comparison on sample support docs.
- **Decision Owner:** AI/ML Engineer & RAG Systems Engineer.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-04 (ADR-004): Citation Verification & Semantic Entailment Mechanism
- **Question:** Which verification architecture validates claim-to-chunk semantic entailment (`MET-CIT-02`, `FR-CIT-002`) within the $\le 450\text{ms}$ verification latency budget without exceeding host RAM limits?
- **Why It Matters:** Pure lexical overlap misses valid paraphrases (`false abstentions`), while heavy local cross-encoders consume CPU RAM alongside embeddings, and remote LLM judges increase E2E latency and API cost.
- **Available Options:**
  - *Option A:* Deterministic lexical/entity/numeric invariant checks only (fastest, zero extra RAM, weak paraphrase recall).
  - *Option B:* Quantized small local CPU NLI model (e.g., ONNX `DeBERTa-v3-small`).
  - *Option C:* Two-stage hybrid: deterministic syntactic/span/numeric checks first, escalating only ambiguous claims to lightweight local NLI or external LLM verifier.
- **Constraints:** `CON-03` (8GB RAM), `CON-04` (0 GPU), `NFR-PERF-002/003`, `MET-OPS-02` (p95 $\le 450\text{ms}$), `FR-CIT-001..003`.
- **Dependencies:** `ADR-001`, `ADR-003` (shared CPU/RAM contention), `ADR-006` (if remote fallback used), canonical `[CIT:CHUNK_UUID]` grammar.
- **Evidence Required:** CPU profiling of verification p95 latency ($\le 450\text{ms}$) concurrent with `ADR-003`; precision/recall test on numerical & paraphrased adversarial spans.
- **Decision Owner:** AI/ML Engineer & QA Architect.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-05 (ADR-005): Agent HITL Workbench Frontend UI Framework
- **Question:** Which frontend UI framework delivers synchronized side-by-side citation highlighting (`<= 50ms` DOM render), WCAG 2.1 AA accessibility, and low build/dev RAM overhead on the solo Windows host?
- **Why It Matters:** Heavy client build/SSR dev servers (e.g., full Next.js dev mode) consume 400–800MB RAM on an 8GB workstation alongside the backend and indices.
- **Available Options:**
  - *Option A:* React 18 / Vite SPA with TailwindCSS.
  - *Option B:* SvelteKit / Vite SPA with TailwindCSS.
  - *Option C:* Server-rendered HTML templates with HTMX + minimal vanilla JS highlighter and TailwindCSS.
- **Constraints:** `CON-01` (solo developer), `CON-02` (Windows), `CON-03` (RAM budget), `NFR-PERF-003` (TTI $\le 1.5\text{s}$, hover highlight $\le 50\text{ms}$ DOM), `NFR-ACC-001` (WCAG 2.1 AA / accessibility score $\ge 90$; tooling TBD per `CON-05`).
- **Dependencies:** `ADR-001` backend API contract & OpenAPI schemas (`NFR-MAINT-003`).
- **Evidence Required:** Memory footprint measurement during local hot-reload dev; automated UI accessibility & TTI prototype audit (tooling TBD in `ADR-005` per `CON-05`); span-highlighting latency measurement.
- **Decision Owner:** Principal Software Architect.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-06 (ADR-006): External LLM Inference Provider, Retention Boundary & Fallback Strategy
- **Question:** Which external LLM inference provider(s) and adapter fallback policy satisfy free-tier/low-cost development constraints (`CON-06`), strict JSON structured output reliability (`FR-GEN-002`), latency budgets (`<= 4.5s` E2E p95), and organizational data-retention policies?
- **Why It Matters:** Free-tier consumer LLM endpoints frequently enforce strict RPM/TPM rate limits (threatening the `N=1,000` stress test gate) and may apply non-zero prompt logging or training retention unless zero-data-retention (ZDR) enterprise agreements are configured.
- **Available Options:**
  - *Option A:* Google Gemini API (Free/Pay-as-you-go tier + OpenAI/Anthropic fallback interface).
  - *Option B:* OpenAI API (JSON schema structured outputs + enterprise retention opt-out).
  - *Option C:* Anthropic Claude API / Groq inference via Hexagonal LLM Port (`NFR-MAINT-001`) supporting multi-provider failover.
- **Constraints:** `CON-06` (free-tier/low-cost dev feasibility), `CON-07` (external API permitted), `NFR-REL-001` (max 3 backoff retries -> graceful fallback), `NFR-SEC-002` (pre-flight PII redaction boundary).
- **Dependencies:** `ADR-001` async HTTP client, `ADR-004` (if LLM judge option selected), `NFR-PERF-002`.
- **Evidence Required:** Published provider data-retention/DPA terms distinguishing free vs paid/ZDR tiers; structured JSON adherence test; p95 latency and rate-limit behavior under burst simulation.
- **Decision Owner:** AI/ML Engineer & Application Security Engineer.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01).

#### UQ-07 (ADR-007): KMS, Key Wrapping Store, External KRL / Fences / Tombstones, `ArchiveExpiryManifest M_K` & WORM Infrastructure
- **Question:** How should key wrapping (`Root KEK -> KWK -> PS-DEK`), authoritative **external Key Revocation List (`KRL` with `erasure_op_id`, strictly contiguous `1..krl_tip` `krl_seq`, durable `krl_fenced_leases` barrier & `lease_epoch` checks, & embedded `tombstone_ids[]`)**, Keyed Durable Erasure Tombstones, **`K_archive^(v)` lifecycle (`ACTIVE` new signing vs `VERIFY_ONLY` historical verification) & canonical 17/19-field `ArchiveExpiryManifest M_K` (`HMAC-SHA256(K_archive^(v), JCS_Bytes(ManifestBody))`)**, and WORM checkpoints (`worm_audited_krl_seq`, `worm_krl_tip_entry_sha256`, `anchored_utc`, `manifest_sha256`) reside across (a) free/local solo-developer environments (`CON-06`, `CON-08`) and (b) production enterprise deployments?
- **Why It Matters:** Resolves the cost conflict between `CON-06` (`$0` dev capex) and enterprise Cloud KMS + Object Lock WORM storage, ensures authoritative KRL + Tombstones remain segregated outside primary DB and key-store backups (`IA-08-08`), and enforces envelope `KWK` rotation without per-subject CMK cost explosion.
- **Available Options:**
  - *Option A (Dual-Profile Adapter via Hexagonal Port):* Production profile using Cloud KMS (`Root KEK / KWK` — AWS KMS / GCP Cloud KMS / Azure Key Vault) + Cloud Object Lock WORM (`S3 Object Lock` / immutable blob); Development/Demo profile using local filesystem/SQLite KMS emulator & local append-only WORM simulator with segregated OS ACLs (`CON-06`/`CON-08` compliant, explicitly documented as *non-production trust boundary*).
  - *Option B (Self-Hosted Vault + Local/MinIO WORM):* HashiCorp Vault Transit Engine (`KEK/KWK`) + self-hosted S3-compatible WORM storage (increases Windows solo-dev RAM/daemon overhead under `CON-03`/`CON-08`).
  - *Option C (Managed Cloud KMS + Dedicated Encrypted Key Store + Per-Subject Envelope Wrapping):* Single/small set of KMS-managed KEK/KWKs wrapping per-subject PS-DEK blobs in an encrypted key store, combined with KRL + scheduled KWK rotation (avoids per-subject KMS CMK fees).
- **Constraints:** `CON-03` (8GB RAM), `CON-06` (zero capex dev/demo constraint), `CON-08` (minimal operational surface), `NFR-SEC-002` (Phase A `<= 60s` logical revocation + Phase B async lifecycle), `NFR-SEC-004` (external checkpoint trust segregation).
- **Dependencies:** `ADR-001`, `ADR-002` (DB/WAL backup boundaries), `RSK-SEC-003`, `RSK-SEC-004`.
- **Evidence Required:** Cost analysis comparing per-subject CMK vs envelope `KWK -> PS-DEK`; explicit dev-vs-prod trust-boundary separation spec; simulated KWK rotation & backup-restore KRL enforcement POC; WORM API idempotent PUT + Object Lock retention verification.
- **Decision Owner:** Application Security Engineer & Principal Software Architect.
- **Current Status:** **UNRESOLVED** (Deferred to Phase 01; local-vs-prod profile boundary must be accepted by Project Owner).

---

### 4. Traceability of Constraints to Architecture Governance

```mermaid
graph TD
    CON_RAM["CON-03: 8GB RAM Ceiling"] --> DEC_EMBED["UQ-03 / ADR-003: Local vs Remote Embedding"]
    CON_RAM --> DEC_INDEX["UQ-02 / ADR-002: Embedded DB/Index Footprint"]
    CON_RAM --> DEC_UI["UQ-05 / ADR-005: Lightweight UI Framework"]
    CON_GPU["CON-04: Zero Dedicated GPU"] --> DEC_LLM["UQ-06 / ADR-006: External LLM Provider"]
    CON_GPU --> DEC_CIT["UQ-04 / ADR-004: CPU Citation Verifier"]
    CON_SOLO["CON-01: Solo Developer"] --> DEC_RUNTIME["UQ-01 / ADR-001: Runtime, JCS & Key Memory"]
    CON_COST["CON-06: Free/Low-Cost Dev"] --> DEC_KMS["UQ-07 / ADR-007: Dev Emulator vs Prod KMS/WORM"]
    CON_WIN["CON-02: Windows Environment"] --> DEC_RUNTIME
```

---

### 5. Sign-Off
All team roles have reviewed the constraints, confirmed operational assumptions, reconciled the seven-entry ADR/UQ taxonomy (`ADR-001` through `ADR-007`), and documented all unresolved decisions (`UQ-01` through `UQ-07`) strictly as open Phase 01 decisions pending governance clearance.
