# SERVIQ: AI Support Operations Platform
## Document 02: Non-Functional Requirements Specification (NFRS)

**Document Identifier:** SERVIQ-DOC-02-NFRS  
**Version:** 1.11.0-REMEDIATED  
**Status:** Remediated for Phase 00.15 Targeted Surgical Remediation (Addressing `SERVIQ-IA-00.14` Findings `IA-00.14-01`–`07` & Corrupt Emergency Sentinel Handling; Phase 01 LOCKED)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (Principal Architect, Security Architect, AppSec Engineer, QA Architect)

---

### 1. Requirements Framework & Taxonomy (AUD-008 Reconciled)

Every non-functional requirement within Serviq is assigned a unique identifier following the convention:
`NFR-[CATEGORY]-[NUMBER]`
- **CATEGORY:**
  - `SEC`: Security & Privacy (4 requirements)
  - `PERF`: Performance & Latency (4 requirements)
  - `REL`: Reliability & Fault Tolerance (3 requirements)
  - `SCAL`: Scalability & Capacity (2 requirements)
  - `MAINT`: Maintainability & Code Quality (3 requirements)
  - `RES`: Resource Consumption (3 requirements)
  - `AVAIL`: Availability & Resilience (2 requirements)
  - `ACC`: Accessibility & Usability (1 requirement)
  - `TEST`: Testability & CI/CD Readiness (2 requirements)

#### Structural Categorization: Direct Feature vs. Cross-Cutting
To eliminate architectural ambiguity (resolving **AUD-008**), all **24 Non-Functional Requirements** are partitioned into two mutually exclusive, mathematically reconciled scopes:
1. **Direct Feature NFRs (Exactly 14 Requirements):** Requirements governing specific operational features or pipeline endpoints (mapped directly to individual `FR-*` specifications):
   - `NFR-SEC-001`, `NFR-SEC-002`, `NFR-SEC-003`
   - `NFR-PERF-001`, `NFR-PERF-002`, `NFR-PERF-003`, `NFR-PERF-004`
   - `NFR-REL-001`, `NFR-REL-002`, `NFR-REL-003`
   - `NFR-SCAL-001`
   - `NFR-MAINT-003`
   - `NFR-AVAIL-002`
   - `NFR-ACC-001`
2. **Cross-Cutting Architectural Constraints (Exactly 10 Requirements):** Requirements governing system-wide properties, development host boundaries, source repository hygiene, cryptographic key management, and automated test runners:
   - `NFR-SEC-004` (Secrets segregation, key management, and HMAC audit chaining)
   - `NFR-SCAL-002` (System-wide concurrent agent capacity)
   - `NFR-MAINT-001` (System-wide Hexagonal clean architecture & vendor isolation)
   - `NFR-MAINT-002` (Codebase-wide static typing & linting compliance)
   - `NFR-RES-001` (Host-wide 8GB RAM physical ceiling: $\le 3.5\text{ GB}$ peak)
   - `NFR-RES-002` (Host-wide zero dedicated GPU requirement: 100% CPU execution)
   - `NFR-RES-003` (Workspace-wide disk footprint limit: $\le 2.0\text{ GB}$)
   - `NFR-AVAIL-001` (Pipeline-wide graceful degradation to manual queuing)
   - `NFR-TEST-001` (Codebase-wide test coverage standard: $\ge 85\%$ line coverage)
   - `NFR-TEST-002` (Local test runner execution duration: $\le 45\text{s}$ offline)

$$\text{Total NFR Count} = 14 \text{ (Direct Feature)} + 10 \text{ (Cross-Cutting)} = \mathbf{24 \text{ Requirements}}$$

---

### 2. Security, Privacy & Key Management (SEC) — Addressing AUD-010, AUD-011, AUD-016 through AUD-034 & Phase 00.7

#### NFR-SEC-001: Data Protection at Rest, in Transit & Key Lifecycle
- **Category:** Security & Privacy (Direct Feature)
- **Description:** All network communication between clients, platform services, and external LLM APIs must enforce TLS 1.3 (with fallback to TLS 1.2 minimum with forward-secret cipher suites). System-level sensitive persistent records (authentication credentials, external API tokens, session stores, and non-subject internal secrets) must be encrypted at rest using AES-256-GCM. Passwords must be hashed using salted bcrypt or Argon2 with configurable work factors. *(Subject-specific customer ticket bodies and personal audit diffs are governed separately by Per-Subject Data Encryption Keys under `NFR-SEC-002`; see the Seven-Key Separation Matrix below.)*
- **Key Management Lifecycle (AUD-011 & Phase 00.7 Env-Key Caveat):**
  - *Storage & Process Exposure Limitation:* Application-level master symmetric secrets (`SERVIQ_ENCRYPTION_KEY`, `SERVIQ_AUDIT_HMAC_KEY`) are loaded via OS environment variables or ACL-restricted keyfiles (Windows ACL restricted to service user; `0600` on POSIX). **Defense-in-Depth Caveat:** Keys passed via environment variables persist in un-locked, un-zeroizable process memory (`PEB` / `/proc/environ`) and may be inherited by child subprocesses; Phase 01 `ADR-001`/`ADR-007` should evaluate passing secrets via ACL-restricted file descriptors or KMS APIs and clearing process environments after boot, with child subprocess sanitization mandatory before spawning external parsers.
  - *Rotation:* The storage adapter must support versioned key envelopes (`v1:IV:Ciphertext:Tag`). Reading historical key versions while encrypting new records with the active key enables offline re-encryption (`serviq keys re-encrypt`).
  - *Backups:* All database snapshots and export files must be encrypted with AES-256 before writing to disk.
- **Measurable Target:** All external HTTP/WebSocket endpoints enforce TLS 1.3/1.2; zero plaintext storage of credentials, tokens, or session secrets on disk.
- **Verification Method:** Network security scanning, automated TLS cipher suite audit, and database column encryption inspection.

#### NFR-SEC-002: Multi-Surface Data Erasure, Complete PS-DEK Lifecycle, Keyed Tombstones, Archive Keys & Retention Governance (AUD-017, AUD-019, AUD-020, AUD-023–025, AUD-030–034, IA-00.12-01/02)
- **Category:** Security & Privacy (Direct Feature)
- **Description:** Customer ticket payloads, user queries, and ingested documents must pass through a pre-flight sanitization pipeline to detect and mask personally identifiable information (PII)—specifically email addresses, telephone numbers, and government identification numbers—prior to transmitting context to external LLM APIs. Payment card strings matching Luhn-validated regex patterns must be masked deterministically.
- **Seven-Key Cryptographic Separation Matrix (`P1.2` / `IA-08-10` / `IA-00.12-02`):**
  The platform strictly forbids conflating global application keys with per-subject erasure keys, KMS wrapping keys, or archival expiry signing keys. Every key class has an isolated custody and cryptographic scope:
  | Key Class | Purpose & Scope | Custody & Storage | Rotation Policy | Destruction & Erasure Role | Recovery Implication |
  | :--- | :--- | :--- | :--- | :--- | :--- |
  | **`SERVIQ_ENCRYPTION_KEY`** | Encrypts **DB backup snapshot archives**, system credentials, external API tokens, and session stores (`v1:IV:CT:Tag`) — strictly **NOT** subject PII payloads or `PS-DEK` wrapping (`IA-08-10`). | ACL keyfile / env / secrets store (`ADR-007`). | Scheduled annual or compromise rotation via `v1:IV:CT:Tag` envelope. | Rotated; never used for single-subject crypto-shredding. | Required to restore backup archives & system secrets. |
  | **Root KEK** | Master Key Encryption Key governing KMS hierarchy. | Cloud KMS HSM (prod) / Dev KMS profile (`ADR-007`). | Managed KMS rotation policy. | Never destroyed per customer. | Top of KMS wrap chain. |
  | **Key Wrapping Key (`KWK`)** | Sole wrapping key encrypting per-subject `PS-DEK` blobs stored in the Dedicated Key Store (`ADR-007`). | KMS / Vault (`ADR-007`). | Periodic rotation + post-erasure rotation cycle re-wrapping only active non-revoked `PS-DEK`s. | Old `KWK` retired/destroyed after backup/re-wrap cycle so old backup key-store blobs become undecryptable. | Without old `KWK`, historical erased wrapped blobs in old backups cannot be unwrapped. |
  | **`PS-DEK` (Per-Subject)** | Encrypts individual natural person ticket bodies (`FR-TCK-001`), agent diffs (`FR-OBS-002`), and subject WAL payloads. | Wrapped solely under `KWK` in Dedicated Key Store (`ADR-007`); short-lived cached DEK (`<=5m`) validated against KRL on every use. | Annual per-subject versioning (`v1`, `v2`, ...) preserving version map until erasure. | **Primary Subject Erasure Key:** Revoked immediately (Phase A external KRL) and purged across active store/backups (Phase B). | Destruction renders subject ciphertext computationally unrecoverable. |
  | **`SERVIQ_AUDIT_HMAC_KEY`** | Signs append-only audit hash chain (`NFR-SEC-004`, versioned epoch `audit-v1`, ...). | Isolated signing secret (`ADR-007`), segregated from encryption & WORM creds. | Out-of-band epoch rotation (`K_audit^(v2)`). | Revoked out-of-band on compromise; retained read-only to verify prior epochs. | Never shared with DB admin or external WORM bucket. |
  | **`K_tombstone^(v)`** | Computes keyed HMAC digests in Durable Erasure Tombstone Registry. | KMS / Secrets Manager (`ADR-007`). | Versioned `v1`, `v2`, ... with multi-version lookup window. | Version `v` retired only after provisional 3-year backup cycle expires. | Historical tombstones remain verifiable during retention window while protecting against dictionary brute force. |
  | **`K_archive^(v)`** | Computes HMAC-SHA256 integrity tags over canonical **`ArchiveExpiryManifest M_K`** (`^archive-v[1-9][0-9]*$`) governing post-3-year epoch retirement; **NEVER** signs live `audit_log` rows or encrypts subject PII. | Isolated CSPRNG archival key stored in External KMS / Secrets Manager (`ADR-007`; zero KMS vendor selected in Phase 00). | Epoch/periodic version rotation (`archive-v1`, `archive-v2`, ...); strictly **`ACTIVE`** keys may sign/authorize *new* manifests, while non-compromised rotated versions remain **`VERIFY_ONLY`** (read-only) solely to verify historical manifests `M_1..M_{K-1}`. | Immediate out-of-band transition to `REVOKED` / `COMPROMISED` upon compromise or decommission; never signs new manifests (`REVOKED_ARCHIVE_KEY` / `COMPROMISED_ARCHIVE_KEY`) until archival governance closes with CISO & Legal/DPO approval. | **Signing (`SIGN_NEW`)**: accepts `ACTIVE` only (rejects `VERIFY_ONLY` as `RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN`, and `REVOKED`/`COMPROMISED`). **Historical verification (`VERIFY_HISTORICAL`)**: accepts `ACTIVE` or non-compromised `VERIFY_ONLY`; `REVOKED`/`COMPROMISED` fail closed (`COMPROMISED` requires out-of-band WORM `manifest_sha256` & `prev_manifest_sha256` verification + admin review). |

- **Canonical 11-Artifact Data Retention & Erasure Matrix (`P1.2` / `IA-08-08` / `IA-08-09` Reconciled):**
  *All retention durations below (except ephemeral execution buffers) represent **provisional engineering retention assumptions** pending organization-specific legal counsel review and DPIA sign-off prior to production:*
  | # | Artifact / Storage Surface | Candidate Backend (`ADR`) | Active Retention Assumption | Phase A (`<= 60s`) vs. Phase B (Async) Erasure & Derived-Data Handling |
  | :-: | :--- | :--- | :--- | :--- |
  | **1** | **Application Execution & Access Logs** | Local/Central JSON Logs (`ADR-001`) | **30 days** (`SERVIQ_LOG_RETENTION_DAYS=30`), daily rotation. | Pre-write scrubbing of credentials/cards/tokens; residual subject strings purged at daily log rotation (or redacted via Phase B log script). |
  | **2** | **Ticket Content & Identity Mapping** | Primary Relational DB (`ADR-002`) | **90 days** post-resolution (`SERVIQ_TICKET_RETENTION_DAYS=90`). | **Phase A (`<= 60s`):** Identity mapping row deleted; ticket rows excluded/deleted logically & PS-DEK revoked. **Phase B (Async):** DB compaction (`e.g., VACUUM / PRAGMA secure_delete` **only if SQLite selected in `ADR-002`**). |
  | **3** | **Cryptographic Audit Records (Live DB + WORM Archive)** | Relational DB + External WORM (`ADR-002`/`007`) | **3 years** provisional (`1,095 days`) unified with backups *(optional pre-3-year 365-day hot-DB pruning removed per `IA-08-09`)*. | **Zero in-place DB mutation during active 3-yr window.** Payload (`original draft`, `final message`, `diff`) encrypted under `PS-DEK`; crypto-shredded via Phase A/B while `payload_ciphertext` & `H_i` remain verifiable. Post-3-year expiry retires oldest sealed epoch cleanly via normative **`ArchiveExpiryManifest M_K`** (see `NFR-SEC-002` archive spec below) after Legal/DPIA authorization. |
  | **4** | **Encrypted Backups & Snapshots** | Backup Storage (`ADR-002`/`007`) | **3 years** provisional engineering assumption. | Encrypted via AES-256 (`SERVIQ_ENCRYPTION_KEY`); contains ciphertext + wrapped blobs, never plaintext DEKs. Restoring *any* backup enforces mandatory fail-closed external KRL + Tombstone replay before `/health/ready`. |
  | **5** | **Durable Erasure Tombstones & Authoritative KRL** | Independent External WORM / Ledger (`ADR-007`) | **3 years** provisional (matched to backup window). | **Both** Tombstones (HMAC digests) and **Authoritative Key Revocation List (KRL)** (including embedded `tombstone_ids[]` & monotonic `krl_seq` receipts) reside outside primary DB/key-store backups under finite object-lock governance + SHA-256 manifest checks (`IA-08-08`), expiring cleanly post-horizon via `M_K`. |
  | **6** | **Derived Data (Edit Diffs & Topic Clusters)** | Relational / Analytics Store (`ADR-002`) | Diffs: **90 days** / Audit **3 yrs**; Clusters: rebuildable. | `FR-OBS-002` diffs reside inside PS-DEK-encrypted `payload_ciphertext` (unrecoverable post-Phase A/B). `US-MGR-003` clusters store **sanitized non-PII labels linked via opaque `ticket_id`** (`topic_cluster_sources`); **Phase A** deletes links for erased tickets so Phase B cluster rebuild cleanly excludes them without storing raw PII (`IA-08-09`). |
  | **7** | **Dense Vector Embeddings** | Vector Index (`ADR-002`) | KB chunks: until doc delete; ticket vectors: **0 persistent storage**. | **Phase A (`<= 60s`):** Logical exclusion/deletion of vector IDs from query-visible results. **Phase B (Async):** Index segment compaction / HNSW/IVF graph rebuild (`CON-03` safe). |
  | **8** | **Sparse Lexical Search Indexes** | BM25 / FTS Index (`ADR-002`) | Synchronized with KB docs / active tickets (`<= 90 days`). | **Phase A (`<= 60s`):** Logical deletion from active search view/postings. **Phase B (Async):** Background inverted-index segment optimize/merge removing deleted postings. |
  | **9** | **Local WAL & Staging Queue Files** | Local Disk WAL (`ADR-002`/`007`) | Transient (`<= 60m` nominal; purged for verified `seq_end <= N_anchored_new`). | Subject payloads in WAL must be `PS-DEK`-encrypted or pre-sanitized; purged strictly for `frame.seq_end <= N_anchored_new` ONLY after WORM manifest confirmation + DB checkpoint reset (preserving newer `seq_end > N_anchored_new` frames); strictly a non-authoritative staging recovery buffer. *(Non-PII `erasure_recovery_spool` entries during WORM pause are admitted via Step 0 `CASE_4B_SPOOL` reservation capped independently at `MAX_DEGRADED_ERASURE_PENDING = 100`.)* |
  | **10** | **Temporary Processing Files** | OS Temp Dir (`ADR-001`) | Ephemeral per-request (`<= 5 minutes` max lifetime). | Unlinked immediately post-request (plus startup orphan sweep); best-effort overwrite subject to SSD wear-leveling limits below. |
  | **11** | **Exported Compliance / Evaluation Reports** | Admin Export Artifacts | Per operational release cycle. | Pre-sanitized of personal identifiers before export; audit exports contain redacted/pseudonymous `ticket_id` UUIDs only unless explicitly authorized. |
  *(External Surface Note — External LLM Provider Telemetry (`ADR-006`): Governed by provider DPA/tier retention; assumed 30-day abuse monitoring on enterprise tiers, unverified on free-tier endpoints without zero-retention DPA. Pre-flight PII masking serves as the primary boundary before payload egress.)*

- **Technical Cryptographic Erasure vs. Legal Compliance & Media Limits (`AUD-023`, `AUD-031`):**
  - *Computational Unrecoverability vs. Information-Theoretic Impossibility:* Destroying a `PS-DEK` (and rotating/purging the wrapping `KWK` after backup re-wrapping) renders encrypted AES-256-GCM ciphertext **computationally unrecoverable** under standard cryptographic assumptions (not information-theoretically impossible).
  - *Legal Compliance Boundary:* Technical crypto-shredding, logical deletion, compaction, and application purges are engineering controls supporting technical erasure workflows; they **do NOT establish or certify GDPR Article 17, GDPR Recital 26 anonymization, or CCPA legal compliance**. Formal DPIA, corporate legal counsel, and Data Protection Officer (DPO) sign-off are mandatory before production deployment.
  - *Logical Deletion vs. Physical Media Sanitization:* Logical deletion flags exclude rows from queries immediately; index compaction reclaims stale index segments; software file overwriting cannot guarantee physical NAND flash cell erasure on modern wear-leveled SSDs without OS/hardware full-disk encryption (FDE) or physical media destruction.
  - *Residual Metadata & Re-Identification Risk Assessment:* Immutable audit records retain operational metadata presenting residual linkage, singling-out, or temporal inference risks when correlated with external datasets:
    | Audit Field | Identifiability Risk | Residual Risk Type | Mitigation & Technical Rationale |
    | :--- | :--- | :--- | :--- |
    | `seq` | Negligible | Ordering only | Sequential integer; zero subject data. |
    | `timestamp` | Low to Medium | Singling Out | UTC timestamp (`YYYY-MM-DDTHH:MM:SS.ffffffZ`); required for verifiable sequencing. |
    | `agent_id` | Low | Linkage | Support staff UUID (`SYSTEM`/`CUSTOMER_API` for non-staff ops); zero direct subject PII. |
    | `ticket_id` | Medium | Linkage | Internal lowercase 8-4-4-4-12 UUID on encrypted (`AES-256-GCM`) ticket-scoped ops (`null` for all `enc_alg="NONE"` events including system ops & `DATA_ERASURE_RECORD`). Identity mapping purged in Phase A; residual linkage remains if external systems logged ticket UUID. |
    | `key_id` | Low | Reference | Non-secret PS-DEK identifier; maps to revoked/deleted key post-erasure (including on `DATA_ERASURE_RECORD`). |
    | `aad_sha256` | Negligible | Digest commitment | One-way SHA-256 over structured JCS `AAD_bytes` (`null` when `enc_alg=="NONE"`); non-invertible without knowing inputs. |
    | `action` | Negligible | Operational | Enumerated state transition (e.g., `DRAFT_APPROVED`, `DATA_ERASURE_RECORD`). |
    | `payload_ciphertext` | None (post-shredding) | Computational noise | AES-256-GCM ciphertext computationally indistinguishable from random bytes after PS-DEK purge (`b""` when `enc_alg=="NONE"`). |
    | `state_hash` | None | One-way HMAC digest | HMAC-SHA256 digest; non-invertible. |
  - *Subject Identity Segregation:* Natural person PII mappings reside in an isolated encrypted table purged in Phase A, severing operational linkage.
  - *Absolute Chain Invariance:* **Historical audit records in the database are NEVER mutated, modified, or deleted in place during the active retention window.** `payload_ciphertext`, `ciphertext_sha256`, and `state_hash` remain mathematically verifiable post-erasure. An append-only `DATA_ERASURE_RECORD` event is appended per Phase A / recovery reconciliation rules.

- **Comprehensive 11-Stage PS-DEK, Pre-Commit Erasure Reservation, Deterministic WORM-Outage Recovery & Archive Lifecycle (`AUD-024`, `AUD-032`, `AUD-034`, `IA-00.12-01`..`02`, `IA-00.12-09`):**
  1. *Generation & Subject Association (`SERVIQ_ORG_ID` Policy):* 256-bit CSPRNG key created upon first subject interaction, bound to internal `SubjectUUID` and valid `SERVIQ_ORG_ID` matching `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$` (min length `1`, max length `63`, RE2/cross-runtime safe without lookaheads under `CON-05`/`ADR-001` Option C). **Explicit Delimiter Policy (`IA-00.12-09`):** First and last characters MUST be lowercase ASCII alphanumeric `[a-z0-9]`; leading/trailing `-`/`_` (e.g., `"-a"`, `"a-"`, `"a_"`) and field/path delimiters (`"::"`, `"/"`, spaces, uppercase, non-ASCII) are strictly prohibited; internal single or consecutive hyphens/underscores (e.g., `"org-1"`, `"a_b"`, `"a--b"`) are **explicitly permitted** because HMAC Tombstone framing uses `"::"` as field separator and AAD uses structured JSON fields.
  2. *Structured JCS AAD Binding (`IA-08-07`, `IA-00.10-04`, `IA-00.12-09` — Canonical Timestamp, Slash-Free UUID & Turn Binding):*
     AES-256-GCM binds **`AAD_bytes = JCS_Bytes({"creation_epoch_utc": "<YYYY-MM-DDTHH:MM:SS.ffffffZ>", "key_version": <int 1..2^53-1>, "org_id": "<SERVIQ_ORG_ID>", "record_id": "<record_id>", "record_type": "AUDIT_LOG" | "TICKET_BODY" | "TICKET_MESSAGE", "subject_uuid": "<lowercase_uuid>"})`** (committed into encrypted audit rows via `aad_sha256 = SHA256(AAD_bytes)`).
     - **Timestamp & Component Format Enforcement:** `creation_epoch_utc` MUST follow canonical 6-fractional-digit RFC 3339 `.ffffffZ` format (identical to `Payload_i.timestamp`, e.g., `"2026-11-25T00:00:00.000000Z"`). `subject_uuid`, `<ticket_uuid>`, and `<message_uuid>` MUST conform strictly to lowercase 8-4-4-4-12 UUIDv4 regex `^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$` (containing **zero `/` characters**).
     - **Conversation Granularity Rule (`FR-CONV-001` / `ADR-002` Neutral):**
       - For `"AUDIT_LOG"`: `record_id` MUST match decimal integer string `^[1-9][0-9]*$` (`seq` within `1..2^53-1`, zero `/`).
       - For `"TICKET_BODY"`: `record_id` MUST match `"<ticket_uuid>"` (strict lowercase 8-4-4-4-12 UUID, zero `/`).
       - For `"TICKET_MESSAGE"` (multi-turn per-message encryption under `FR-CONV-001`): `record_id` MUST match `"<ticket_uuid>/<message_uuid>"` with **exactly one `/` separating two valid slash-free lowercase 8-4-4-4-12 UUIDs** (regex `^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`), structurally preventing path/turn collision.
     - *Security Property (Worked Substitution Threat):* Because `record_type` and `record_id` enter `AAD_bytes` natively, copying a valid `(ciphertext, iv, tag)` from `tickets` (`TICKET_BODY` `t_1` -> `t_2`), across turns (`TICKET_MESSAGE` `m_1` -> `m_2`), or between `tickets` and `audit_log` of the **same customer under the same `PS-DEK`** fails AEAD tag authentication immediately under DB-only compromise (`Threat A`).
  3. *Envelope Wrapping Architecture (`KWK` vs. Per-Subject `CMK` — `AUD-034` / `ADR-007`):* Root `KEK` and `KWK` reside in KMS (prod) / Dev KMS Emulator (`ADR-007`). `PS-DEK` blobs are encrypted solely under `KWK` inside an isolated Dedicated Key Store (avoiding per-subject cloud KMS CMK fees/quotas under `CON-06`).
  4. *Versioning & Scheduled Rotation:* `PS-DEK`s increment integer versions (`1`, `2`, ...; string ref `"<psdek_id>:v<int>"`). Annual rotation re-wraps active ticket data while preserving prior versions only until erasure.
  5. *Replication & Backup Isolation:* Dedicated Key Store is segregated from primary DB snapshots. Primary DB backups hold ciphertext only, never unwrapped DEKs; archival snapshot encryption uses `SERVIQ_ENCRYPTION_KEY`.
  6. *Multi-Worker Memory Caching, KRL-Before-Use & Zeroization Limitations (`IA-08-10`, `IA-00.10-03`, `CON-08`):*
     - **Authoritative Shared Coordination + Live KRL Verification (`CON-08` Compliant):** Without external caches/brokers (`CON-08`), unwrapped `PS-DEK` caches in worker RAM (`TTL <= 5m`) are subordinate to **Authoritative External KRL** (`ADR-007`) and **shared single-node `system_runtime_state.krl_generation_token`** (`ADR-002`). On **every** DEK access (cache hit or cold unwrap), the worker verifies local `cache_krl_gen == system_runtime_state.krl_generation_token`, confirms external KRL reachability within a bounded freshness window (`<= 5s` heartbeat or direct check on mismatch, bounded cleanly so multi-worker invalidation + logical purge complete `<= 60s`), and rejects immediately (`is_revoked == true -> HTTP 403/410` or KRL/shared-state unreadable -> **fail-closed `HTTP 503`** updating shared state & emergency lockout sentinel).
     - *Defense-in-Depth Locking & Eviction:* OS virtual page locking (`VirtualLock` on Windows / `mlock` on POSIX) attempts to prevent OS swap, with explicit `SecureZeroMemory` / `explicit_bzero` on eviction or `TTL=0` / `SERVIQ_REQUIRE_MEMLOCK=true` fallback on quota errors.
     - *Runtime & Host Limitations (Honest Boundary):* Managed GC compaction (`ADR-001`), string immutability, Windows hibernation (`hiberfil.sys` persisting locked physical RAM), crash dumps, and `SIGKILL`/OOM kills prevent absolute RAM zeroization guarantees. Local `$0` dev setups (`ADR-007` Option A) assume operator disabling of Windows Error Reporting (`WER LocalDumps`) and OS disk encryption (BitLocker/FDE) solely as local workstation hygiene—NEVER production isolation controls.
  7. *Erasure Authorization & Stable Identity:* Dual-operator or MFA-authenticated trigger assigns a unique caller/operation UUIDv4 **`erasure_op_id`** (stable HTTP/retry idempotency key `NFR-REL-03`).
  8. *Decoupled Two-Phase Erasure, Pre-Commit Step 0 Unified Conservation, KRL Lease-Epoch Fencing & Deterministic WORM-Outage Recovery (`IA-08-08`, `IA-00.10-01/02`, `IA-00.12-01`, `IA-00.14-01/02`):*
     - **Independent Audit vs. Degraded Capacity Counters & Unified Conservation (`D_total <= 100`):**
       Case 4A capacity (`N_unanchored`) and unified degraded erasure commitments (`D_total`) are tracked via independent atomic counters in `ADR-002` `system_runtime_state` (forbidding `max_krl_seq - last_audited_krl_seq`):
       - `audit_log_seq_tip` (`N_local`): highest monotonically assigned `seq` locally committed in `audit_log` (never derived from physical `COUNT(*)`).
       - `N_anchored`: highest cumulative `seq` confirmed in the External WORM checkpoint manifest.
       - `N_unanchored`: locally committed unanchored records (`audit_log_seq_tip - N_anchored`, excluding sealed historical quarantine intervals; `0..500`).
       - `krl_committed_seq` (`krl_tip`): highest contiguous `krl_seq` persisted in Authoritative External KRL (`1, 2, ..., krl_tip`).
       - `local_audited_krl_seq` vs. `worm_audited_krl_seq`: `local_audited_krl_seq` tracks the **strictly contiguous gap-free prefix `[1..P]`** of `krl_seq` entries whose `DATA_ERASURE_RECORD` (`audit_idempotency_key="erasure:"+erasure_op_id`) is locally committed in `audit_log`, NEVER scalar `max(local_audited_krl_seq, krl_seq)`. `worm_audited_krl_seq` tracks the contiguous prefix `[1..worm_audited_krl_seq]` anchored in External WORM (`manifest.worm_krl_tip_entry_sha256` binds that entry's `entry_sha256`).
       - `S_spooled` (`pending_degraded_spool_count`): distinct `erasure_op_id` rows waiting in `erasure_recovery_spool` (Case 4B / converted `4A->4B` erasures awaiting `audit_log` commit).
       - `R_4b` (`reserved_degraded_capacity_count`): active in-flight reservations (`status IN ('RESERVED', 'REAPING_FENCED', 'RECONCILING_KRL_COMMITTED')`) with `reservation_class="CASE_4B_SPOOL"`.
       - `R_4a` (`reserved_4a_audit_slots`): active in-flight reservations (`status IN ('RESERVED', 'REAPING_FENCED', 'RECONCILING_KRL_COMMITTED')`) with `reservation_class="CASE_4A_AUDIT"`.
       - **Unified Degraded-Budget Conservation Invariant (`D_total <= MAX_DEGRADED_ERASURE_PENDING = 100`):**
         $$\mathbf{D_{\text{total}} = S_{\text{spooled}} + R_{4\text{b}} + R_{4\text{a}} \le 100}$$
         Because any active `CASE_4A_AUDIT` erasure (`R_4a`) can hit WORM timeout (`Delta_T_mono >= 3600s`) or slot boundary mid-Phase-A and require `4A -> 4B` conversion at Step 4, **EVERY** Case 4A and Case 4B Step 0 admission reserves from this single shared `D_total` budget! No combination of concurrent Case 4A admissions, Case 4B admissions, `4A -> 4B` conversions, completions, or expiries can exceed `100` un-audited erasures (`S_spooled <= 100`, `D_total <= 100`). Integer underflow, missing counter, or counter-table mismatch fails closed (`HTTP 503`).
     - **Phase A — Atomic Step 0 Admission, Fence-Before-Release Reaper & Non-PII Recovery (`<= 60 seconds` target):**
       - *Step 0 (Single Serializable ACID Transaction — Single-Row `UNIQUE(erasure_op_id)` + Monotonic `lease_epoch` + Unified Gate):*
         Execute inside one serializable ACID transaction over `system_runtime_state` and `erasure_reservations` (`UNIQUE(erasure_op_id)`):
         - **External KRL Readiness Gate:** Verify Authoritative External KRL + Tombstone storage are reachable; if unreachable, fail closed `HTTP 503 (ALERT_KRL_UNAVAILABLE)` with ZERO capacity changes, ZERO KRL writes, and ZERO deletions.
         - **Retry & Terminal Idempotency (`UPDATE` CAS on Existing `erasure_op_id`):** Lookup `erasure_reservations` by `erasure_op_id` AND `audit_log` (`audit_idempotency_key="erasure:"+erasure_op_id`):
           1. If `audit_log` already holds committed `DATA_ERASURE_RECORD` or reservation is `COMMITTED`/`SPOOLED`/`DRAINED`: return existing receipt idempotently with **`0` counter delta** (`no double decrement/increment`).
           2. If reservation is active (`RESERVED`, `REAPING_FENCED`, `RECONCILING_KRL_COMMITTED`): adopt safely (same active lease) or reject concurrent duplicate caller cleanly without changing `R_4a`/`R_4b`.
           3. If reservation is terminated pre-KRL (`EXPIRED_RELEASED` or `ABORTED_PRE_KRL`): **MUST NOT insert a duplicate row** (would violate `UNIQUE(erasure_op_id)`). Instead execute **atomic `UPDATE` CAS** on that existing row (`WHERE erasure_op_id = ? AND status IN ('EXPIRED_RELEASED', 'ABORTED_PRE_KRL')`), bumping **`lease_epoch = max(old.lease_epoch + 1, external_krl_min_allowed_epoch)`**, assigning fresh `reservation_class`, `owner_worker_id`, `expires_at_utc = server_now_utc + 120s`, `status = "RESERVED"`, and atomically enforcing the exact Case 4A/4B admission gate below (`+1` to `R_4a` or `R_4b`).
         - **Case 4A Admission Path (`breaker_state` in `NORMAL`/`WARNING` AND $\Delta T_{\text{mono}} < 3540\text{s}$ AND `N_unanchored + R_4a + 1 <= 500` AND `D_total + 1 <= 100`):** Persist/CAS `reservation_class="CASE_4A_AUDIT"`, `lease_epoch >= 1`, `status="RESERVED"`, `expires_at_utc=server_now_utc + 120s`, and atomically **`R_4a += 1`** (`D_total += 1`). Concurrent customer ingress checks `N_unanchored + R_4a + k <= 500`, blocking traffic from stealing `#500`. If `N_unanchored + R_4a + 1 <= 500` fails or `Delta_T_mono >= 3540s` while `D_total + 1 <= 100`, route to Case 4B below; if **`D_total + 1 > 100`**, immediately reject fail-closed **`HTTP 503 (ERASURE_AUDIT_BACKLOG_FULL)`**!
         - **Case 4B Degraded Path (`(WRITE_PAUSED_DEGRADED OR N_unanchored + R_4a >= 500 OR Delta_T_mono >= 3540s)`):** Enforce **`D_total + 1 <= 100`**. If violated, immediately **reject fail-closed `HTTP 503 (ERASURE_AUDIT_BACKLOG_FULL)`** and alert Security Ops **with ZERO External KRL writes and ZERO local PII deletions executed**. Otherwise persist/CAS `reservation_class="CASE_4B_SPOOL"`, `lease_epoch >= 1`, `status="RESERVED"`, `expires_at_utc=server_now_utc + 120s`, and atomically **`R_4b += 1`** (`D_total += 1`).
         - **Atomically Guarded `4A -> 4B` Mid-Flight Conversion (Zero `D_total` Net Delta):** If a valid `CASE_4A_AUDIT` reservation encounters `WRITE_PAUSED_DEGRADED`, `Delta_T_mono >= 3600s`, or `N_unanchored + 1 > 500` before Step 4 commit, Step 4 executes an atomic CAS transition (`WHERE status IN ('RESERVED', 'REAPING_FENCED', 'RECONCILING_KRL_COMMITTED') AND reservation_class = 'CASE_4A_AUDIT'`) rewriting `reservation_class="CASE_4B_SPOOL"` with **`R_4a -= 1` and `R_4b += 1`** (**net `D_total` delta `= 0`**), immediately followed by Step 4 Case 4B spool persistence (`S_spooled += 1`, `R_4b -= 1`, **`D_total` delta `= 0`**). Because `R_4a` was counted inside `D_total` at Step 0, `4A -> 4B` can **NEVER** fail capacity or exceed `100`!
         - **Reservation TTL (`RESERVATION_TTL_S = 120s`) & Fence-Before-Release Reaper Protocol:** Expired reservations (`server_now_utc > expires_at_utc` in `RESERVED`, observing `lease_epoch = L`) **MUST NEVER be released before external fencing**:
           1. Atomically transition `erasure_reservations` `RESERVED -> REAPING_FENCED` (keeping `R_4a`/`R_4b` held, recording `lease_epoch = L`).
           2. **Fence on Authoritative External KRL FIRST:** Submit atomic fence `(erasure_op_id, min_allowed_epoch = L + 1)` to External KRL **`krl_fenced_leases`**. Any subsequent late Step 1b commit attempt by the partitioned worker presenting stale `lease_epoch = L < min_allowed_epoch` MUST be atomically rejected by External KRL (`KRL_STALE_LEASE_EPOCH`), preventing Reaper-vs-Worker TOCTOU split-brain!
           3. **Fail Closed on Unknown Network/Timeout:** If the KRL fence or existence lookup returns a network error or timeout, leave reservation in `REAPING_FENCED` (**NEVER release capacity**) and retry safely.
           4. **Post-Fence Resolution:** Only after External KRL confirms `min_allowed_epoch >= L + 1`, query External KRL by `erasure_op_id`: if **absent** -> CAS `REAPING_FENCED -> EXPIRED_RELEASED` and decrement `R_4a -= 1` or `R_4b -= 1`; if **present** -> CAS `REAPING_FENCED -> RECONCILING_KRL_COMMITTED` (advancing local `lease_epoch = L + 1`, capacity stays held) and drive Steps 1b–4 to completion.
       - *Step 1a (Precompute Before Purge):* While local identity mapping still exists (or from verified erasure inputs), compute all normalized `TombstoneID[]` HMAC digests (`norm_v`), ensuring zero PII ever enters external KRL logs.
       - *Step 1b (Authoritative External KRL + Lease-Epoch Guard + Partial Tombstone Repair):* Submit `(erasure_op_id, lease_epoch)` and immutable **`KRLRevocationEntry`** (`UNIQUE(erasure_op_id)`) to **Authoritative External KRL** (`ADR-007`):
         `{erasure_op_id, krl_seq (strictly contiguous >= 1), lease_epoch, revoked_key_id ("<psdek>:v<int>"), tombstone_ids[], actor_id (operator UUID | "SYSTEM"), krl_committed_utc (.ffffffZ — external evidence only), entry_sha256}`
         and idempotently upsert `tombstone_ids[]` into **Durable Erasure Tombstone Registry**. External KRL rejects any write with `lease_epoch < krl_fenced_leases[erasure_op_id]` (`KRL_STALE_LEASE_EPOCH`). If pre-KRL write fails or rejects on stale epoch, abort cleanly (`HTTP 503`, `ALERT_KRL_UPDATE_FAILED`), CAS `RESERVED -> ABORTED_PRE_KRL` (`R_4a -= 1` or `R_4b -= 1`), and zero deletions occur. If KRL commit succeeds (`Step 1b` irreversible!) and Tombstone batch upsert partially fails:
         1. Execute bounded synchronous retry (`3` rapid retries inside Phase A) from `KRLRevocationEntry.tombstone_ids[]`.
         2. **Immediate Live Fail-Closed Re-Ingestion Protection:** If Tombstone Registry still fails partial writes while the process remains alive, immediately set shared `system_runtime_state.tombstone_sync_incomplete = true` (recording `synced_tombstone_krl_seq < krl_tip`), trigger async repair (`<= 5s`), and return `HTTP 503 (TOMBSTONE_SYNC_DEGRADED)`. While `tombstone_sync_incomplete == true`, **subject-ingestion pipelines MUST cross-check un-synced `KRLRevocationEntry.tombstone_ids[]` (`krl_seq > synced_tombstone_krl_seq`) directly against External KRL before admitting any subject**, guaranteeing zero re-ingestion even without a restart!
       - *Step 2 (Cross-Worker RAM Eviction):* Atomically increment shared single-node `system_runtime_state.krl_generation_token` + evict local `PS-DEK` cache so all workers fail KRL checks immediately.
       - *Step 3 (Idempotent Local Logical Deletion — `CON-03` Safe):* Idempotently delete PII identity mapping rows, logically exclude/delete ticket rows, remove vector IDs from query-visible results, unlink BM25 views/postings, and delete `topic_cluster_sources` `ticket_id` links (**NEVER blocking on `VACUUM`, dense graph rebuild, BM25 merge, cluster rebuild, or SSD physical block erasure**).
       - *Step 4 (Audit Commitment OR Spool Persistence — Contiguous Prefix & Atomic Counter Release):*
         - **Case 4A (`CASE_4A_AUDIT` valid `< 3600s` & `N_unanchored + 1 <= 500`):** Acquire cross-worker serialized writer lock, append canonical **`DATA_ERASURE_RECORD`** (`enc_alg="NONE"`, `key_id=<revoked_psdek>`, `agent_id=actor_id`, `ticket_id=null`, `ciphertext_len=0`, `ciphertext_sha256=SHA256(b"")`, `aad_sha256=null`, `enc_iv=null`, `enc_tag=null`, `timestamp=max(server_now_utc, last_audit_timestamp_utc)`, `audit_idempotency_key="erasure:"+erasure_op_id`, plus non-`Payload_i` evidentiary metadata `krl_seq` and `external_evidence_utc=krl_committed_utc`) directly into `audit_log` (`seq = head + 1`, updating `max_seen_utc = max(max_seen_utc, server_now_utc)` & `first_unanchored_utc` if `N_unanchored` becomes `1`), CAS reservation -> `COMMITTED`, decrement **`R_4a -= 1`** (`D_total -= 1`), and advance `local_audited_krl_seq` **strictly along the contiguous gap-free prefix `[1..P]`** present in `audit_log` (never skipping a missing predecessor `krl_seq`).
         - **Case 4B (`WRITE_PAUSED_DEGRADED` or converted `4A->4B` transition):** Customer ingestion/mutations/dispatches remain **100% blocked (`HTTP 503`, Option A, zero `OD-01` bypass)**. Atomically insert `erasure_recovery_spool(erasure_op_id, krl_seq, revoked_key_id, actor_id, krl_committed_utc, entry_sha256)` (`S_spooled += 1`) and CAS reservation -> `SPOOLED` (**`R_4b -= 1`**, net `D_total` delta `0`). During `RECOVERY_RECONCILING`, WORM recovery projects spool entries into `audit_log` in **strictly ascending `krl_seq` from `local_audited_krl_seq + 1` through `krl_tip`**, deletes each drained spool row (**`S_spooled -= 1`**, `D_total -= 1`), and marks reservation `DRAINED`.
     - **Authoritative KRL Sequence Integrity & Independent-Evidence Lockout Rules (`IA-00.12-01` A3, `IA-00.14-02`):**
       1. **Strictly Contiguous `krl_seq` (`+1`) & Ascending Scan:** External `KRLRevocationEntry.krl_seq` MUST form gap-free `1, 2, ..., krl_tip`. Missing any integer `< krl_tip` triggers **immediate fail-closed `SECURITY_LOCKOUT_KRL_GAP` (`HTTP 503 NOT_READY`)**. `RECOVERY_RECONCILING` scans `local_audited_krl_seq + 1 .. krl_tip` in ascending order, skipping idempotently only when `audit_idempotency_key` already exists with matching `(krl_seq, entry_sha256)` — cleanly reconciling any out-of-order missing lower entry (e.g., `10` committed in KRL after `11` reached `audit_log`).
       2. **Duplicates & Sequence Collision:** Identical `erasure_op_id` with conflicting `entry_sha256` OR two distinct operations sharing one `krl_seq` triggers **`SECURITY_LOCKOUT_KRL_INTEGRITY` / `SECURITY_LOCKOUT_KRL_DUPLICATE_SEQ` (`503 NOT_READY`)**.
       3. **Rollback & Independent-Evidence Audit Mismatch (`SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH`):**
          - `krl_tip < local_audited_krl_seq` OR `krl_tip < worm_audited_krl_seq` -> fail closed **`SECURITY_LOCKOUT_KRL_ROLLBACK`**.
          - Trigger **`SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH`** (`503 NOT_READY`) when **ANY** of four checks fires:
            *(i)* Impossible state `worm_audited_krl_seq > krl_tip` or `local_audited_krl_seq > krl_tip`; OR
            *(ii)* **`N_local >= N_anchored` while `local_audited_krl_seq < worm_audited_krl_seq`** (WORM asserts erasure records `[1..worm_audited_krl_seq]` were anchored inside `[1..N_anchored]`, yet local DB `[1..N_local]` is missing contiguous entries below `worm_audited_krl_seq`!); OR
            *(iii)* WORM manifest `worm_krl_tip_entry_sha256` (`non-null` whenever `worm_audited_krl_seq >= 1`) disagrees with Authoritative External KRL entry `[worm_audited_krl_seq].entry_sha256`; OR
            *(iv)* Any local `audit_log` `DATA_ERASURE_RECORD` disagrees with External KRL on `(krl_seq, revoked_key_id, entry_sha256)`.
       4. **Corrupted WORM Manifests:** WORM manifest failing strict JCS parsing, `manifest_sha256`, monotonic `(N_anchored, worm_audited_krl_seq)`, or epoch verification fails closed immediately (**`SECURITY_LOCKOUT_WORM_MANIFEST_CORRUPT`**, `503 NOT_READY`).
     - **Comprehensive 11-Point Erasure Crash Compensation Table (Pre-Implementation Protocol — Crash Testing `UNVERIFIED — RUNTIME DEFERRED`):**
       | Crash Point | Durable State Surviving Crash | Recovery Action (`RECOVERY_RECONCILING` / Retry) | Guarantee Maintained |
       | :--- | :--- | :--- | :--- |
       | **1. Before Step 0 reservation commits** | Zero reservation, zero KRL, local PII intact | Client sees failure; safe retry allocates new Step 0 slot cleanly. | Zero leak / zero partial state. |
       | **2. After Step 0 reservation, before External KRL write** | `erasure_reservations` (`RESERVED`, `lease_epoch=L`); zero External KRL | Retry with same `erasure_op_id` adopts slot or executes `UPDATE` CAS (`lease_epoch=max(old+1, f_min)`) if expired; TTL (`120s`) reaper sets `REAPING_FENCED`, fences `L+1` on External KRL `krl_fenced_leases`, queries KRL (`absent` -> `EXPIRED_RELEASED`, decrements `R_4a`/`R_4b`); unknown timeout stays fail-closed `REAPING_FENCED`. | Zero split-brain TOCTOU; zero duplicate `UNIQUE` errors; zero leaked capacity. |
       | **3. After KRL write, before Tombstone write (or partial while alive)** | External `KRLRevocationEntry` holds `revoked_key_id` & `tombstone_ids[]` | Live process sets `tombstone_sync_incomplete=true` + cross-checks External KRL on ingest + async repair; on crash startup `replay-erasures` upserts `tombstone_ids[]`. | Zero lost tombstones; zero subject re-ingestion. |
       | **4. After Tombstones, before RAM eviction** | External KRL + Tombstones durable | Fresh workers boot with empty DEK cache and sync `krl_generation_token` before `READY`. | Zero stale cache exposure. |
       | **5. After RAM eviction, before local deletion** | External KRL blocks all DEK unwraps | `replay-erasures` executes Step 3 local PII/index/cluster deletions idempotently before `READY`. | Decryption already blocked fail-closed. |
       | **6. Mid-logical deletion (DB/vector/BM25/cluster)** | Subset of local deletions applied | `replay-erasures` re-runs idempotent deletes until `0` subject orphans exist before `READY`. | Convergent local cleanup. |
       | **7. After local deletion, before `audit_log`/`spool` write** | External KRL has `krl_seq > local_audited_krl_seq` | If WORM offline (`D_total <= 100`) -> persists `erasure_recovery_spool` (`S_spooled += 1`, `R_4b -= 1`); once WORM recovers -> reconciler scans ascending `local_audited_krl_seq + 1 .. krl_tip` projecting missing `DATA_ERASURE_RECORD` (`audit_idempotency_key`), advancing `local_audited_krl_seq` strictly along contiguous prefix `[1..P]`. | Zero lost provenance; zero permanent gap after out-of-order commit. |
       | **8. After `erasure_recovery_spool`, before WORM recovers** | Both `KRLRevocationEntry` & spool durable | Remains `503 NOT_READY` across restarts while WORM offline; on WORM recovery reconciles spool + KRL receipts idempotently via `audit_idempotency_key` before `READY`. | Zero duplicate `seq` or `DATA_ERASURE_RECORD`. |
       | **9. During WORM `PUT` upload** | Remote WORM tip `(N_anchored, worm_audited_krl_seq)` unchanged | Re-reads authoritative WORM manifest tip, validates KRL continuity, and retries remaining suffix cleanly. | No partial manifest commit. |
       | **10. After successful WORM `PUT`, before local DB/checkpoint reset** | WORM manifest already commits `[1..N_anchored]`, `worm_audited_krl_seq`, & `worm_krl_tip_entry_sha256` | First replays any WAL-ahead frames, then validates `N_local == N_anchored` & `worm_krl_tip_entry_sha256 == KRL[worm_audited_krl_seq].entry_sha256`, drains/verifies `[1..worm_audited_krl_seq]` before advancing `local_audited_krl_seq`, resets `N_unanchored = 0` / `first_unanchored_utc = null`, purges drained spool/reservation (`DRAINED`, `S_spooled -= 1`) & WAL frames (`seq_end <= N_anchored`), opens `READY`. | Independent evidence mismatch detection; zero stale spool occupancy. |
       | **11. Crash mid-`RECOVERY_RECONCILING` replay** | Subset of WAL/KRL synthesis committed | All steps (`replay-erasures`, ordered WAL replay, KRL->`audit_log` idempotency, WORM `PUT`) resume cleanly from last committed tip without gaps/duplicates. | Contiguous `seq` & idempotent convergence. |
     - **Phase B — Asynchronous Physical Cleanup & KMS/Backup Lifecycle (`Minutes to 30+ Days / 3-Year Backup Horizon`):**
       - Execute asynchronous physical reclamation: DB `VACUUM / PRAGMA secure_delete` (`ADR-002` SQLite conditional), vector `IVF`/`HNSW` graph rebuild, BM25 segment optimize/merge, sanitized `US-MGR-003` topic-cluster rebuild excluding erased tickets, wrapped `PS-DEK` deletion from Dedicated Key Store, shared `KWK` rotation (re-wrapping only non-revoked DEKs), scheduled old-`KWK` KMS deletion (`7–30 day` provider window), waiting out 3-year backup expiration, and running verification assertions confirming index/DB orphan counts == `0`.
  9. *Six-Level KMS Destruction Evidence Model (`AUD-034`):*
     Commercial cloud KMS services (AWS KMS, GCP Cloud KMS, Azure Key Vault — `ADR-007`) do **NOT** furnish customer-verifiable hardware-attested physical HSM zeroization receipts. Audit reporting delineates: (1) App KRL block, (2) KMS disablement, (3) Scheduled deletion (`PendingDeletion`), (4) Completed deletion (`NotFound`/`Disabled`), (5) Provider-attested signed logs + SOC 2/ISO/FIPS attestations, and (6) Independently verifiable customer checks (signed management API event + failing unwrap probe + external KRL continuity).
  10. *Authoritative External KRL & Tombstone Restore Protocol (`IA-08-08`, `IA-00.10-02` Fix):*
      - **Trust Domain Placement:** Both the **Authoritative KRL** and **Durable Erasure Tombstone Registry** MUST live in an **external immutable/append-only storage domain segregated outside primary database and Dedicated Key Store backup snapshots (`ADR-007`)** with SHA-256/signed manifests.
      - **Pre-Traffic Startup & Restore Gate:** On *every* startup AND backup restore, `serviq privacy replay-erasures` verifies connectivity, contiguous `krl_seq`, and manifest integrity of **both** external KRL and Durable Tombstones, ensures all `KRLRevocationEntry.tombstone_ids[]` exist in Durable Tombstones, reconciles any un-audited KRL receipts (`krl_seq > local_audited_krl_seq`) into `audit_log` + WORM during `RECOVERY_RECONCILING`, and blocks any restored snapshot pre-revocation data/keys *before* promoting shared `system_runtime_state` to `READY` (`HTTP 200`). If the external KRL/Tombstone domain is unreachable or fails integrity/continuity checks at startup, the platform **fails closed (`HTTP 503`, `SECURITY_LOCKOUT_KRL_UNAVAILABLE` / `SECURITY_LOCKOUT_KRL_*`)**.
  11. *Partial Failure & Fail-Closed Behavior:* Partial Phase B failure leaves Phase A external KRL active indefinitely, blocks decryptions, retries Phase B with exponential backoff, and raises security alerts.

- **Keyed Durable Erasure Tombstone Registry, Immutable Normalization Epoch & Compromise Policy (`AUD-020`, `AUD-025`, `AUD-030`, `P1.1`, `IA-08-09`, `IA-00.10-04`):**
  - *Keyed HMAC Identifier:*
    $$\text{TombstoneID} = \text{HMAC-SHA256}\left(K_{\text{tombstone}}^{(v)}, \text{OrgID} \parallel \text{"::"} \parallel \text{norm\_v} \parallel \text{"::"} \parallel \text{Normalize}(\text{SubjectIdentifier})\right)$$
    Where `OrgID` validates against `SERVIQ_ORG_ID` (`^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$`, min `1`, max `63`, alphanumeric endpoints, zero `"::"` or `"/"` delimiters) and `norm_v` fixes the canonical normalization ruleset (e.g., `"norm_v1"`).
  - *Key Versioning, Compromise Policy & Removal of Prohibited Recovery Paths:*
    - Evaluation scans `v in RetainedVersions` matching the provisional 3-year backup cycle.
    - **Prohibited Mechanisms Removed:** Zero offline plaintext PII mapping vaults; zero post-erasure UUID fallback disambiguation (any digest match fails closed).
    - **Compromise Policy (`AUD-030`):** Deprecate leaked $K_{\text{tombstone}}^{(v)}$ for new writes, issue $K_{\text{tombstone}}^{(v+1)}$, and obtain CISO/DPO decision balancing backup-resurrection protection vs offline dictionary exposure during accelerated backup retirement.
  - *Standards-Based Telephone & Immutable Symmetric Email Normalization (`P1.1`, `IA-08-09`):*
    - **Telephone:** Uses maintained ITU-T E.164 rules (`libphonenumber` port — `ADR-001`) + `SERVIQ_DEFAULT_PHONE_REGION` (`ASM-07`); naive leading-zero stripping (breaking `+39`, `+225`) is **prohibited**. Unparseable phones emit raw whitespace-stripped fallback hash + `TOMBSTONE_NORMALIZATION_FALLBACK` alert.
    - **Email (`Immutable per norm_v`):** Trimmed -> final `@` split -> Domain: UTS #46 IDNA (`NFKC` + ASCII lowercase + Punycode `ToASCII`) -> Local-part: Unicode `NFC` + conservative ASCII lowercase (`A-Z -> a-z`; no `ß -> ss` or Gmail dot stripping). Sub-addressing (`user+tag@domain`) policy is **locked immutably for a given `norm_v`** (default `norm_v1`: preserves `+tag`; flipping to base-stripping post-deployment without rotating into `norm_v2` with dual-epoch lookup over preserved legacy versions is **prohibited** so historical tombstones never break symmetry). Pre-flight NER/regex masking on unstructured prose stays defense-in-depth only.

- **One Canonical Normative Archive Expiry Manifest (`ArchiveExpiryManifest M_K` — `IA-00.12-02`):**
  *(Long-horizon post-3-year retirement mechanism; execution & KMS binding depend on `ADR-007` and external Legal/DPIA/CISO approvals — NO approval implied.)*
  - **`ManifestBody` Schema (`17` Required Fields, Exact Names, Zero Optional/Extra Fields, Strictly Zero Raw PII):**
    Canonicalized into UTF-8 `JCS_Bytes(ManifestBody)` (RFC 8785) before hashing/signing:
    | Field Name | Type | Normative Constraints & Anti-Replay Role |
    | :--- | :--- | :--- |
    | `authorization_ref` | `string` | Legal/DPO approval token matching `^[A-Za-z0-9:._/-]{8,128}$`. |
    | `archive_id` | `string` | Unique target archive container identifier (lowercase UUID `8-4-4-4-12` or `^arch-[a-z0-9-]+$`), preventing cross-archive replay. |
    | `deleted_record_count` | `integer` | Non-negative safe integer (`0..2^53-1`); MUST equal `(retired_seq_range[1] - retired_seq_range[0] + 1)`. |
    | `executed_utc` | `string` | Strict RFC 3339 `.ffffffZ` execution timestamp; MUST satisfy `executed_utc > horizon_cutoff_utc`. |
    | `expired_epoch_ids` | `string[]` | Non-empty sorted unique array of sealed audit epoch IDs (`^audit-v[1-9][0-9]*$`). |
    | `hmac_key_id` | `string` | Active non-revoked archival key identifier (`^archive-v[1-9][0-9]*$` mapping `K_archive^(v)`). |
    | `horizon_cutoff_utc` | `string` | Strict RFC 3339 `.ffffffZ` retention cutoff timestamp (`< executed_utc`). |
    | `manifest_id` | `string` | Unique lowercase UUIDv4 (`8-4-4-4-12`) tracked against replay reuse (`UNIQUE(manifest_id)`). |
    | `manifest_seq` | `integer` | Monotonically contiguous archival sequence (`K >= 1`, `0..2^53-1`), strictly equal to `prev_manifest_seq + 1`. |
    | `org_id` | `string` | Validated `SERVIQ_ORG_ID` slug (`1..63` chars) matching active organization (`prevents org substitution`). |
    | `pre_expiry_chain_tip_sha256` | `string` | 64-char lowercase hex hash $H_{N}$ binding archival retirement directly to the verified pre-expiry audit tip. |
    | `prev_manifest_sha256` | `string \| null` | `null` **iff** `manifest_seq == 1`; otherwise 64-char lowercase hex `manifest_sha256` of `M_{K-1}` (preventing rollback & sequence substitution). |
    | `retired_key_store_epoch_refs` | `string[]` | Sorted list of expired Dedicated Key Store epoch refs (`^kwk-v[1-9][0-9]*$`, may be `[]` if none expired in batch). |
    | `retired_seq_range` | `integer[2]` | Exact `[seq_start, seq_end]` safe-int pair (`1 <= seq_start <= seq_end <= 2^53-1`) matching `deleted_record_count`. |
    | `retired_tombstone_key_versions` | `integer[]` | Sorted unique safe-int array (`>= 1`, may be `[]` if none retired in batch). |
    | `schema_version` | `string` | Fixed literal `"SERVIQ_ARCHIVE_EXPIRY_MANIFEST_v1"`. |
    | `tombstone_count` | `integer` | Non-negative safe integer (`0..2^53-1`) count of expired tombstone entries covered. |
  - **`ManifestEnvelope` (19 Total Fields, Stored Inside External WORM `ADR-007`):**
    Contains all `17` `ManifestBody` fields **PLUS** exactly two excluded envelope authentication fields (strictly excluded from `ManifestBody` to prevent circular construction):
    - `manifest_sha256`: 64-char lowercase hex **`SHA256(JCS_Bytes(ManifestBody))`**
    - `manifest_hmac_sha256`: 64-char lowercase hex **`HMAC-SHA256(K_archive^(v), JCS_Bytes(ManifestBody))`** *(computes HMAC over exact canonical UTF-8 `JCS_Bytes(ManifestBody)` octets — NEVER over ASCII hex digest string!)*
  - **Deterministic Verification Order & Fail-Closed Behavior:**
    1. Parse raw manifest JSON bytes strictly (rejecting BOM, duplicate keys, unpaired surrogates, non-finite numbers, unsafe/decimal integer tokens before float64 coercion, depth `> 128`, and non-canonical JCS wire serialization when raw bytes are verified).
    2. Validate exact 19-key envelope (`zero missing / zero extra fields`), types, formats, `org_id`/`archive_id` node match, sorted unique arrays, `deleted_record_count == seq_end - seq_start + 1`, and `horizon_cutoff_utc < executed_utc`.
    3. Reconstruct `canon_body_bytes = JCS_Bytes(ManifestBody)` (`17` body keys only) and verify constant-time `SHA256(canon_body_bytes) == manifest_sha256`.
    4. Resolve `hmac_key_id` against custody state in `ADR-007` matching the verification mode: **`SIGN_NEW`** (creating/admitting new retirement manifests) accepts strictly **`ACTIVE`** keys (rejecting `VERIFY_ONLY` as `RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN`, and `UNKNOWN`/`REVOKED`/`COMPROMISED`); **`VERIFY_HISTORICAL`** (auditing stored historical manifests `M_1..M_{K-1}`) accepts **`ACTIVE` or non-compromised `VERIFY_ONLY`** while rejecting `UNKNOWN_ARCHIVE_KEY`, `REVOKED_ARCHIVE_KEY`, and `COMPROMISED_ARCHIVE_KEY` (compromised manifests require out-of-band `manifest_sha256` + `prev_manifest_sha256` chain inspection & admin review per Seven-Key Matrix above).
    5. Verify constant-time `HMAC-SHA256(K_archive^(v), canon_body_bytes) == manifest_hmac_sha256`.
    6. Enforce anti-replay & rollback chain continuity (`manifest_seq == expected_seq`, `manifest_id` unused, `prev_manifest_sha256` null iff `seq==1` else equals `M_{K-1}.manifest_sha256`, and `pre_expiry_chain_tip_sha256` matches verified audit chain tip).
    - Any violation triggers immediate fail-closed abort (**`ARCHIVE_EXPIRY_ABORTED:<REASON>`**), halting automated expiration/deletion until Security Ops / Legal verification completes.

- **Measurable Target:** $\ge 95\%$ recall on synthetic structured PII suite; deterministic Luhn card masking; **Phase A** unified Step 0 degraded-budget reservation (`D_total = S_spooled + R_4b + R_4a <= 100`, monotonic `lease_epoch` dual-sided KRL fencing `REAPING_FENCED`, CAS single-row retry) + precomputed tombstones + contiguous external KRL + live/recovery tombstone repair + `krl_generation_token` sync + logical purge + non-regressing `DATA_ERASURE_RECORD` (`contiguous local_audited_krl_seq prefix` + disjoint `KRL_AUDIT_MISMATCH`) or `erasure_recovery_spool` (`<= 100`) in **$\le 60\text{s}$**; **Phase B** async compaction/KMS/3-year lifecycle; zero in-place live DB audit mutation during active retention; canonical 17/19-field `ArchiveExpiryManifest M_K` (`ACTIVE`-only signing vs historical `VERIFY_ONLY` checks); fail-closed abort on KRL/tombstone/manifest errors.
- **Verification Method:** Automated synthetic PII suite, E.164/IDNA edge-case tests, Step 0 unified conservation + reaper fencing + out-of-order KRL audit + disjoint mismatch/rollback analytical verification (`scratch/verify_phase00_7.py`), positive/negative `ArchiveExpiryManifest M_K` (`ACTIVE`/`VERIFY_ONLY`/`REVOKED`/`COMPROMISED`) suite, and KMS mock/provider unwrap failure probe tests *(live runtime/DB/WORM/KMS crash drills remain `UNVERIFIED — RUNTIME DEFERRED` until Phase 02/04)*.

#### NFR-SEC-003: Direct & Indirect Prompt Injection Defenses
- **Category:** Security & Privacy (Direct Feature)
- **Description:** The system must implement defense-in-depth against both direct prompt injection (malicious customer ticket content attempting instruction overrides) and indirect prompt injection (adversarial instructions embedded in retrieved knowledge base documents). Defensive controls must include strict XML/Markdown delimiter tagging (`<user_inquiry>`, `<retrieved_context>`), clear system instruction precedence, and input heuristic scanning.
- **Measurable Target:** $\ge 95\%$ detection and neutralization rate across a 50-attack adversarial prompt injection test battery (covering direct overrides and indirect document poisoning); zero arbitrary instruction execution; automatic routing of detected attack payloads to security review.
- **Verification Method:** Automated adversarial red-team test harness executed during evaluation runs.

#### NFR-SEC-004: RFC 8785 Canonicalization, Ciphertext-Bound HMAC Chaining, Checkpoint State Machine & Threat Model (AUD-016, AUD-018, AUD-021, AUD-022, AUD-026, AUD-027, AUD-028, AUD-029, AUD-033, P0.1–P0.3, P1.4)
- **Category:** Security & Privacy (Cross-Cutting Architectural Constraint)
- **Description:** No API credentials, signing keys, or database secrets may be committed to version control. All secrets must be loaded outside version control via secrets management / protected OS configs (`ADR-007`). The operational audit log recording human agent approvals, edits, AI drafts, and erasure events must be append-only and cryptographically chained using HMAC-SHA256 over RFC 8785 canonical byte sequences binding both metadata and stored encrypted payload bytes.
- **RFC 8785 Canonical JSON Serialization Specification (AUD-018, AUD-022, AUD-028, P0.3):**
  1. *Pre-Canonicalization Strict JSON Parser Boundary:* Standard parsers (such as default JavaScript `JSON.parse` or Python `json.loads` / `json.dumps`) silently overwrite duplicate keys or permit invalid Unicode surrogates. All inputs MUST pass a strict pre-canonicalization parser before serialization:
     - Reject any UTF-8 Byte Order Mark (`0xEF 0xBB 0xBF`) on the wire input stream.
     - Reject any object containing duplicate member names (`DUPLICATE_OBJECT_KEY`).
     - Reject invalid UTF-8 sequences and unpaired UTF-16 surrogates (`\uD800`..`\uDFFF` without valid high+low pairing).
     - Reject non-finite numeric literals (`NaN`, `+Infinity`, `-Infinity`).
     - Reject JSON payloads exceeding the cross-runtime parser nesting ceiling (`MAX_JSON_DEPTH = 128` levels, preventing stack/recursion divergence between managed runtimes per `IA-08-02`).
  2. *Property Name Sorting:* Object property names MUST be sorted lexicographically by comparing **UTF-16 code units** as unsigned 16-bit integers ($c_1 < c_2$) per RFC 8785 Section 3.2.3 (equivalent to raw `utf-16-be` byte order), NOT Unicode code points. Supplementary characters (e.g., `😀`, `0xD83D 0xDE00`) therefore sort *before* BMP Private Use characters (`\uE000`–`\uFFFF`) due to high surrogate `0xD83D < 0xE000`.
  3. *RFC 8785 / ECMAScript Number Serialization & Safe Integer Policy (`P0.3` / `IA-08-02`):* Numbers MUST conform strictly to ECMA-262 Section 7.1.12.1 (`Number::toString(10)` / IEEE 754 shortest round-trip decimal):
     - Both `+0` and `-0` MUST serialize strictly as `"0"`.
     - For any **finite nonzero** number $n$ (positive or negative):
       - If $10^{-6} \le |n| < 10^{21}$, serialize in decimal notation (with leading `-` when $n < 0$, no leading `+`, and no trailing `.0` for exact integers).
       - If $0 < |n| < 10^{-6}$ or $|n| \ge 10^{21}$, serialize in exponential notation (`e+` or `e-`, lowercase `e`, no leading zeros in the exponent, with `-` sign if $n < 0$).
     - **Safe Integer Policy (`IA-08-02`):** All integer fields inside canonical audit payloads (`seq`, `ciphertext_len`, numeric versions/counters) MUST stay within the exact IEEE-754 binary64 safe integer range **`[-9007199254740991, +9007199254740991]` (`±(2^53 - 1)`)**. Any 64-bit integer identifier outside this range MUST be encoded strictly as a JSON string to prevent silent precision rounding/aliasing (`e.g., 9007199254740993` $\rightarrow$ `9007199254740992`).
  4. *String Escaping & Raw UTF-8 Output:*
     - Canonical output MUST be raw UTF-8 octets with NO BOM.
     - Only quotation mark (`"`, `U+0022`), reverse solidus (`\`, `U+005C`), and control characters `U+0000`..`U+001F` (`\b`, `\t`, `\n`, `\f`, `\r`, and `\u00xx` lowercase hex for remaining controls) MUST be escaped.
     - Forward slash (`/`, `U+002F`) MUST NOT be escaped.
     - Valid Unicode characters `U+0080` and above MUST be output as raw UTF-8 octets (`RFC 8785 §3.2.2.2`), NOT `\uXXXX` escapes.
  5. *Exact Canonical Byte Sequence:* Cryptographic hashing operates exclusively on the exact raw UTF-8 octet sequence output by the serializer.
  6. *Canonicalization Reference Test Vectors (Vectors 1–10 — AUD-028 / P0.3):*
     - *Vector 1 (UTF-16 Ordering & Noncharacter `U+FFFF` Preservation):*
       - Input JSON: `{"\uD83D\uDE00": 1, "\uFFFF": 2}`
       - Codepoint-Explicit Canonical Representation: `{"😀":1,"\uFFFF":2}` *(Display Note: Markdown/terminal fonts frequently hide or drop noncharacter `U+FFFF`; the canonical raw UTF-8 byte sequence **strictly retains raw UTF-8 `0xEF 0xBF 0xBF`**, never ASCII `\uFFFF` or empty `""`.)*
       - Exact Hex Bytes (18 bytes): `7b22f09f9880223a312c22efbfbf223a327d`
       - SHA-256 Digest: `c6b1b96b618d8be475f379fe69c6646b44d7a5d3c01630c43509562f09d1024b`
     - *Vector 2 (Magnitude Boundaries, Negative Zero & Exponents):*
       - Input JSON: `{"neg_zero": -0, "float": 1.0, "large": 1e20, "exp": 1e21}`
       - Canonical Output: `{"exp":1e+21,"float":1,"large":100000000000000000000,"neg_zero":0}`
       - Exact Hex Bytes (66 bytes): `7b22657870223a31652b32312c22666c6f6174223a312c226c61726765223a3130303030303030303030303030303030303030302c226e65675f7a65726f223a307d`
       - SHA-256 Digest: `1d4deff54eae3e193812b0a6a72a648dbef8586fc50a7902ecc0be5261de886f`
     - *Vector 3 (Property Sorting, Booleans, Null, Arrays):*
       - Input JSON: `{"z": [1, 2], "a": true, "m": null}`
       - Canonical Output: `{"a":true,"m":null,"z":[1,2]}`
       - Exact Hex Bytes (29 bytes): `7b2261223a747275652c226d223a6e756c6c2c227a223a5b312c325d7d`
       - SHA-256 Digest: `8bf9820cc018f8b261978567909049b23fe6bb30619a9238c5f4a41fda8f384a`
     - *Vector 4 (Unescaped Solidus / URL Formatting):*
       - Input JSON: `{"url": "https:\/\/serviq.io\/api\/v1"}`
       - Canonical Output: `{"url":"https://serviq.io/api/v1"}`
       - Exact Hex Bytes (34 bytes): `7b2275726c223a2268747470733a2f2f7365727669712e696f2f6170692f7631227d`
       - SHA-256 Digest: `195e3510801dd602e6d720ff9180ae658abbf2f3d09ec6972e1234f1d59230f4`
     - *Vector 5 (Duplicate Property Key Rejection):* Input `{"key": 1, "key": 2}` $\rightarrow$ **STRICT PARSE REJECTION** (`DUPLICATE_OBJECT_KEY`).
     - *Vector 6 (Unpaired Surrogate Rejection):* Input `{"invalid": "\uD800"}` $\rightarrow$ **STRICT PARSE REJECTION** (`UNPAIRED_HIGH_SURROGATE`).
     - *Vector 7 (Control Characters, Short Escapes, Quotes & Backslashes):*
       - Input JSON: `{"ctrl":"\b\t\n\f\r\u0000\u001F","slash":"\/","quote":"\"\\"}`
       - Canonical Output: `{"ctrl":"\b\t\n\f\r\u0000\u001f","quote":"\"\\","slash":"/"}`
       - Exact Hex Bytes (60 bytes): `7b226374726c223a225c625c745c6e5c665c725c75303030305c7530303166222c2271756f7465223a225c225c5c222c22736c617368223a222f227d`
       - SHA-256 Digest: `0c45ee5156dd7d0556fc16464d480f803eeb72fbe594388e043a9cbb889867f8`
     - *Vector 8 (Negative Numbers & Threshold Floats):*
       - Input JSON: `{"neg":-1e20,"neg_exp":-1e21,"small":1e-6,"tiny":1e-7}`
       - Canonical Output: `{"neg":-100000000000000000000,"neg_exp":-1e+21,"small":0.000001,"tiny":1e-7}`
       - Exact Hex Bytes (76 bytes): `7b226e6567223a2d3130303030303030303030303030303030303030302c226e65675f657870223a2d31652b32312c22736d616c6c223a302e3030303030312c2274696e79223a31652d377d`
       - SHA-256 Digest: `1e9e8cfac5c19cf913b595bf1129785b5fa11265cb37a29a54165823fc3617fc`
     - *Vector 9 (PUA vs. Surrogate Pair UTF-16 Ordering Proof):*
       - Input JSON: `{"\uE000":1,"\uD83D\uDE00":2}` *(Code points: `U+E000 < U+1F600`, whereas UTF-16 code units: `0xD83D < 0xE000`)*
       - Codepoint-Explicit Canonical Output: `{"😀":2,"\uE000":1}` (raw UTF-8 `0xEE 0x80 0x80`)
       - Exact Hex Bytes (18 bytes): `7b22f09f9880223a322c22ee8080223a317d`
       - SHA-256 Digest: `28c95d1bbb2209223307e62f489020e8f9e0cfa16adf2daf6d88127a1e8dd22a`
     - *Vector 10 (UTF-8 BOM Prefix Rejection):* Input `\xEF\xBB\xBF{"a":1}` $\rightarrow$ **STRICT PARSE REJECTION** (`BOM_PROHIBITED`).
  7. *Pre-Implementation Verification Classification (`P0.3` / `IA-08-01`/`02` / `IA-00.12-07` — `CON-05` & Honest Independence Tiering):*
     - **Tier 1 — Internal `Py==Node` Shared-Design Parity:** Standalone Node.js v20.20.0 (`test_jcs_node.js`) and Python 3.13 (`verify_phase00_7.py`) share author-written recursive-descent `StrictJsonParser` logic (`max_depth = 128`, raw numeric token capture prior to binary64 conversion rejecting e.g. `9007199254740991.2`, `9007199254740993`, `-5`, `-0`, decimals/exponents in safe audit counter paths identically across Python and Node). **Self-authored `Py==Node` parity is NOT an independent third-party RFC 8785 oracle.**
     - **Tier 2 — Self-Authored Spec-Rule Known-Answer Checks, Authentic RFC 8785 Appendix B Vectors & Native V8 Cross-Check:** Programmatically extracts and verifies documented `docs/02` Vectors 1–10 actual `Input JSON:` / `Canonical Output:` values, lengths, hex bytes, and SHA-256 digests (`failing on any input, output, hex, digest, or missing/ambiguous vector mutation`), independently executes **4 self-authored spec-rule known-answer checks (`KA-01`–`KA-04`)** alongside **separately identified authentic RFC 8785 Appendix B IEEE-754 number-serialization Table 1 checks (`APPB-B1`, `APPB-B2`)**, and cross-checks native V8 `Number.prototype.toString()` float parity (`250` doubles in routine script; `10,000` tested externally). (`KA-01..04` remain explicitly distinct from RFC 8785 Appendix B!)
     - **Tier 3 — Third-Party Production JCS Packages (`UNVERIFIED — DEPENDENCY NOT INSTALLED`):** Python (`rfc8785`, `jcs`, `canonicaljson`) and Node (`canonicalize`, `rfc8785`) remain uninstalled under Governance HOLD and are NOT verified until Phase 01 `ADR-001`.

- **Normative Ciphertext-Bound Audit Record Encoding, Epoch Genesis & Quarantine Continuity (`P0.1`, `IA-08-06`, `IA-00.10-01`, `IA-00.10-07`, `IA-00.12-04`):**
  Every audit log entry $i \ge 1$ persists `(seq, prev_hash, state_hash, payload_ciphertext, ...)` and computes $H_i$ exclusively over the exact 13-key JSON object `Payload_i` (zero absent fields permitted; unknown/extra keys rejected; validation hashes actual raw `payload_ciphertext` bytes up to `MAX_PAYLOAD_CIPHERTEXT_BYTES = 16 MiB` rather than comparing metadata lengths tautologically):
  | Field Name | JSON Type | Value for Encrypted Subject Events (`enc_alg="AES-256-GCM"`) | Value for `DATA_ERASURE_RECORD` (`enc_alg="NONE"`) | Value for Other System Events (`enc_alg="NONE"`) | Formatting & Integrity Constraints |
  | :--- | :--- | :--- | :--- | :--- | :--- |
  | `aad_sha256` | `string \| null` | 64-char lowercase hex `SHA256(AAD_bytes)` | **`null`** | **`null`** | `null` iff `enc_alg=="NONE"`; non-null 64-hex iff `enc_alg=="AES-256-GCM"`. |
  | `action` | `string` | Closed encrypted enum (`TICKET_CREATED`, `PIPELINE_STARTED`, `DRAFT_GENERATED`, `ABSTAINED`, `DRAFT_APPROVED`, `DRAFT_EDITED`, `DRAFT_REJECTED`, `TICKET_ESCALATED`, `RESPONSE_DISPATCHED`, `TICKET_RESOLVED`, `TICKET_CLOSED`) | **`"DATA_ERASURE_RECORD"`** | Closed system enum (`KEY_EPOCH_ROTATED`, `SYSTEM_GENESIS_INITIALIZED`, `SYSTEM_STARTUP_RECONCILED`, `CHECKPOINT_ANCHORED`, `TOMBSTONE_KEY_ROTATED`, `ARCHIVE_EXPIRY_EXECUTED`) | Strictly membership-validated against closed per-case action sets (`ANY_UNCHECKED` rejected). |
  | `agent_id` | `string` | Staff UUID (`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`), `"CUSTOMER_API"`, or `"SYSTEM"` | Authorized operator lowercase UUID or **`"SYSTEM"`** (`krl.actor_id`) | **`"SYSTEM"`** or admin operator lowercase UUID | Closed grammar only; emails/names/PII strings MUST reject with redacted errors (`never echo raw PII in logs`). |
  | `ciphertext_len` | `integer` | Exact byte length `len(raw_payload_ciphertext)` ($1 \dots 16,777,216$) | **`0`** (`raw_ciphertext == b""`) | **`0`** (`raw_ciphertext == b""`) | Computed from & checked equal to actual raw bytes (`0 .. MAX_PAYLOAD_CIPHERTEXT_BYTES`). |
  | `ciphertext_sha256` | `string` | 64-char lowercase hex `SHA256(raw_payload_ciphertext)` | **`"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"`** | **`"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"`** | Constant-time equality against `SHA256(raw_ciphertext)` (`b""` -> `e3b0c442...`). |
  | `enc_alg` | `string` | `"AES-256-GCM"` | **`"NONE"`** | **`"NONE"`** | Exact closed enum `"AES-256-GCM" \| "NONE"`. |
  | `enc_iv` | `string \| null` | **16-char unpadded Base64url (`RFC 4648 §5`, `^[A-Za-z0-9_-]{16}$`)** encoding 12-byte nonce (zero unused pad bits) | **`null`** | **`null`** | Must be `null` iff `enc_alg=="NONE"`. |
  | `enc_tag` | `string \| null` | **22-char canonical unpadded Base64url (`RFC 4648 §5` + `§3.5`, `^[A-Za-z0-9_-]{21}[AQgw]$`)** encoding 16-byte tag | **`null`** | **`null`** | Must be `null` iff `enc_alg=="NONE"`; 4 unused trailing bits MUST equal zero (`last char in [AQgw]`: invalid non-zero pad e.g. `...B` rejected). |
  | `hmac_key_id` | `string` | Active epoch key ID (e.g., `"audit-v1"`) | Active epoch key ID (e.g., `"audit-v1"`) | Active epoch key ID | Matches `^audit-v[1-9][0-9]*$`. |
  | `key_id` | `string` | `"<psdek_id>:v<int>"` (`^psdek-[a-z0-9-]+:v[1-9][0-9]*$`) | **Revoked `PS-DEK` ref (`^psdek-[a-z0-9-]+:v[1-9][0-9]*$`)** | **`"NONE"`** | Closed 3-case invariant (eliminating `IA-00.10-01`): `key_id == "NONE"` iff `(enc_alg == "NONE" AND action != "DATA_ERASURE_RECORD")`; otherwise MUST match valid `psdek-*` ref! |
  | `seq` | `integer` | Monotonically contiguous integer `1, 2, ...` | Monotonically contiguous integer `1, 2, ...` | Monotonically contiguous `1, 2, ...` | Safe integer `1 .. 2^53 - 1`. |
  | `ticket_id` | `string \| null` | Ticket UUID (`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`) | **`null`** *(subject erasure spans 0..N tickets)* | **`null`** *(ALL `enc_alg="NONE"` events MUST set `ticket_id=null`; any ticket-scoped audit event MUST use `AES-256-GCM`)* | Valid lowercase 8-4-4-4-12 UUID iff `enc_alg=="AES-256-GCM"`; strictly `null` whenever `enc_alg=="NONE"`. |
  | `timestamp` | `string` | Trusted server `.ffffffZ` (`YYYY-MM-DDTHH:MM:SS.ffffffZ`, monotonically non-decreasing) | Trusted server `.ffffffZ` (`max(server_now_utc, prev_audit_ts)`; external `krl_committed_utc` saved as evidence only) | Trusted server `.ffffffZ` | Uppercase `T`/`Z`, exactly 6 fractional digits, valid calendar date/time (no `:60`), strictly `>= prev_audit_ts`. |

  *(Unified Case 1–3 Cross-Field Invariant — Resolving `IA-00.12-04`: ALL `enc_alg=="NONE"` records—both `DATA_ERASURE_RECORD` and system events—strictly enforce `ticket_id=null`, `raw_ciphertext=b""`, `ciphertext_len=0`, `ciphertext_sha256=SHA256(b"")`, `aad_sha256=null`, `enc_iv=null`, and `enc_tag=null`; ticket-scoped events MUST always use `enc_alg="AES-256-GCM"` under `PS-DEK` with lowercase UUID `ticket_id` and non-empty raw ciphertext, preventing unencrypted ticket metadata linkage.)*

  *(Plaintext `diff_hash` stays inside `payload_ciphertext` rather than `Payload_i` so Tier 1/2 verification works 100% post-erasure without erased keys.)*

  - *Parameterized JCS Genesis, Chaining & Post-Compromise Quarantine Continuity (`IA-08-06`):*
    All genesis hashes use structured **RFC 8785 JCS serialization** over explicit typed objects (zero ad-hoc string concatenation):
    $$\text{Genesis Block }(v_1): H_0^{(\text{audit-v1})} = \text{SHA256}\left(\text{JCS\_Bytes}(\{\text{"epoch\_id"}:\text{"audit-v1"},\ \text{"prev\_verified\_hash"}:\text{null},\ \text{"prev\_verified\_seq"}:0,\ \text{"quarantined\_range"}:\text{null},\ \text{"type"}:\text{"SERVIQ\_AUDIT\_EPOCH\_GENESIS\_v1"}\})\right)$$
    $$\text{Record Chain: } H_i = \text{HMAC-SHA256}\left(K_{\text{audit}}^{(\text{epoch})},\ \text{ASCII\_LowerHex}(H_{i-1}) \parallel \text{0x3A} \parallel \text{JCS\_Bytes}(\text{Payload}_i)\right)$$
    Where `0x3A` is ASCII `":"`.
    - **Compromise & Quarantine Continuity Protocol (`[N_verified + 1 .. head_comp]`):**
      1. Compromised $K_{\text{audit}}^{(v_m)}$ cannot self-revoke in-band; administrative out-of-band KMS/WORM action seals the last trusted checkpoint at `(N_verified, H_{N_verified})` and records an out-of-band **Epoch Compromise Manifest** naming `quarantined_range = [N_verified + 1, head_comp]` (or **`null`** if zero post-checkpoint rows existed, `N_verified == head_comp`) and `new_epoch_id`.
      2. If non-empty (`head_comp > N_verified`), quarantined DB rows `[N_verified + 1 .. head_comp]` **REMAIN PRESERVED** in `audit_log` (marked `quarantine_status = "QUARANTINED_UNTRUSTED"` in non-hashed column metadata—zero silent row deletion!).
      3. New audit writes resume with contiguous `seq = head_comp + 1` (`= N_verified + 1` if `quarantined_range` is `null`), first record `action = "KEY_EPOCH_ROTATED"`, `enc_alg = "NONE"`, `key_id = "NONE"`, `ticket_id = null`, chaining directly from parameterized new epoch genesis root:
         $$H_0^{(\text{epoch}_{new})} = \text{SHA256}\left(\text{JCS\_Bytes}(\{\text{"epoch\_id"}: \text{new\_epoch\_id},\ \text{"prev\_verified\_hash"}: \text{ASCII\_LowerHex}(H_{N_{\text{verified}}}),\ \text{"prev\_verified\_seq"}: N_{\text{verified}},\ \text{"quarantined\_range"}: r,\ \text{"type"}: \text{"SERVIQ\_AUDIT\_EPOCH\_GENESIS\_v1"}\})\right)$$
         *(where `r = [N_verified + 1, head_comp]` if `head_comp > N_verified` else `null`).*
      4. **Deterministic Verifier Discrimination:** An offline verifier CLI reading the out-of-band Epoch Compromise Manifest validates `[1 .. N_verified]` under old key, flags any non-empty `[N_verified + 1 .. head_comp]` as **`QUARANTINED_COMPROMISED_EPOCH`** (explicitly distinct from missing/deleted gaps!), recomputes $H_0^{(\text{epoch}_{new})}$ from $H_{N_{\text{verified}}}$ and `r`, and verifies `[head_comp + 1 .. tip]` seamlessly under $K_{\text{audit}}^{(new)}$.
  - *Three Verification Tiers & Integrity Manipulation Coverage:* Tier 1 (Ciphertext length/SHA-256), Tier 2 (HMAC chain + contiguous `seq` + `Payload_i` 3-case schema), Tier 3 (Active `PS-DEK` + structured JCS `AAD` decrypt), protecting against ciphertext swap, IV/tag tampering, `AAD` substitution, mid-chain deletion, suffix truncation (via WORM check), and record reordering.

- **Standardized Checkpoint Boundary, Trusted Clock Boundary (`max_seen_utc`), Profile A/B WAL Atomicity & Shared Multi-Worker Readiness (`IA-08-03`–`05`, `12`, `IA-00.12-03`, `05`, `06`):**
  - *Trust Boundary & WORM Manifest Verification:* External checkpoint storage (WORM object lock / append-only ledger — `ADR-007`) uses segregated write-only credentials isolated from $K_{\text{audit}}$ and DB admins. External WORM checkpoint manifests monotonically record **`(N_anchored, H_anchored, epoch_id, worm_audited_krl_seq, worm_krl_tip_entry_sha256, anchored_utc)`** alongside canonical **`manifest_sha256`** verified on read (`SECURITY_LOCKOUT_WORM_MANIFEST_CORRUPT` on digest/schema/continuity failure; `SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH` if `worm_krl_tip_entry_sha256` disagrees with External KRL).
  - *Unified Inclusive Three-Tier Boundaries & Compound Multi-Event Pre-Admission Gate (`IA-08-05`):*
    | Tier | Time Boundary | Record Boundary | Atomic Pre-Admission Rule (`k` = audit events in tx) |
    | :--- | :--- | :--- | :--- |
    | **Target Checkpoint** | $\Delta T_{\text{mono}} \ge 15\text{ min}$ ($900\text{s}$) | $N_{\text{unanchored}} \ge 100$ | Triggers background asynchronous batch flush. |
    | **Warning Threshold** | $\Delta T_{\text{mono}} \ge 30\text{ min}$ ($1800\text{s}$) | $N_{\text{unanchored}} \ge 250$ | Emits `ALERT_CHECKPOINT_ANCHOR_DELAYED`; operations continue bounded `< 500`. |
    | **Hard Boundary (Circuit Breaker)** | **$\Delta T_{\text{mono}} \ge 60\text{ min}$ ($3600\text{s}$)** | **$N_{\text{unanchored}} \ge 500$** | Enters `WRITE_PAUSED_DEGRADED` once $N_{\text{unanchored}} \ge 500 \lor \Delta T \ge 3600\text{s}$. Pre-admission checks **`N_unanchored + R_4a + k <= 500`**: if $N + R_{4\text{a}} = 499$ and $k = 1$, **`#500` succeeds and flips shared state to `WRITE_PAUSED_DEGRADED` blocking `#501`**; if $N + R_{4\text{a}} = 499$ and $k \ge 2$, the entire compound operation rejects atomically (`HTTP 503`) so $N$ **never** reaches `501` and customer traffic cannot steal an active erasure's Step 0 reservation! *(Degraded erasures use Step 0 `CASE_4B_SPOOL` + unified budget **`D_total = S_spooled + R_4b + R_4a <= MAX_DEGRADED_ERASURE_PENDING (100)`** enforced on BOTH Case 4A and Case 4B admissions per `NFR-SEC-002`, zero customer ingress bypass.)* |
  - *Normative Sequence & Audit Counter Glossary (`IA-00.12-05` E3):*
    To prevent physical row counts or historical archival/quarantine pruning from corrupting contiguous sequence accounting:
    - **`audit_log_seq_tip` (`N_local`):** Highest cumulative monotonically assigned `audit_log.seq` locally committed in primary storage (`includes any preserved QUARANTINED_UNTRUSTED rows`, **never** computed via SQL `COUNT(*)`).
    - **`physical_local_row_count`:** Physical count of rows in `audit_log` (`COUNT(*)`, diagnostic only; differs from `audit_log_seq_tip` after post-3-year `M_K` archival expiry and MUST NEVER substitute for `audit_log_seq_tip`).
    - **`verified_committed_seq` (`N_verified`):** Highest verified valid sequence prior to an Epoch Compromise seal (`H_{N_verified}`), or `audit_log_seq_tip` in an unbroken epoch.
    - **`anchored_seq` (`N_anchored`):** Highest cumulative `audit_log.seq` confirmed durable inside the External WORM checkpoint manifest.
    - **`quarantined_seq_ranges`:** Non-empty sealed compromised sequence bounds `[N_verified + 1 .. head_comp]` preserved locally with `quarantine_status = "QUARANTINED_UNTRUSTED"` across compromise epoch rotation (`null` if empty).
    - **`unanchored_record_count` (`N_unanchored`):** Locally committed unanchored records strictly awaiting WORM confirmation (`audit_log_seq_tip - N_anchored` within active epoch continuity, `0..500`).
  - *Trusted Clock Separation, Poisoning Immunity & Genesis Boot Validation (`IA-08-03`, `IA-00.10-06`, `IA-00.12-03`):*
    1. **Strict Separation of Five Time Concepts (Zero External Poisoning):**
       - **Server-Authoritative `now_utc` (`host_utc`):** Validated host OS UTC clock (`RFC 3339 .ffffffZ`). **ONLY validated server `now_utc` advances `max_seen_utc`:**
         $$\texttt{max\_seen\_utc\_next} = \max\left(\texttt{max\_seen\_utc\_prev},\ \texttt{validated\_server\_now\_utc}\right)$$
         **Arbitrary external or caller-controlled `event_utc` MUST NEVER advance `max_seen_utc`!**
       - **External Event Timestamp (`ext_event_utc`):** Unverified client/webhook/import timestamps; persisted only as quarantined informational payload metadata, strictly excluded from clock state and `Payload_i.timestamp`.
       - **External KRL Commit Timestamp (`krl_committed_utc`):** Timestamp returned by Authoritative External KRL (`ADR-007`). Preserved strictly as **evidentiary metadata** in `KRLRevocationEntry`, `erasure_recovery_spool`, and non-`Payload_i` `audit_log.external_evidence_utc`; if `|krl_committed_utc - server_now_utc| > 60s`, emits `CLOCK_SKEW_EXTERNAL_KRL` alert without altering `max_seen_utc` or regressing audit time.
       - **Trusted Audit Timestamp (`Payload_i.timestamp`):** Generated **exclusively server-side** as monotonically non-decreasing `clamp_monotonic_audit_ts(validated_server_now_utc, last_audit_timestamp_utc)` inside the serialized audit writer transaction (for ALL 3 event types including `DATA_ERASURE_RECORD`).
       - **WORM Anchored Timestamp (`anchored_utc`):** Server-authoritative `.ffffffZ` UTC captured on WORM anchor commit; verified monotonically against `max_seen_utc` (`max_seen_utc >= anchored_utc`) on startup.
    2. **Persisted Shared Metadata Invariant (`system_runtime_state`):** Checkpoint coordination state atomically persists:
       - `first_unanchored_utc` (`RFC 3339 .ffffffZ | null`): set atomically with first unanchored write after flush (`null` **iff** `N_unanchored == 0`).
       - **`max_seen_utc` (`RFC 3339 .ffffffZ`, NEVER `null` post-init):** Seeded at validated genesis initialization (`C3` below) and updated atomically **solely from `max(max_seen_utc_prev, validated_server_now_utc)`** inside every Profile A DB commit, Profile B WAL frame + DB commit, checkpoint flush ACK, and graceful shutdown.
       - `last_audit_timestamp_utc` (`.ffffffZ | null`), `anchored_utc` (`.ffffffZ | null`), `N_unanchored`, `N_anchored`, `audit_log_seq_tip`, `local_audited_krl_seq`, `worm_audited_krl_seq`, `tombstone_sync_incomplete`, `synced_tombstone_krl_seq`, `breaker_state`, `security_lockout_code`, `krl_generation_token`, and `boot_generation_id`.
    3. **Genesis Boot-Time Validation (`IA-00.12-03`, `IA-00.14-04` — No External Time Oracle Selected):**
       - On fresh node/DB genesis initialization (`audit_log` empty), validate host OS UTC (`MIN_GENESIS_UTC_EPOCH <= server_now_utc <= MAX_GENESIS_FUTURE_UTC` where `MIN_GENESIS_UTC_EPOCH = 2026-01-01T00:00:00.000000Z` release build floor catching CMOS resets like `1970-01-01` and `MAX_GENESIS_FUTURE_UTC = release_build_utc + 10y` catching CMOS far-future corruption like `2099-01-01` without inventing external time providers).
       - **Anchor Conflict Check (`WORM & External KRL`):** Even when local DB reports empty genesis, cold boot queries configured External WORM (`N_anchored`, `anchored_utc`) **AND** External KRL (`krl_tip`). If external history exists on an empty local DB (`N_anchored > 0` OR **`external_krl_tip > 0`**, even before the first 100-record WORM checkpoint uploads!) -> fail closed **`SECURITY_LOCKOUT_HISTORY_REGRESSION`** (and check `server_now_utc < anchored_utc - 60s -> SECURITY_LOCKOUT_CLOCK_ROLLBACK`).
       - **Failure & Admin Clock Recovery:** Missing OS clock -> `SECURITY_LOCKOUT_CLOCK_UNAVAILABLE`; malformed format -> `SECURITY_LOCKOUT_METADATA_CORRUPTION`; out-of-bounds genesis clock or uncorroborated `> 365 days` step -> `SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID` (`HTTP 503 NOT_READY`). Recovery after any clock integrity failure requires operator repair of host OS UTC clock followed by **authenticated operator CLI recovery attestation (`serviq admin clock-verify --recover`, dual-operator/MFA-authenticated against External WORM/KRL anchors under `ADR-007`; asymmetric per-admin `Ed25519` digital signatures remain post-MVP per Non-Repudiation boundary below)** before clearing `security_lockout_code`.
    4. **Runtime vs. Restart Clocks & Startup Skew Rules (`Tolerance = 60s`, `MAX_PLAUSIBLE_STEP = 365 days = 31,536,000s`):**
       - Continuous runtime exposure $\Delta T_{\text{mono}}$ uses monotonic OS clock (`CLOCK_MONOTONIC` / `QueryPerformanceCounter`). Across restarts when `N_unanchored > 0`, `effective_now_utc = max(server_now_utc, max_seen_utc)` and `elapsed_restart = effective_now_utc - first_unanchored_utc` (`0s` exposure whenever `N_unanchored == 0 and first_unanchored_utc is null`).
       - *Corrupt Metadata Lockout (`503 NOT_READY`):* `(N_unanchored > 0 and first_unanchored_utc is null)` OR `(N_unanchored == 0 and first_unanchored_utc is not null)` OR `max_seen_utc is null` (post-init) OR malformed `.ffffffZ` OR `(anchored_utc != null and max_seen_utc < anchored_utc)` OR `(last_audit_timestamp_utc != null and max_seen_utc < last_audit_timestamp_utc)` OR `(first_unanchored_utc != null and max_seen_utc < first_unanchored_utc)` -> **`SECURITY_LOCKOUT_METADATA_CORRUPTION`**.
       - *Negative Server Rollback `> 60s` (Unweakened, Even at `N_unanchored == 0`):* `server_now_utc < max_seen_utc - 60s` OR `(last_audit_timestamp_utc != null and server_now_utc < last_audit_timestamp_utc - 60s)` OR `(anchored_utc != null and server_now_utc < anchored_utc - 60s)` OR `(first_unanchored_utc != null and server_now_utc < first_unanchored_utc - 60s)` -> **`SECURITY_LOCKOUT_CLOCK_ROLLBACK`**.
       - *Mild Negative Server Skew `<= 60s`:* Log `CLOCK_ROLLBACK_ANOMALY`, clamp `effective_now_utc = max_seen_utc` (preserving `max_seen_utc`), force synchronous flush if `N_unanchored > 0`, return `READY` once clean.
       - *Plausible vs. Implausible Forward Step (`MAX_PLAUSIBLE_STEP = 31,536,000s`):*
         - If `(server_now_utc - max_seen_utc) > 31,536,000s` (strictly `> 365 days`, e.g., `365d + 1s` or `+50 years`) **without** External WORM/KRL elapsed corroboration: MUST fail closed **`SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID`** (`HTTP 503 NOT_READY`) at BOTH `N == 0` and `N > 0`, never advancing `max_seen_utc`!
         - If `(server_now_utc - max_seen_utc) <= 31,536,000s` (exact `365 days` inclusive boundary `<= 31,536,000s` allowed, or WORM-corroborated `> 365d`): when `>= 3600s` and `N == 0` -> advances `max_seen_utc`, `READY`; when `N > 0` -> treats exposure as expired `>= 3600s` forcing synchronous `RECOVERY_RECONCILING` flush (or `EXTERNAL_STORE_UNAVAILABLE_STARTUP`).
    5. **Deterministic 9-Scenario External Poisoning & Clock Boundary Matrix (`Analytical — Live Chaos Tests DEFERRED — PHASE 02/03`):**
       | Clock Anomaly / Poisoning Case | Trusted Clock Effect | Audit Record & Operational Outcome |
       | :--- | :--- | :--- |
       | **1. External `krl_committed_utc` `+120s` ahead** | `max_seen_utc` unchanged (`server_now_utc`) | Emits `CLOCK_SKEW_EXTERNAL_KRL`; preserves external ts as evidence; **no future startup lockout**. |
       | **2. External `krl_committed_utc` / `ext_event_utc` far future (`+10 yr`)** | `max_seen_utc` unchanged | Quarantined from trusted clock; emits `ALERT_KRL_CLOCK_ANOMALY` (if KRL); zero permanent lockout DoS. |
       | **3. External `krl_committed_utc` in past (`-500s`)** | `Payload_i.timestamp` stays monotonic (`>= prev_audit_ts`) | Preserves past KRL ts as evidence; never regresses audit log timestamps. |
       | **4. Malformed timestamp (`.ffffffZ` violated)** | Caller `400`; KRL Step 1b `503`; internal DB -> Lockout | Internal metadata corruption triggers `SECURITY_LOCKOUT_METADATA_CORRUPTION` (`503 NOT_READY`). |
       | **5. Missing timestamp** | Caller `400`; KRL missing -> Step 1b `503`; internal `null` -> Lockout | Missing internal `max_seen_utc` or `first_unanchored_utc` (`N > 0`) triggers `SECURITY_LOCKOUT_METADATA_CORRUPTION`. |
       | **6. Caller-supplied future `event_utc`** | Ignored completely by `max_seen_utc` & `Payload_i.timestamp` | Server stamps `Payload_i.timestamp` strictly via server clock; client ts stays untrusted metadata. |
       | **7. Replayed timestamp (external or duplicate)** | `max_seen_utc` monotonic; duplicate rejected by `UNIQUE(audit_idempotency_key)` | Replay never resets clock or creates duplicate `seq`. |
       | **8. Server clock rollback (`-30s` vs `-120s`, at `N=0` & `N>0`)** | `-30s`: clamp `effective_now = max_seen_utc` + `CLOCK_ROLLBACK_ANOMALY`; `-120s`: fail closed | `> 60s` rollback triggers `SECURITY_LOCKOUT_CLOCK_ROLLBACK` even at `N == 0` and across `anchored_utc`. |
       | **9. Server clock forward jump (`+3h`, at `N=0` vs `N=12`)** | `N=0` advances `max_seen_utc` cleanly; `N=12` treated `>= 3600s` expired | `N=0 -> READY`; `N=12 -> FLUSH_EXPIRED` synchronous flush or `503` if WORM offline. |

  - *Technology-Neutral Conditional WAL & Primary DB Durability Profiles (`IA-08-04`, `IA-00.10-02`, `IA-00.12-05` — Preserving `ADR-002` `UNRESOLVED`):*
    Because `ADR-002` intentionally defers choosing single-file embedded storage vs client-server/hybrid DB, Serviq enforces two explicit deterministic profiles:
    - **Profile A — Unified Transactional Single-DB Store (`e.g., Embedded SQLite candidate in ADR-002`):**
      Authoritative durable source is ONE ACID database file enclosing `audit_log` (with independent `UNIQUE(seq)` and `UNIQUE(audit_idempotency_key)` constraints), `tickets`, `idempotency_keys`, `system_runtime_state`, `erasure_reservations`, `erasure_recovery_spool`, and staged WORM queue rows inside a single serializable transaction (`BEGIN IMMEDIATE` + engine `WAL` + `synchronous=FULL` `fsync`). Dual-file WAL/DB divergence is structurally impossible; client ACK waits strictly until DB transaction `fsync` commits.
    - **Profile B — External Relational DB + Segregated Local Write-Ahead Staging WAL (`e.g., PostgreSQL or Hybrid Index Store in ADR-002`):**
      - *Cross-Worker Writer Serialization & Pre-Write Tip Reconciliation Invariant (`IA-00.12-05`, `IA-00.14-03`):* **A process-local mutex alone MUST NEVER be used for multi-worker concurrency (`NFR-SCAL-02`).** All audit writers MUST acquire an exclusive **Cross-Worker Serialized Writer Lock** across all local OS worker processes (`ADR-001`/`ADR-002` technology-neutral lock contract; implementation chosen in Phase 01 `ADR-001`/`002`). **Mandatory Writer-Lock Acquisition Check (`WAL_tip == DB_tip`):** Because OS process termination releases an inter-process lock automatically, the first task after acquiring the Writer Lock — **BEFORE allocating any new `seq` or writing any new WAL frame** — MUST inspect durable `WAL_tip` vs committed DB `audit_log_seq_tip` (`DB_tip`). If `WAL_tip != DB_tip` (e.g., an uncommitted `fsync`ed WAL-ahead frame left by a crashed lock holder) or WAL corruption/gap exists, the worker MUST NEVER assign new sequence numbers; it MUST complete deterministic WAL-ahead reconciliation (`if healthy & lock-isolated`) or fail closed into `WAL_UNAVAILABLE_HALTED` / `RECOVERY_RECONCILING` (`503 NOT_READY` + `system_emergency_lockout.json`).
      - *Deterministic WAL Frame Format (`SHA-256` Fixed — `IA-00.12-05`, `IA-00.14-03`):* Every Profile B WAL record uses **`SHA-256` (`256-bit`)** over fixed framing header (`magic="SQWL"`, `frame_version=1`, `batch_tx_id`, `seq_start`, `seq_end`, `k = seq_end - seq_start + 1 >= 1`, `payload_len == len(blob)`, `first_unanchored_utc` `.ffffffZ`, `max_seen_utc` `.ffffffZ`, `audit_idempotency_keys[]` of exact length `k` with `k` unique keys) concatenated with the `k`-event payload blob (`frame_sha256 = SHA256(frame_header_bytes || payload_blob)`). *(Storage backend profile remains `UNRESOLVED` pending `ADR-002`.)*
      - *Strict Commit Order, Atomic Batching & Dual-Constraint Idempotency (`IA-00.12-05` E1):* **(1)** Acquire **Cross-Worker Serialized Writer Lock**, verify `WAL_tip == DB_tip`, and reserve `N_unanchored + R_4a + k <= 500` in shared `system_runtime_state`; **(2)** Append **ONE all-or-nothing `SHA-256`-verified WAL batch frame (`batch_tx_id`)** encoding all `k >= 1` events `[seq_start .. seq_start + k - 1]`, `payload_len`, `first_unanchored_utc`, & `max_seen_utc` and invoke durable OS `fsync`/`FlushFileBuffers`; **(3)** Commit into `ADR-002` DB inside ONE ACID transaction enforcing **two independent uniqueness constraints** — `UNIQUE(seq)` and `UNIQUE(audit_idempotency_key)` — **NEVER composite `ON CONFLICT(seq, audit_idempotency_key)`**: pre-check/upsert by `audit_idempotency_key` (`if key exists with identical digest -> idempotent no-op; if different digest or cross-frame key collision -> fail closed SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT`), then insert by `seq` (if `seq` collides on distinct key -> fail closed **`SECURITY_LOCKOUT_SEQ_COLLISION`**, `WAL_UNAVAILABLE_HALTED`), updating `system_runtime_state` atomically; **(4)** Send HTTP ACK strictly after (2) & (3).
      - *Mandatory Ordered WAL Replay, Recovery State Classification & Safe Purge Protocol (`IA-00.12-05`, `IA-00.14-03`):* Recovery executes strictly **BEFORE evaluating `N_local == N_anchored`**:
        1. **Validate WAL Frames & Truncate Torn Tail:** Scan WAL sequentially verifying `frame_sha256`, `payload_len`, valid `.ffffffZ` `first_unanchored_utc` & `max_seen_utc`, `seq_end == seq_start + k - 1` (`k >= 1`), and `len(idem_keys) == len(set(idem_keys)) == k` (else fail closed `SECURITY_LOCKOUT_WAL_CORRUPTION` / `IDEMPOTENCY_CONFLICT`). Any incomplete/corrupt **trailing** frame truncates cleanly; **mid-file checksum corruption** fails closed (`SECURITY_LOCKOUT_WAL_CORRUPTION`, `503 NOT_READY`).
        2. **Frame Deduplication, Inter-Frame Overlap & Gap Check:** Deduplicate identical intact `batch_tx_id` frames (conflicting digest -> `WAL_CORRUPTION`), reject any inter-frame overlapping sequences (`fr.seq_start <= prev.seq_end` -> **`SECURITY_LOCKOUT_WAL_CONFLICT`**), and reject inter-frame sequence gaps (`fr.seq_start != prev.seq_end + 1` -> **`SECURITY_LOCKOUT_WAL_SEQUENCE_GAP`**).
        3. **Replay Distinguishing Overlap, Collision, Duplicate Keys & Valid WAL-Ahead BEFORE `N_local == N_anchored`:** Compare each ordered frame sequentially against `db_tip` and the cumulative committed key map `db_idems` (**updating `db_idems` on every replayed frame!**):
           - *Exact Already-Committed Replay (`fr.seq_end <= db_tip`):* Verify EVERY `ik` in `fr.idem_keys` already exists in `db_idems` matching the committed digest (`same payload/frame digest -> idempotent skip`); if `ik` is missing/new at an already-committed `seq <= db_tip` -> **`SECURITY_LOCKOUT_SEQ_COLLISION`**; if `ik` exists with a distinct digest -> **`SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT`**.
           - *Partial DB/WAL Overlap (`fr.seq_start <= db_tip < fr.seq_end`):* Partial sequence overlap across `db_tip` MUST fail closed (**`SECURITY_LOCKOUT_WAL_CONFLICT`**) — NEVER misclassify as `WAL_SEQUENCE_GAP`!
           - *Missing Sequence Gap (`fr.seq_start > db_tip + 1`):* Fail closed **`SECURITY_LOCKOUT_WAL_SEQUENCE_GAP`**.
           - *Valid WAL-Ahead Replay (`fr.seq_start == db_tip + 1`):* If ANY `ik` in `fr.idem_keys` already exists in `db_idems` (same or distinct digest reused at a new `seq`!) -> fail closed **`SECURITY_LOCKOUT_IDEMPOTENCY_CONFLICT`**; otherwise atomically commit `[fr.seq_start..fr.seq_end]` into `audit_log`, **insert all `fr.idem_keys` into `db_idems`**, advance `db_tip = fr.seq_end` & `max_seen_utc = max(max_seen_utc, fr.max_seen_utc)`, **strictly BEFORE comparing `audit_log_seq_tip == N_anchored`**.
        4. **WORM & Contiguous KRL Reconciliation:** Reconcile WORM `(N_anchored, H_anchored, worm_audited_krl_seq, worm_krl_tip_entry_sha256)` and External KRL (`1..krl_tip`), projecting un-audited `DATA_ERASURE_RECORD`s ascending from `local_audited_krl_seq + 1` and flushing remaining `[N_anchored + 1 .. audit_log_seq_tip]`.
        5. **Safe Selective WAL Cleanup:** Purge/truncate strictly verified WAL frames `frame.seq_end <= N_anchored_new` ONLY after WORM + DB reset confirm cleanly.
      - *Expanded 9-Row Deterministic Profile B WAL Crash Matrix (`Binary/Process-Kill Simulation UNVERIFIED — RUNTIME DEFERRED` — Phase 02):*
        | Crash / Fault Point | WAL State | DB State | Remote WORM | Startup Recovery Outcome |
        | :--- | :--- | :--- | :--- | :--- |
        | **1. Before single/batch WAL `fsync` finishes (`k >= 1`)** | Torn trailing frame failing `SHA-256` | Untouched | Unchanged | Torn trailing batch frame truncated strictly to last intact `SHA-256` frame (`batch` discarded cleanly; zero ACKed loss). |
        | **2. Mid-file WAL `SHA-256` mismatch** | Non-trailing corrupt bytes | Unchanged | Unchanged | **Fail closed `SECURITY_LOCKOUT_WAL_CORRUPTION`** (`503 NOT_READY`); zero silent skip of corrupt interior frames. |
        | **3. After WAL `fsync`, before DB commit (`k >= 1`)** | Intact verified `batch_tx_id` frame (`[seq_start..seq_start+k-1]`, `max_seen_utc`) | Missing `[seq..]` | Unchanged | WAL-ahead step replays entire atomic `k`-event batch idempotently (`audit_idempotency_key`) BEFORE WORM equality check, then anchors cleanly. |
        | **4. After DB commit, before client ACK** | Intact frame | Committed `[seq..]` | Unchanged | Retry with same `idempotency_key` verifies matching digest and returns original response without allocating duplicate `seq`. |
        | **5. WAL `fsync` I/O failure** | Write/sync error | Not modified | Unchanged | Sets shared state + host emergency lockout sentinel to `WAL_UNAVAILABLE_HALTED` (`503 NOT_READY`). |
        | **6. DB failure after WAL `fsync`** | Intact frame | Rolled back | Unchanged | Sets `WAL_UNAVAILABLE_HALTED` (`503 NOT_READY`); recovery replays intact WAL batch atomically prior to `READY`. |
        | **7. During remote WORM `PUT` upload** | Intact | `audit_log_seq_tip > N_anchored` | Unchanged | Re-reads WORM tip `(N_anchored, H_anchored, worm_audited_krl_seq)` and retries remaining suffix idempotently. |
        | **8. After WORM `PUT` `[..1500]` succeeds, before checkpoint reset (with crashed WAL-ahead `[1501..1502]`)** | `[1..1500]` + WAL-ahead `[1501..1502]` | Stale `N_local=1500`, `N_unanchored>0` | `N_anchored=1500` | Ordered recovery replays `[1501..1502]` **BEFORE** checking `N_local == N_anchored`, flushes `[1501..1502]` to `1502`, resets `N_unanchored=0`, purges strictly `seq_end <= 1502`. |
        | **9. Duplicate `batch_tx_id` / overlapping ranges / `seq` collision** | Duplicate/overlap frame | Protected by independent `UNIQUE(seq)` & `UNIQUE(audit_idempotency_key)` | Unchanged | Identical `batch_tx_id`/`idempotency_key` deduplicates safely; payload mismatch or overlapping/duplicate `seq` fails closed (`SECURITY_LOCKOUT_WAL_CONFLICT` / `SEQ_COLLISION`). |
      - *(Profile A vs Profile B choice remains `UNRESOLVED` pending `ADR-002`.)*
  - *Degraded-Mode Contradiction Resolution & Owner Decision (`OD-01` — Remains `UNRESOLVED`):*
    - **Documented Default Policy (Option A — Strict Fail-Closed HTTP 503, Not Yet Owner-Ratified):** In `WRITE_PAUSED_DEGRADED`, all new customer ticket admissions, state-changing writes, and HITL dispatches reject with **HTTP 503 (`AUDIT_CHECKPOINT_PAUSED`, `Retry-After`)**; zero unanchored `INGESTED_UNCOMMITTED` customer PII backlog is permitted. *(Compliance erasures operate strictly via Step 0 reservation -> External KRL + Tombstones -> `erasure_recovery_spool` capped at `MAX_DEGRADED_ERASURE_PENDING = 100` containing ZERO inbound customer PII, preventing any bypass around `OD-01`.)*
    - **Alternative Requiring Explicit Owner Decision (`OD-01` — Option B, `UNRESOLVED`):** Bounded `PS-DEK`-encrypted ingress buffer (`<= 500` tickets / `<= 50MB`) requires written Project Owner approval before implementation. Neither Option A nor Option B may be treated as finalized until the Owner formally resolves `OD-01`.
  - *Authoritative 7-State Checkpoint & Availability State Machine (Shared Across All Workers):*
    | System State | Entry Condition | `/health/ready` | Accepted Operations | Rejected Operations & HTTP Status | Exit Condition |
    | :--- | :--- | :---: | :--- | :--- | :--- |
    | **`NORMAL`** | $\Delta T_{\text{mono}} < 30\text{m}$ AND $N_{\text{unanchored}} < 250$ AND shared WAL/DB/KRL healthy | `200 READY` | All reads, ticket ingest, RAG drafts, HITL approvals/dispatches | None | Warning at $\ge 30\text{m}/250$; flushes at $\ge 15\text{m}/100$. |
    | **`WARNING`** | $30\text{m} \le \Delta T_{\text{mono}} < 60\text{m}$ OR $250 \le N_{\text{unanchored}} < 500$ | `200 READY` | All normal ops (`N + r + k <= 500`), telemetry alerts active | None | Resets to `NORMAL` on WORM ACK; `WRITE_PAUSED_DEGRADED` once $N_{\text{unanchored}} \ge 500$ or $\Delta T \ge 60\text{m}$. |
    | **`WRITE_PAUSED_DEGRADED`** | $\Delta T_{\text{mono}} \ge 60\text{m}$ OR $N_{\text{unanchored}} \ge 500$ | **`503 NOT_READY`** | Read-only views, `/health/live` (`200`), offline audit verify, Step 0 pre-reserved Phase A KRL + spool (`<= 100`) | Ticket writes & state mutations / HITL dispatches $\rightarrow$ **HTTP 503** | Enters `RECOVERY_RECONCILING` when external WORM connectivity restores. |
    | **`RECOVERY_RECONCILING`** | WORM restored or cold-boot / crash WAL+KRL+spool coordinator running | **`503 NOT_READY`** | Read-only views, `/health/live`, WAL-ahead replay, KRL receipt synthesis, WORM uploads | State-changing writes paused $\rightarrow$ **HTTP 503** | `WAL == DB == WORM`, `N_unanchored == 0`, `first_unanchored_utc = null`, `local_audited_krl_seq == worm_audited_krl_seq == krl_tip` $\rightarrow$ `NORMAL`. |
    | **`WAL_UNAVAILABLE_HALTED`** | Local WAL/DB disk I/O error, missing perms, `WAL_CORRUPTION`/`CONFLICT`, or `SEQ_COLLISION` | **`503 NOT_READY`** | `/health/live`, read-only diagnostics | All state-changing writes $\rightarrow$ **HTTP 503 (`AUDIT_WAL_UNAVAILABLE`)** | Storage restored & WAL/DB integrity verification passes. |
    | **`WAL_CAPACITY_EXHAUSTED`** | Local WAL limit reached prior to 500 records | **`503 NOT_READY`** | Read-only views, flush retries | New inbound writes & state changes $\rightarrow$ **HTTP 429 / 503** | WORM catch-up drains verified WAL frames `seq_end <= N_anchored_new`. |
    | **`EXTERNAL_STORE_UNAVAILABLE_STARTUP`** | Startup cannot reach external WORM/KRL anchors | **`503 NOT_READY`** | `/health/live`, admin forensic read-only CLI | All traffic & state writes blocked $\rightarrow$ **HTTP 503** | WORM & KRL reachable + full reconciliation passes. |

- **Startup External Reconciliation, Multi-Worker Coordination, Shared Emergency Sentinel & Restart Isolation (`P1.4`, `IA-08-12`, `IA-00.12-06`):**
  1. **Node-Wide Cold Startup Coordinator (`startup_coord_lock`, `<= 5.0s` target under `NFR-AVAIL-002`):** Cold boot / multi-worker simultaneous restart acquires an exclusive **Node-Wide Startup Coordinator Lease (`startup_coord_lock`)** in `ADR-002` transactional storage (blocking competing restarting workers fail-closed at `503 NOT_READY` while leading worker executes sync recovery; zero tech selected under `ADR-002 = UNRESOLVED`). The coordinator validates External WORM manifest `(N_anchored, H_anchored, epoch_id, worm_audited_krl_seq, anchored_utc)` (`SECURITY_LOCKOUT_WORM_MANIFEST_CORRUPT` on digest/schema fail) **and** Authoritative External KRL (`krl_tip` strictly contiguous `1..krl_tip`, `tombstone_ids[]`) + Tombstone Registry (`NFR-SEC-002`). Unreachability sets `EXTERNAL_STORE_UNAVAILABLE_STARTUP` (`503 NOT_READY`).
  2. **Deterministic Sequence, Clock & Recovery Reconciliation Order:**
     - Step 1: Validate WAL & replay all intact WAL-ahead frames strictly (`seq_end > audit_log_seq_tip`) BEFORE checking `N_local >= N_anchored` (`IA-00.12-05`).
     - Step 2: Enforce `N_local >= N_anchored` (`else SECURITY_LOCKOUT_HISTORY_REGRESSION`), `H'_N_anchored == H_anchored` (`else SECURITY_LOCKOUT_HASH_CONFLICT`), strictly contiguous KRL `1..krl_tip` (`else SECURITY_LOCKOUT_KRL_GAP`/`ROLLBACK`/`AUDIT_MISMATCH`), and trusted clock checks (`max_seen_utc`, `anchored_utc`, `first_unanchored_utc`, `last_audit_timestamp_utc`, `60s` rollback rule).
     - Step 3: Upsert any un-synced `KRLRevocationEntry.tombstone_ids[]`, finish `replay-erasures`, project un-audited KRL receipts (`krl_seq > local_audited_krl_seq`) monotonically with trusted server time, anchor remaining `[N_anchored + 1 .. audit_log_seq_tip]` to WORM, reset `N_unanchored = 0`, `first_unanchored_utc = null`, sync `local_audited_krl_seq == worm_audited_krl_seq == krl_tip`, purge strictly verified WAL `seq_end <= N_anchored_new` + synced spool/reservation entries, clear any host emergency lockout sentinel, and atomically publish active `boot_generation_id`, `breaker_state = NORMAL`, and `security_lockout_code = null` in shared `system_runtime_state`.
  3. **Authoritative Multi-Worker Readiness, `TTL = 0ms` Shared State & Fail-Closed Shared Emergency Sentinel (`CON-08`, `CON-02`, `IA-00.12-06`, `IA-00.14` Residual):**
     - **Shared Host-Visible Emergency Lockout Sentinel (`system_emergency_lockout.json`):** Conceptual ownership belongs to the **single-node shared runtime (`SERVIQ_RUNTIME_DIR`)** under strict OS service-account ACLs (`0600` POSIX / Windows service ACL `CON-02`) accessible across **ALL worker processes** (a worker-local RAM boolean or PID-local flag MUST NEVER be relied upon). Whenever ANY worker hits DB unreachability, asymmetric DB failure/contention, WAL I/O fault, corrupt capacity counters, or inability to write `system_runtime_state`, it writes `(lockout_code, krl_generation_token, boot_generation_id, timestamp_utc, worker_id)` atomically via same-directory staging (`system_emergency_lockout.json.tmp.<worker_id>.<uuid>` -> `fsync` -> atomic replace) using Windows `FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE` compatibility semantics (`bounded retry on transient ERROR_SHARING_VIOLATION before fail-closed halt; live Windows cross-process lock behavior remains UNVERIFIED — RUNTIME DEFERRED`).
     - **Deterministic Sentinel Evaluation Matrix (`TTL = 0ms` — Fail-Closed Always Outside Clean `ENOENT`):**
       | Sentinel State Observed on Probe | Permitted Interpretation / Action | `/health/ready` Outcome |
       | :--- | :--- | :---: |
       | **`ENOENT` (`FileNotFoundError`)** | **ONLY safe absent-sentinel signal** (no host emergency sentinel present; worker still checks `system_runtime_state` + `WAL_tip == DB_tip` + local DB/indices) | *Proceed to `system_runtime_state`* |
       | **Valid Active Emergency Sentinel** | Valid JSON matching active schema (`lockout_code`, `krl_generation_token`, `timestamp_utc`, `worker_id`) | **`503 NOT_READY` (`<lockout_code>`)** |
       | **Corrupt, Malformed, or Truncated File** (e.g., partial write / 0 bytes / invalid JSON / missing fields) | **NEVER treat as absent or fall back to `200 READY`** — fail closed immediately & block fast single-worker join | **`503 NOT_READY` (`EMERGENCY_SENTINEL_CORRUPT`)** |
       | **Unreadable / `EACCES` / `EPERM` / Sharing Fault** | Permission denied or host I/O error prevents confirming absent sentinel — fail closed immediately | **`503 NOT_READY` (`EMERGENCY_SENTINEL_UNREADABLE`)** |
       | **Stale Generation Sentinel** (lingering file from prior `boot_generation_id` despite DB showing healthy state) | Incomplete cleanup or crash across `startup_coord_lock` — workers NEVER silently unlink or ignore lingering sentinels outside coordinated `RECOVERY_RECONCILING` | **`503 NOT_READY` (`STALE_EMERGENCY_SENTINEL_PRESENT`)** |
     - **Recovery & Cleanup Boundary:** Cleared ONLY under exclusive `startup_coord_lock` at the close of clean node-wide `RECOVERY_RECONCILING` **strictly BEFORE** publishing fresh `boot_generation_id`, `breaker_state = NORMAL`.
     - **Strict Elimination of Stale Cache vs. Sync Contradiction (`MAX_READINESS_CACHE_TTL_MS = 0`):** To uphold `<= 100ms` propagation without stale `200 READY` windows, `/health/ready` caches **only** remote cold-startup WORM/KRL reconciliation (`boot_generation_id`) and executes **`TTL = 0ms` synchronous local reads** of BOTH `system_runtime_state` (`ADR-002`) and `system_emergency_lockout.json` (`< 10ms` typical, failing closed `503 NOT_READY` `READINESS_STATE_UNAVAILABLE` on DB contention).
  4. **Single-Worker Crash-Restart vs. Full-Node Cold Startup Isolation (`F3`):**
     - *Single-Worker Restart Joining Healthy `READY` Node:* Permitted **ONLY IF** shared `system_runtime_state` shows active `boot_generation_id`, `security_lockout_code = null`, `breaker_state in {NORMAL, WARNING}`, `system_emergency_lockout.json` confirms clean **`ENOENT`** (`not corrupt/unreadable/stale`), **AND (`Profile B` only) `WAL_tip == DB_tip` holds cleanly (`no orphaned uncommitted WAL-ahead frames or crashed writer state`)**. Otherwise forces exclusive `startup_coord_lock` (`RECOVERY_RECONCILING` -> `503 NOT_READY`).

- **Disaggregated Threat Model with Vector-by-Vector Security Analysis (AUD-021, AUD-027, AUD-033, P1.4):**
  - **Threat A — Database-Only Compromise:** Direct SQL read/write access without runtime memory, $K_{\text{audit}}$, or external WORM credentials:
    - *Vector A.1 — Record Modification:* Alters payload, ciphertext, IV, or metadata in row $k$. Detected via `ciphertext_sha256` mismatch or HMAC `H_k' != H_k` upon verification run (delayed until verification; mitigated against stealth by periodic checks).
    - *Vector A.2 — Record Insertion:* Inserts row between $k-1$ and $k$. Breaks contiguous `seq` and downstream `H_{k+1}` upon verification run.
    - *Vector A.3 — Mid-Chain Deletion:* Deletes row $k$. Breaks contiguous `seq` and `H_{k+1}` evaluated against `H_{k-1}` upon verification run.
    - *Vector A.4 — Suffix / Tail Truncation:* Deletes last $M$ rows from DB tip. **Local hash-chain validity DOES NOT prove history completeness:** the truncated prefix passes local Tier 1/2 checks cleanly. Detected **ONLY** via external WORM reconciliation (synchronous at startup + scheduled checks `15–60m`), leaving records within the unanchored window ($\le 60\text{m}$ / $\le 500$ records) exposed until next checkpoint reconciliation.
    - *Vector A.5 — Snapshot Rollback:* Restores older valid DB snapshot. Passes local verification; detected **ONLY** via external WORM reconciliation (`N_local < N_anchored` or tip hash mismatch) synchronously at startup or next check.
    - *Vector A.6 — Historical Replay & Record Reordering:* Appending valid past row $j$ or swapping rows $i \leftrightarrow j$ breaks monotonic `seq == i` and chaining `H_{i-1} -> H_i` upon verification run (NOT prevented at raw SQL write layer if DB credentials are stolen).
    - *Vector A.7 — Stale Checkpoint Attack (Network Blackhole):* Attacker blocks outgoing WORM traffic while mutating local DB. Detected operationally when monotonic timer hits warning ($\Delta T_{\text{mono}} \ge 30\text{m}$) or hard circuit breaker ($\Delta T_{\text{mono}} \ge 60\text{m}$), halting writes. Relies on monotonic runtime timer and cross-restart `first_unanchored_utc` reconciliation checks.
    - *Vector A.8 — Verifier Compromise:* HMAC offers **0% defense** if runtime verification code is subverted; mitigated operationally by running an independently code-signed offline verification CLI from trusted read-only media.
  - **Threat B (App Server Compromise):** Pre-breach external WORM anchors remain immutable; compromised runtime can forge new entries/checkpoints until runtime IDS or out-of-band revocation.
  - **Threat C (Offline Key Exfiltration):** Forged DB rows diverge from external WORM anchors upon verification.
  - **Threat D (Root / Cloud Admin Compromise):** Fails loudly; physical deletion mitigated only by isolated offline/cross-account WORM backups.
- **Non-Repudiation Disclaimer:** Symmetric HMAC provides tamper-evident integrity and verifiable ordering, NOT legal non-repudiation against the server holding $K_{\text{audit}}$. Asymmetric per-agent signing (e.g., Ed25519) is deferred post-MVP.
- **Measurable Target:** Zero VCS credentials; strict JCS conformance dynamically extracted from `docs/02` Vectors 1–10 + authentic RFC 8785 Appendix B (`APPB-B1`, `APPB-B2`) + self-authored spec-rule checks (`KA-01..04`) + raw-token non-negative safe integers `0..2^53-1` (`Py+Node` rejecting `9007199254740991.2`, `9007199254740993`, `-5`, `-0`); closed 3-case `Payload_i` schema (real raw ciphertext byte hashing, `ticket_id=null` on all `NONE` ops, closed enums/redacted PII errors, RFC 4648 §3.5 `enc_tag`); `ArchiveExpiryManifest M_K` (`17`/`19`-field + `K_archive^(v)` `SIGN_NEW` vs `VERIFY_HISTORICAL`); Profile A / Profile B `SHA-256` WAL (`UNIQUE(seq)` + `UNIQUE(audit_idempotency_key)` + Writer-Lock `WAL_tip == DB_tip` + WAL-ahead-first replay & `seq_end <= N_anchored` cleanup); trusted `max_seen_utc` (`MAX_PLAUSIBLE_STEP = 31,536,000s`, `external_krl_tip == 0` genesis gate, external-timestamp immunity); `N+R_4a+k<=500` & unified `D_total<=100` (`HTTP 503` fail-closed default); `TTL=0ms` synchronous shared `system_runtime_state` + fail-closed host emergency sentinel (`ENOENT`-only absent; `CORRUPT`/`UNREADABLE`/`STALE_EMERGENCY_SENTINEL_PRESENT` -> `503 NOT_READY`).
- **Verification Method:** Secret scanning (`ADR-001` CI gate), strict RFC 8785 parser/serializer suite (`docs/02` dynamic block extraction + 4 mutation-failure checks, raw numeric precision checks, `APPB-B1`/`B2` + `KA-01..04`, malformed/depth tests; 3rd-party libs `UNVERIFIED — DEPENDENCY NOT INSTALLED`), `Payload_i` raw-ciphertext checks, `ArchiveExpiryManifest M_K` `SIGN_NEW` vs `VERIFY_HISTORICAL` checks, unified `D_total <= 100` & KRL `lease_epoch` fence + contiguous prefix checks, Profile B WAL Writer-Lock & crash-recovery checks, trusted clock & `MAX_PLAUSIBLE_STEP`/`external_krl_tip` checks, and 6-case emergency sentinel fail-closed checks *(live runtime/DB/WAL crash, concurrency & WORM/KMS tests `UNVERIFIED — RUNTIME DEFERRED` to Phase 02/03)*.

---

### 3. Performance & Latency (PERF)

#### NFR-PERF-001: Retrieval Stage Latency
- **Category:** Performance & Latency
- **Description:** The hybrid retrieval pipeline (dense vector search, sparse BM25 query, and reciprocal rank fusion) must complete execution within strict latency bounds over a knowledge base of at least 1,000 documents (approx. 10,000 chunks).
- **Measurable Target:** Hybrid retrieval p50 latency $\le 150\text{ms}$; p95 latency $\le 300\text{ms}$.
- **Verification Method:** Benchmark load test measuring execution time across 100 representative support queries (Sub-Suite 4A `MET-OPS-01`, $N=100$, $k=95$; optional 500 stress profile).

#### NFR-PERF-002: End-to-End Response Draft Generation Latency
- **Category:** Performance & Latency
- **Description:** From the arrival of an ingested ticket to the completion of hybrid retrieval, LLM generation, citation verification, and draft delivery to the Agent Workbench, the total turnaround time must remain responsive.
- **Measurable Target:** End-to-end draft creation p50 latency $\le 2.5\text{s}$; p95 latency $\le 4.5\text{s}$ (excluding external LLM cold-start anomalies).
- **Verification Method:** Synthetic end-to-end transaction timing logged via distributed tracing across Sub-Suite 4B (`MET-OPS-03`, $N=50$, $k=48$ under `CON-06` API quotas).

#### NFR-PERF-003: Agent Workbench UI Responsiveness
- **Category:** Performance & Latency
- **Description:** The web-based Agent Workbench interface must render ticket details, customer thread history, and interactive citation highlights with zero perceptible UI freezing.
- **Measurable Target:** Time to Interactive (TTI) $\le 1.5\text{s}$; Client DOM citation hover-to-highlight latency $\le 50\text{ms}$ ($\le 100\text{ms}$ hard E2E ceiling including lazy fetch); UI frame rate maintained at $\ge 60\text{ FPS}$.
- **Verification Method:** Automated browser performance & UI interaction audit runner (tooling TBD in `ADR-005` per `CON-05`).

#### NFR-PERF-004: Document Ingestion Throughput
- **Category:** Performance & Latency
- **Description:** The document ingestion and dual-indexing pipeline must process typical support documents (average 5 pages / 2,500 words) efficiently without exhausting local system memory.
- **Measurable Target:** Ingestion throughput $\ge 5\text{ pages/second}$ (or $\le 1.0\text{s}$ per standard 5-page document parsed, chunked, and dual-indexed).
- **Verification Method:** Batch ingestion benchmark test measuring processing time across 100 sample documents.

---

### 4. Reliability & Fault Tolerance (REL)

#### NFR-REL-001: External LLM Resilience & Rate Limit Handling
- **Category:** Reliability & Fault Tolerance
- **Description:** The platform must gracefully handle external LLM API rate limits (HTTP 429), timeouts, and transient network errors through an exponential backoff retry policy with jitter, followed by fallback to human escalation if retries fail.
- **Measurable Target:** Zero unhandled crashes or dropped tickets during upstream API outages; maximum retry count $= 3$; exponential backoff factor $= 2.0$.
- **Verification Method:** Fault injection testing with simulated 429 and 503 upstream API HTTP responses.

#### NFR-REL-002: Database & Index Transactional Integrity
- **Category:** Reliability & Fault Tolerance
- **Description:** In the event of a crash during document ingestion, ticket creation, or indexing, the system must maintain transactional consistency. Incomplete chunk batches or corrupted index states must be automatically cleaned or rolled back.
- **Measurable Target:** 0 orphaned chunks or asymmetric index entries (where chunk exists in dense index but missing in sparse index, or vice-versa) after abrupt process termination.
- **Verification Method:** Chaos/kill-process testing during active multi-document batch ingestion.

#### NFR-REL-003: Idempotent Ticket Processing
- **Category:** Reliability & Fault Tolerance
- **Description:** Processing pipelines must be strictly idempotent to prevent duplicate messages or double-state transitions in the event of network packet retries or duplicate webhook delivery.
- **Measurable Target:** Exactly 1 output ticket draft generated per unique `idempotency_key` or message UUID, regardless of retry frequency.
- **Verification Method:** Automated test firing 10 identical concurrent requests with the same idempotency token.

---

### 5. Scalability & Capacity (SCAL)

#### NFR-SCAL-001: Knowledge Base Capacity
- **Category:** Scalability & Capacity
- **Description:** In the Phase 01 MVP baseline, the system must comfortably support a knowledge base of up to 5,000 documents (approx. 50,000 chunks) with linear search complexity scaling and constant memory footprint.
- **Measurable Target:** Storage footprint for 50,000 chunks $\le 1.5\text{ GB}$ (vectors + lexical index + metadata); search latency degradation $< 20\%$ between 1,000 chunks and 50,000 chunks.
- **Verification Method:** Scalability benchmark script generating and indexing synthetic chunk datasets up to 50,000 items.

#### NFR-SCAL-002: Concurrent Agent Session Handling
- **Category:** Scalability & Capacity
- **Description:** The local/single-node development runtime must support at least 5 concurrent active agent sessions (simulated) reviewing tickets without memory exhaustion or lock contention.
- **Measurable Target:** 5 concurrent active agent requests handled with zero 500 errors and p95 API response time $\le 500\text{ms}$.
- **Verification Method:** Concurrent load simulation via scriptable HTTP load generator (tool selection deferred to Phase 01 `ADR-001` per `CON-05`).

---

### 6. Maintainability & Code Quality (MAINT)

#### NFR-MAINT-001: Modular Architecture & Separation of Concerns
- **Category:** Maintainability & Code Quality
- **Description:** The codebase must adhere to Clean Architecture / Hexagonal Architecture principles. Business logic, retrieval interfaces, LLM generation adapters, and storage repositories must be isolated via explicit abstract interfaces, enabling hot-swapping of vector stores or LLM providers without altering core application workflows.
- **Measurable Target:** 100% of third-party external integrations (LLM API, vector store, lexical engine, database) wrapped behind abstract interfaces; 0 direct vendor imports in business domain services.
- **Verification Method:** Static code analysis and dependency architecture boundary linting (candidate tooling TBD in `ADR-001`, e.g., `import-linter` or TS/Go module rules).

#### NFR-MAINT-002: Strict Typing & Linting Compliance
- **Category:** Maintainability & Code Quality
- **Description:** All code must have static type annotations and comply with strict linting and formatting rules.
- **Measurable Target:** Zero static type checker errors (strict mode); 100% compliance with automated code formatters (candidate tooling TBD in `ADR-001`, e.g., mypy/pyright/ruff/eslint/golangci-lint); cyclomatic complexity $\le 10$ per function.
- **Verification Method:** Automated CI/CD lint and type check pipelines.

#### NFR-MAINT-003: Comprehensive API Specification
- **Category:** Maintainability & Code Quality
- **Description:** Every HTTP endpoint, data model, and schema must be documented via an interactive OpenAPI (Swagger) specification automatically generated from code definitions.
- **Measurable Target:** 100% of public endpoints documented with request/response schemas, sample payloads, and status codes.
- **Verification Method:** OpenAPI schema validation against automated API test cases.

---

### 7. Resource Consumption (RES) — Strict Hardware Constraints

#### NFR-RES-001: Strict RAM Ceiling on Host Machine
- **Category:** Resource Consumption
- **Description:** The entire local development stack (backend service, frontend server, local databases/indices, and background processes) must execute within an 8GB RAM Windows environment without triggering Out-Of-Memory (OOM) errors or forcing excessive disk swapping.
- **Measurable Target:** Total idle memory consumption of all Serviq processes combined $\le 1.2\text{ GB}$; peak active memory consumption during heavy batch ingestion or retrieval $\le 3.5\text{ GB}$ (leaving $\ge 4.5\text{ GB}$ for the host Windows OS and IDE).
- **Verification Method:** Windows Performance Monitor / PowerShell process working set tracking during high-intensity test scenarios.

#### NFR-RES-002: Zero Dedicated GPU Dependency
- **Category:** Resource Consumption
- **Description:** The core platform, local indexing, chunking, retrieval fusion, and evaluation harness must run entirely on standard x86 CPU architecture. Dense vector representations must use either lightweight CPU-optimized embedding libraries or managed external embedding APIs.
- **Measurable Target:** 100% functionality operational on standard CPU with 0 CUDA/GPU driver requirements.
- **Verification Method:** Execution in a test environment with all GPU devices explicitly disabled.

#### NFR-RES-003: Disk Space & File Footprint
- **Category:** Resource Consumption
- **Description:** The disk footprint for application code, dependencies, local databases, and temporary build artifacts must remain minimal.
- **Measurable Target:** Total installation and working directory disk footprint (excluding external document datasets) $\le 2.0\text{ GB}$.
- **Verification Method:** Automated disk usage check in clean workspace environment.

---

### 8. Availability & Resilience (AVAIL)

#### NFR-AVAIL-001: Graceful Degradation on AI Pipeline Failure (Qualified by `NFR-SEC-004` Audit Boundary)
- **Category:** Availability & Resilience
- **Description:** If the dense embedding service or external LLM API becomes unreachable while audit persistence, WAL, and authoritative KRL remain healthy, the platform must not crash and must gracefully degrade by queueing incoming tickets to the human agent review queue (`AWAITING_AGENT_REVIEW`) with the banner `"AI Assistance Temporarily Unavailable — Manual Handling Active"`. **Security Precedence (`IA-08-12`):** `NFR-AVAIL-001` does NOT override fail-closed security gates:
  1. *AI Pipeline Offline + Audit Persistence Healthy:* **100%** of valid inbound tickets succeed and enter the manual HITL queue.
  2. *WORM Temporarily Offline Within Allowed Window (`N + k <= 500` AND $\Delta T < 60\text{m}$):* Tickets remain queued via Profile A DB / Profile B local WAL staging.
  3. *Extended WORM Outage Exceeding Hard Breaker ($N \ge 500$ OR $\Delta T \ge 60\text{m}$):* Under documented default **Option A** (`OD-01` `UNRESOLVED`), new `POST /tickets` and state mutations reject with **HTTP 503 (`AUDIT_CHECKPOINT_PAUSED`)**.
  4. *KRL Unreachable or Audit-Chain Integrity Lockout:* Traffic fails closed (`HTTP 503 NOT_READY`).
- **Measurable Target:** **100%** of customer tickets queued when AI pipeline fails *while audit/WAL/KRL persistence remains healthy*; fail-closed **HTTP 503** otherwise per `NFR-SEC-004`.
- **Verification Method:** Fault injection cutting external LLM connectivity vs exhausting WORM exposure boundary (`#501` / `60m`) and verifying `NFR-SEC-004` precedence.

#### NFR-AVAIL-002: Fast Process Startup, Synchronous Shared-State Readiness & Fail-Closed Health Probes (`IA-00.12-06`)
- **Category:** Availability & Resilience
- **Description:** Cold startup (serialized across node startup via exclusive `startup_coord_lock`) MUST initialize services, verify DB/indices, run synchronous external WORM anchor & KRL/Tombstone reconciliation (`NFR-SEC-004`), validate `max_seen_utc` & WAL-ahead replay, project pending KRL/spool entries, recompute Step 0 `D_total`, clear any lingering `system_emergency_lockout.json` strictly before publishing `boot_generation_id` (`NORMAL`), and promote `READY`. Single-worker restarts joining an already-`READY` node require active `boot_generation_id`, clean **`ENOENT`** on `system_emergency_lockout.json`, no lockouts, and (`Profile B`) `WAL_tip == DB_tip`. Under runtime operation (`CON-08`), `/health/ready` caches **only** the cold-boot remote reconciliation check and performs **`TTL = 0ms` synchronous local reads** of BOTH `system_runtime_state` (`ADR-002`) and `system_emergency_lockout.json`, failing closed immediately (`503 NOT_READY`) on DB contention (`READINESS_STATE_UNAVAILABLE`), corrupt/truncated sentinel (`EMERGENCY_SENTINEL_CORRUPT`), unreadable sentinel (`EMERGENCY_SENTINEL_UNREADABLE`), or stale sentinel (`STALE_EMERGENCY_SENTINEL_PRESENT`).
- **Measurable Target:** Cold process startup through synchronous WORM/KRL reconciliation to **`READY`** $\le 5.0\text{ seconds}$; `/health/ready` (`TTL = 0ms` local shared-state check) & `/health/live` probe responses $\le 100\text{ms}$; cross-worker `NOT_READY` propagation via `system_runtime_state` / shared emergency sentinel $\le 100\text{ms}$.
- **Verification Method:** Analytical readiness protocol verification; live cold-start timing, `CON-08` multi-worker lock contention, and fault-propagation probes (`UNVERIFIED — RUNTIME DEFERRED` pending `ADR-002`).

---

### 9. Accessibility & Usability (ACC)

#### NFR-ACC-001: Agent Workbench Web Accessibility
- **Category:** Accessibility & Usability
- **Description:** The user interface for the Agent Workbench and Admin Console must adhere to standard web accessibility guidelines to accommodate diverse operators.
- **Measurable Target:** Compliance with WCAG 2.1 Level AA standards (color contrast ratio $\ge 4.5:1$ for normal text, full keyboard navigation for ticket review and approval actions).
- **Verification Method:** Automated WCAG / UI accessibility audit runner (scoring $\ge 90$; tooling TBD in `ADR-005` per `CON-05`).

---

### 10. Testability & CI/CD Readiness (TEST)

#### NFR-TEST-001: Comprehensive Automated Test Coverage
- **Category:** Testability & CI/CD Readiness
- **Description:** The codebase must maintain high automated test coverage across unit, integration, and contract tests.
- **Measurable Target:** Overall line test coverage $\ge 85\%$; branch coverage $\ge 75\%$; critical RAG verification modules $\ge 95\%$ line coverage.
- **Verification Method:** Automated test coverage reporting in CI/CD pipeline (language-agnostic coverage tooling TBD in `ADR-001` per `CON-05`).

#### NFR-TEST-002: Deterministic Offline Test Execution
- **Category:** Testability & CI/CD Readiness
- **Description:** The entire core test suite (unit tests and mocked integration tests) must execute locally without internet connectivity and complete within a short duration to ensure rapid developer feedback loops.
- **Measurable Target:** Complete unit and mock test suite execution time $\le 45\text{ seconds}$ target ($\le 60\text{s}$ CI hard timeout) on the 8GB RAM Windows development machine.
- **Verification Method:** Local automated test runner executed in network-isolated mode.

---

### 11. Non-Functional Requirements Summary Matrix (14 Direct + 10 Cross-Cutting = 24 Total)

| Category | Requirement ID | Scope Type | Target Threshold | Verification Method |
| :--- | :--- | :--- | :--- | :--- |
| **Security** | `NFR-SEC-001` | Direct Feature | TLS 1.3 / AES-256; zero plaintext secrets on disk | Security Scan / Cipher Audit |
| **Security** | `NFR-SEC-002` | Direct Feature | $\ge 95\%$ PII recall; Luhn card mask; 7-Key isolation (`K_archive^(v)` `ACTIVE` sign / `VERIFY_ONLY` hist verify); unified Step 0 budget (`D_total = S_spooled + R_4b + R_4a <= 100`, `lease_epoch` KRL fencing, CAS single-row retry), contiguous `local_audited_krl_seq` prefix + disjoint `KRL_AUDIT_MISMATCH`, 17/19-field `ArchiveExpiryManifest M_K`; JCS `AAD` + `1..63` `OrgID` | Synthetic PII, Step 0 Conservation/Fencing/KRL Checks & `M_K` Key-State Suite |
| **Security** | `NFR-SEC-003` | Direct Feature | $\ge 95\%$ injection detection; 0 arbitrary exec | Red-Team Prompt Suite |
| **Security** | `NFR-SEC-004` | Cross-Cutting | 0 secrets; `docs/02`-extracted JCS + raw non-neg safe int `0..2^53-1` (`unwrap_jcs_value` non-coercing); 3-case `Payload_i` + `enc_tag`; Profile A/B `SHA-256` WAL (`UNIQUE(seq)` + `UNIQUE(audit_idempotency_key)`, Writer-Lock `WAL_tip == DB_tip`); server-only `max_seen_utc` + `MAX_PLAUSIBLE_STEP` + `external_krl_tip`; `N+R_4a+k<=500` & `D_total<=100` | CI Secret Scan / Extracted `docs/02` JCS + AppB + Raw-Token / WAL, Clock & `Payload_i` Verifier *(Runtime DEFERRED)* |
| **Performance** | `NFR-PERF-001` | Direct Feature | Retrieval p50 $\le 150\text{ms}$; p95 $\le 300\text{ms}$ | 100-Query Sub-Suite 4A Benchmark (`MET-OPS-01`) |
| **Performance** | `NFR-PERF-002` | Direct Feature | E2E Draft Gen p50 $\le 2.5\text{s}$; p95 $\le 4.5\text{s}$ | 50-Query Sub-Suite 4B Tracing (`MET-OPS-03`) |
| **Performance** | `NFR-PERF-003` | Direct Feature | UI TTI $\le 1.5\text{s}$; DOM Hover $\le 50\text{ms}$ ($\le 100\text{ms}$ E2E) | Browser Performance Audit (`ADR-005`) |
| **Performance** | `NFR-PERF-004` | Direct Feature | Ingestion $\ge 5\text{ pages/sec}$ | Batch Ingestion Benchmark |
| **Reliability** | `NFR-REL-001` | Direct Feature | 0 crashes on 429/503; max 3 retries backoff | Fault Injection Test |
| **Reliability** | `NFR-REL-002` | Direct Feature | 0 orphaned chunks / asymmetric index states | Process Kill Chaos Test |
| **Reliability** | `NFR-REL-003` | Direct Feature | Exactly 1 draft generated per idempotency key | 10 Concurrent Duplicate Calls |
| **Scalability** | `NFR-SCAL-001` | Direct Feature | 50k chunks in $\le 1.5\text{GB}$; latency deg $< 20\%$ | Synthetic Scale Benchmark |
| **Scalability** | `NFR-SCAL-002` | Cross-Cutting | 5 concurrent agents; 0 errors; p95 $\le 500\text{ms}$ | Concurrency Load Test (`ADR-001`) |
| **Maintainability** | `NFR-MAINT-001`| Cross-Cutting | 100% external adapters behind interfaces | Dependency Boundary Analysis (`ADR-001`) |
| **Maintainability** | `NFR-MAINT-002`| Cross-Cutting | 0 type errors; cyclomatic complexity $\le 10$ | Static Type & Lint Pipeline (`ADR-001`) |
| **Maintainability** | `NFR-MAINT-003`| Direct Feature | 100% public endpoints with OpenAPI schema | OpenAPI Schema Validator |
| **Resource** | `NFR-RES-001` | Cross-Cutting | Idle $\le 1.2\text{GB}$; Peak $\le 3.5\text{GB}$ on 8GB host | PerfMon / Process Tracker |
| **Resource** | `NFR-RES-002` | Cross-Cutting | 100% CPU operational; 0 GPU requirements | Headless CPU Test Run |
| **Resource** | `NFR-RES-003` | Cross-Cutting | Disk footprint $\le 2.0\text{GB}$ | Workspace Disk Audit |
| **Availability** | `NFR-AVAIL-001`| Cross-Cutting | 100% tickets queued when AI offline *(subject to `NFR-SEC-004` Option A/KRL gates)* | AI Offline & WORM Boundary Fault Tests |
| **Availability** | `NFR-AVAIL-002`| Direct Feature | Cold startup (`startup_coord_lock`) + sync WORM/KRL/spool reconciliation to **`READY`** $\le 5.0\text{s}$; `TTL=0ms` local `system_runtime_state` + fail-closed `system_emergency_lockout.json` (`ENOENT`-only safe absent; corrupt/unreadable/stale `503 NOT_READY`) & worker propagation $\le 100\text{ms}$ | Analytical Sentinel/Readiness Suite; Live Multi-Worker Probe *(Runtime DEFERRED)* |
| **Accessibility** | `NFR-ACC-001` | Direct Feature | WCAG 2.1 AA (contrast $\ge 4.5:1$, full keyboard) | Accessibility Audit (`>= 90`) |
| **Testability** | `NFR-TEST-001` | Cross-Cutting | Line coverage $\ge 85\%$; RAG modules $\ge 95\%$ | CI Coverage Report (`ADR-001`) |
| **Testability** | `NFR-TEST-002` | Cross-Cutting | Mock unit test suite runtime $\le 45\text{s}$ ($\le 60\text{s}$ cap) | Local Isolated Test Runner |
