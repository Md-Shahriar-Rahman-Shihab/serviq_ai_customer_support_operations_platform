# SERVIQ: AI Support Operations Platform
## Document 01: Functional Requirements Specification (FRS)

**Document Identifier:** SERVIQ-DOC-01-FRS  
**Version:** 1.5.0-REMEDIATED  
**Status:** Remediated for Phase 00.15 Targeted Surgical Remediation (`FR-ADM-002` Corrupt/Unreadable/Stale Emergency Sentinel Fail-Closed `503` & `Profile B` `WAL_tip == DB_tip`; Phase 01 LOCKED)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (Principal Architect, Business Analyst, QA Architect)

---

### 1. Requirements Framework & Taxonomy

Every functional requirement within Serviq is assigned a deterministic identifier following the convention:
`FR-[DOMAIN]-[NUMBER]`
- **DOMAIN:**
  - `AUTH`: Authentication & Authorization
  - `KBM`: Knowledge Base Management
  - `ING`: Document Ingestion & Processing
  - `RET`: Hybrid Retrieval
  - `CTX`: Context Assembly
  - `GEN`: Answer Generation
  - `CIT`: Citation Validation
  - `ABS`: Abstention & Uncertainty Handling
  - `TCK`: Ticket Management
  - `HITL`: Human-in-the-Loop Approval Workflows
  - `CONV`: Conversation Management
  - `EVAL`: Evaluation Framework
  - `OBS`: Observability & Audit Logging
  - `ADM`: System Administration
- **Priority:** MoSCoW Standard (Must Have [M], Should Have [S], Could Have [C], Won't Have this Phase [W])
- **Verification Method:** Unit Test [UT], Integration Test [IT], Evaluation Benchmark [EB], End-to-End Test [E2E], Manual Inspection [MI]

---

### 2. Authentication & Authorization (AUTH)

#### FR-AUTH-001: Secure User Authentication
- **Title:** Role-Based Credential Authentication
- **Description:** The system must provide secure user authentication supporting password-based or token-based authentication with salted hash verification.
- **Persona:** Support Agent, Support Manager, Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a registered user with valid credentials, *when* authenticating via the login interface or API, *then* the system issues a cryptographically signed session token (TTL <= 8 hours).
  2. *Given* invalid credentials (incorrect password, non-existent user), *when* authenticating, *then* the system returns HTTP 401 Unauthorized with a generic error message preventing user enumeration.
  3. *Given* 5 consecutive failed login attempts within 5 minutes for an account, *then* the account is temporarily locked for 15 minutes.
- **Verification Method:** [IT], [E2E]

#### FR-AUTH-002: Role-Based Access Control (RBAC)
- **Title:** Granular Role & Permission Enforcement
- **Description:** The system must enforce strict role-based access control across four defined roles: `Admin`, `Support_Manager`, `Support_Agent`, and `Customer_API`.
- **Persona:** All Personas
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a user with role `Support_Agent`, *when* attempting to access Admin endpoints (e.g., document deletion, system config), *then* the system rejects the request with HTTP 403 Forbidden.
  2. *Given* a user with role `Support_Agent`, *when* accessing tickets and draft generation endpoints, *then* access is granted.
  3. *Given* a user with role `Admin`, *when* performing any knowledge base, user management, or evaluation execution, *then* access is granted.
- **Verification Method:** [UT], [IT]

---

### 3. Knowledge Base Management (KBM)

#### FR-KBM-001: Knowledge Base Collection Management
- **Title:** Isolated Knowledge Collections
- **Description:** The platform must allow administrators to create, update, list, and soft-delete distinct Knowledge Base collections (e.g., "Product Documentation", "Billing Policies", "Internal SLAs") to isolate retrieval contexts.
- **Persona:** Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an administrator, *when* creating a knowledge collection with a unique name, description, and metadata tags, *then* the collection is persisted and assigned a unique UUID.
  2. *Given* a collection containing documents, *when* an admin deletes the collection, *then* all associated documents and index chunks are marked as deleted and excluded from subsequent retrieval queries within 500ms.
- **Verification Method:** [IT], [E2E]

#### FR-KBM-002: Document Versioning & Metadata Tracking
- **Title:** Document Metadata and Version History
- **Description:** Every document ingested into a collection must maintain strict metadata tracking: document ID, version number, MIME type, file size, SHA-256 hash, upload timestamp, and uploader ID.
- **Persona:** Administrator, Support Manager
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an uploaded document identical in SHA-256 hash to an existing active document in the collection, *when* ingestion is triggered, *then* the system identifies the duplicate and prevents redundant re-indexing unless explicitly flagged as force-reindex.
  2. *Given* a revised document upload with the same document key but modified content, *then* the system increments the version number and deprecates the prior version chunks.
- **Verification Method:** [UT], [IT]

---

### 4. Document Ingestion & Processing (ING)

#### FR-ING-001: Multi-Format Document Parsing
- **Title:** Deterministic Text Extraction from Common Formats
- **Description:** The system must extract clean, normalized plain text from Markdown (.md), Plain Text (.txt), and PDF (.pdf) documents without data loss of core text.
- **Persona:** Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a valid Markdown, TXT, or PDF document (<15MB), *when* parsed by the ingestion pipeline, *then* the system outputs UTF-8 normalized text stripping unsupported binary artifacts.
  2. *Given* a malformed, password-protected, or corrupted file, *when* parsed, *then* the pipeline raises a structured ingestion error, logs the root cause, and leaves the existing knowledge base uncorrupted.
- **Verification Method:** [UT], [IT]

#### FR-ING-002: Semantic-Aware Chunking Strategy
- **Title:** Configurable Chunking with Overlap & Header Retention
- **Description:** The system must partition extracted document text into discrete chunks with configurable chunk size (target: 300-600 tokens) and overlap (target: 50-100 tokens), preserving section hierarchy and paragraph boundaries.
- **Persona:** Administrator, AI/ML Engineer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a structured Markdown or PDF document, *when* chunked, *then* no chunk exceeds the maximum token length limit ($L_{max} \le 600$ tokens).
  2. *Given* any consecutive chunks $C_i$ and $C_{i+1}$, *then* the text overlap between them is bounded between 50 and 100 tokens.
  3. Every chunk must retain metadata referencing its parent `document_id`, `version`, `chunk_index`, and character start/end offsets (`char_start`, `char_end`) within the source text.
- **Verification Method:** [UT], [IT]

#### FR-ING-003: Dual Index Generation (Dense + Sparse)
- **Title:** Ingestion Indexing into Vector and Lexical Stores
- **Description:** During ingestion, each chunk must be processed into both a dense vector embedding and a sparse lexical token representation (BM25 format), stored in synchronized indices.
- **Persona:** AI/ML Engineer, Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* $N$ valid chunks, *when* indexed, *then* exactly $N$ dense vectors and $N$ lexical records are persisted with matching chunk UUIDs.
  2. *Given* a failure during either dense or sparse indexing, *then* the transaction rolls back or marks the chunk in an `indexing_error` state to prevent asymmetric index state.
- **Verification Method:** [IT]

---

### 5. Hybrid Retrieval (RET)

#### FR-RET-001: Parallel Dense & Sparse Search Execution
- **Title:** Multi-Modal Hybrid Query Retrieval
- **Description:** For any incoming support query, the system must execute dense semantic retrieval (cosine similarity) and sparse lexical retrieval (BM25 keyword matching) in parallel against the active knowledge base.
- **Persona:** AI/ML Engineer, Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a user query, *when* hybrid retrieval is invoked, *then* dense search returns the top-$K_d$ chunks (default: $K_d = 10$) and sparse search returns top-$K_s$ chunks (default: $K_s = 10$).
  2. *Given* an exact error code or technical acronym (e.g., `ERR_AUTH_TIMEOUT_504`), *then* the sparse BM25 retriever successfully surfaces the chunk containing that exact token even if the semantic embedding distance is moderate.
- **Verification Method:** [UT], [IT]

#### FR-RET-002: Reciprocal Rank Fusion (RRF) & Reranking
- **Title:** Rank Fusion Scoring
- **Description:** The system must merge candidates from dense and sparse retrieval using Reciprocal Rank Fusion ($RRF\_Score(d) = \sum \frac{1}{k + rank(d)}$ where $k=60$) to generate a unified, deduplicated candidate list.
- **Persona:** AI/ML Engineer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* disjoint or overlapping candidate sets from dense and sparse retrieval, *when* RRF is applied, *then* the resulting ranked list contains unique chunk IDs sorted in descending order of fused score.
  2. *Given* a chunk ranked #1 in both dense and sparse results, *then* its fused RRF score is strictly higher than any chunk appearing in only one list at a lower rank.
- **Verification Method:** [UT]

#### FR-RET-003: Minimum Relevance Threshold Filtering
- **Title:** Low-Relevance Chunk Pruning
- **Description:** Chunks falling below a configurable minimum relevance score threshold must be pruned from the context candidate set before prompt assembly.
- **Persona:** AI/ML Engineer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a query with zero semantic or lexical overlap with the knowledge base, *when* filtered, *then* the candidate list evaluates to empty ($K=0$).
  2. *Given* an empty candidate set, *then* the system immediately bypasses LLM generation and routes to Abstention handling (FR-ABS-001).
- **Verification Method:** [UT], [IT]

---

### 6. Context Assembly (CTX)

#### FR-CTX-001: Structured Context Window Packing
- **Title:** Token-Budgeted Grounded Context Construction
- **Description:** The context assembly engine must pack top-$K$ reranked chunks into the prompt context window while respecting a strict token budget (target: $\le 2000$ context tokens) and formatting each chunk with clear boundary delimiters and unique citation identifiers.
- **Persona:** AI/ML Engineer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* candidate chunks, *when* assembled, *then* total prompt token count does not exceed the predefined context budget.
  2. Each chunk must be enclosed in canonical XML context delimiters: `<CHUNK id="CHUNK_UUID" doc="DOC_TITLE" ver="DOC_VER"> ... chunk text ... </CHUNK>` (inside `<retrieved_context>` per `NFR-SEC-003`).
  3. No chunk may be truncated mid-sentence unless explicitly flagged due to an individual oversized chunk.
- **Verification Method:** [UT]

#### FR-CTX-002: Context Deduplication & Source Attribution
- **Title:** Chunk Redundancy Elimination
- **Description:** If two retrieved chunks contain duplicate or near-identical text (>90% character n-gram overlap), the assembly engine must retain only the higher-ranked chunk to maximize context diversity.
- **Persona:** AI/ML Engineer
- **Priority:** Should Have [S]
- **Acceptance Criteria:**
  1. *Given* two chunks with $\ge 90\%$ text similarity, *when* context is assembled, *then* only the chunk with superior RRF rank is included.
- **Verification Method:** [UT]

---

### 7. Answer Generation (GEN)

#### FR-GEN-001: Grounded Response Generation
- **Title:** Evidence-Constrained LLM Generation
- **Description:** The system must invoke the generation model with strict system instructions requiring that every factual statement be derived strictly from the provided chunks, prohibiting external knowledge speculation.
- **Persona:** Support Agent, Customer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* the structured prompt, *when* generation executes, *then* the model outputs a coherent response written in professional customer support tone.
  2. The output must format claims with canonical inline citation tokens corresponding to provided chunk UUIDs: `[CIT:CHUNK_UUID]` *(rendered by UI clients as human-readable reference badges while preserving underlying UUID integrity)*.
- **Verification Method:** [IT], [EB]

#### FR-GEN-002: Structured Generation Output Schema
- **Title:** Machine-Readable Generation Envelope
- **Description:** The generation engine must produce or parse the response into a structured JSON envelope containing: `response_text`, `claimed_citations` (list of chunk IDs cited), `confidence_assessment`, and `abstention_flag`.
- **Persona:** AI/ML Engineer, Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an LLM completion, *when* processed by the generation pipeline, *then* the resulting object conforms to the defined JSON schema.
  2. If the raw completion fails schema parsing, *then* the system applies a defensive repair parser or routes the ticket to manual human handling with an error log.
- **Verification Method:** [UT], [IT]

---

### 8. Citation Validation (CIT)

#### FR-CIT-001: Citation Integrity & Location Accuracy Check
- **Title:** Deterministic Reference & Span Integrity Verification
- **Description:** The system must deterministically verify two syntactic properties: (1) Citation Integrity: Every canonical citation token `[CIT:CHUNK_UUID]` emitted in the response corresponds to an actual chunk passed in the prompt context of that transaction. (2) Citation Location Accuracy: Character offsets (`char_start`, `char_end`) and document excerpts match the source document text byte-for-byte. *Note: Character offsets prove location and source provenance only; they do not prove semantic factual entailment.*
- **Persona:** AI/ML Engineer, QA Architect
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a generated response citing `[CIT:CHUNK_01]`, *when* `CHUNK_01` was present in the assembled context, *then* citation integrity evaluates to `VALID`.
  2. *Given* a generated response citing a hallucinated ID `[CIT:CHUNK_99]` not in context, *then* citation integrity evaluates to `INVALID` and the response fails verification.
  3. *Given* a cited span with character offsets `char_start` and `char_end`, *when* compared against the source document slice, *then* the excerpt text matches the source text with 100% character identity.
- **Verification Method:** [UT], [IT]

#### FR-CIT-002: Claim-to-Evidence Entailment & Unsupported Claim Detection
- **Title:** Semantic Factual Entailment & Grounding Verification
- **Description:** For each cited factual proposition or claim, the system must perform semantic entailment verification (via Natural Language Inference or calibrated semantic evaluator) to verify that the cited chunk logically entails the claim. The system must also detect any unsupported claims (claims lacking citations or failing entailment).
- **Persona:** AI/ML Engineer, QA Architect
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an extracted claim $c$ and its cited chunk $t$, *when* evaluated for semantic entailment, *then* the system calculates an entailment score ($S_{entail} \in [0.0, 1.0]$).
  2. If $S_{entail} < 0.70$ (threshold), *then* the claim is flagged as `UNSUPPORTED_CLAIM`.
  3. *Given* any claim lacking a citation or flagged as `UNSUPPORTED_CLAIM`, *then* the response fails verification, is blocked from automated approval readiness (`FR-HITL-001`), and triggers the Cite-or-Abstain routing policy requiring human agent review (`MVP enforces 100% HITL gate prior to external dispatch`).
- **Verification Method:** [UT], [EB]

#### FR-CIT-003: Citation Completeness & UI Interactive Mapping
- **Title:** Citation Coverage & Side-by-Side Highlight Serialization
- **Description:** The system must verify Citation Completeness (the ratio of cited factual claims to total factual claims) and produce a structured character-level mapping linking each citation tag in the response to the corresponding snippet, document title, and verified character offsets for interactive UI display.
- **Persona:** Support Agent, AI/ML Engineer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a response with $N$ factual claims, *when* evaluated, *then* citation completeness must meet or exceed target threshold ($R_{cit} \ge 0.95$).
  2. *Given* a validated response, *when* serialized for the Agent Workbench UI, *then* the payload contains an array of `citations` objects with fields: `citation_id`, `chunk_id`, `doc_title`, `doc_version`, `excerpt_text`, `char_start`, and `char_end`.
- **Verification Method:** [UT], [IT], [E2E]

---

### 9. Abstention & Uncertainty Handling (ABS)

#### FR-ABS-001: Deterministic Cite-or-Abstain Triggering
- **Title:** Automatic Response Abstention on Insufficient Evidence
- **Description:** The platform must trigger a formal abstention response under any of the following conditions:
  - (a) Zero chunks retrieved above minimum relevance threshold.
  - (b) Generation model signals insufficient context or emits an abstention token.
  - (c) Citation verification fails (hallucinated chunk ID or unsupported claim).
  - (d) Overall grounding confidence score is below threshold ($\tau_{conf} < 0.75$).
- **Persona:** Support Agent, Customer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a query about a topic absent from the knowledge base (e.g., "How do I install on PlayStation 5?"), *when* processed, *then* the system generates an explicit Abstention Response: "Serviq does not have verified documentation to answer this question. A human support specialist will assist you."
  2. The abstention event must be logged with the specific trigger reason: `NO_RETRIEVAL_MATCH`, `UNSUPPORTED_CITATION`, or `LOW_CONFIDENCE`.
- **Verification Method:** [UT], [IT], [EB]

#### FR-ABS-002: Contradiction & Ambiguity Detection
- **Title:** Conflicting Evidence Handling
- **Description:** If retrieved chunks provide contradictory factual guidance (e.g., Doc A says "Returns within 30 days" and Doc B says "Returns within 14 days"), the system must identify the discrepancy and abstain rather than arbitrarily choosing one.
- **Persona:** AI/ML Engineer, Support Agent
- **Priority:** Should Have [S]
- **Acceptance Criteria:**
  1. *Given* a context containing contradictory instructions flagged by cross-chunk consistency checks, *then* the system flags `CONTEXT_CONTRADICTION`, routes to Abstention status (`AWAITING_AGENT_REVIEW`), and presents both conflicting snippets to the human agent.
- **Verification Method:** [EB]

---

### 10. Ticket Management (TCK)

#### FR-TCK-001: Ticket Ingestion & Lifecycle Management (Canonical State Machine — P2 Reconciled)
- **Title:** Support Ticket Creation and Deterministic State Transitions
- **Description:** The system must manage support tickets strictly through the **canonical eight-state lifecycle**: `NEW`, `ANALYZING`, `AWAITING_AGENT_REVIEW`, `AGENT_APPROVED`, `DISPATCHED`, `RESOLVED`, `CLOSED`, and `ESCALATED`. *(Agent review locking uses lease fields `locked_by_agent_id` and `lock_expires_at` on `AWAITING_AGENT_REVIEW` rather than a separate mutually exclusive state; if Owner Decision `OD-01` Option B is ever authorized in Phase 01, any `INGESTED_UNCOMMITTED` queue state must be restricted strictly to pre-admission WORM outage buffers.)*
  | From State | Trigger / Action | Authorized Actor | Precondition | Next State | Mandatory Audit Event |
  | :--- | :--- | :--- | :--- | :--- | :--- |
  | *(Ingress)* | Submit Ticket | `Customer_API` | Checkpoint breaker NOT paused (`HTTP 503` otherwise); idempotent key valid | `NEW` | `TICKET_CREATED` |
  | `NEW` | Start RAG Pipeline | `System` | Pipeline available (`NFR-AVAIL-001` skips to `AWAITING_AGENT_REVIEW` if offline) | `ANALYZING` | `PIPELINE_STARTED` |
  | `ANALYZING` | Draft Verified / Abstained / P1 Escalate | `System` | Hybrid RAG & verifier finished (or P1 critical auto-flag -> `ESCALATED`) | `AWAITING_AGENT_REVIEW` *(or `ESCALATED`)* | `DRAFT_GENERATED` / `ABSTAINED` |
  | `AWAITING_AGENT_REVIEW` | Approve Draft (As-Is or Edited) | `Support_Agent`, `Support_Manager` | Valid agent lock or unlocked; draft non-empty | `AGENT_APPROVED` | `DRAFT_APPROVED` |
  | `AWAITING_AGENT_REVIEW` | Escalate to Tier-2 / Eng | `Support_Agent`, `Support_Manager` | Escalation target & reason provided | `ESCALATED` | `TICKET_ESCALATED` |
  | `AGENT_APPROVED` | Send Reply to Customer | `System` (HITL Gate) | Outbound dispatch succeeds; external WORM window `< 60m` & `< 500` | `DISPATCHED` | `RESPONSE_DISPATCHED` |
  | `DISPATCHED` / `ESCALATED` | Mark Issue Solved | `Support_Agent`, `Support_Manager`, `Customer_API` | Resolution confirmation recorded | `RESOLVED` | `TICKET_RESOLVED` |
  | `RESOLVED` | Archive / Close Ticket | `System`, `Support_Manager` | Closure criteria or retention window met | `CLOSED` | `TICKET_CLOSED` |
- **Persona:** Customer, Support Agent, Support Manager
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a valid ticket payload (customer ID, subject, message body, priority), *when* submitted via API or UI while checkpoint state is healthy, *then* a new ticket record is created with status `NEW`. *(During `WRITE_PAUSED_DEGRADED` WORM outage, new mutations reject with HTTP 503 under `NFR-SEC-004` default Option A).*
  2. State transitions must follow the canonical transition table above; invalid transitions (e.g., `NEW` $\rightarrow$ `RESOLVED` or `NEW` $\rightarrow$ `DISPATCHED` bypassing HITL review) must be rejected with HTTP 400 Bad Request.
- **Verification Method:** [UT], [IT]

#### FR-TCK-002: Ticket Prioritization & Categorization
- **Title:** Automated Triage Tagging
- **Description:** The system must infer ticket category (e.g., `Billing`, `Technical`, `Account`, `Product_Inquiry`) and urgency level (`P1-Critical`, `P2-High`, `P3-Normal`, `P4-Low`) based on query content.
- **Persona:** Support Manager, Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an ingested ticket, *when* triaged, *then* category and urgency tags are populated in ticket metadata within 1000ms.
  2. Tickets containing severe keywords (e.g., "data leak", "outage", "legal") must be assigned urgency `P1-Critical` and flagged for immediate escalation.
- **Verification Method:** [UT], [IT]

---

### 11. Human-in-the-Loop Approval Workflows (HITL)

#### FR-HITL-001: Agent Workbench Review Queue
- **Title:** Prioritized Agent Review Queue
- **Description:** The platform must provide support agents with a real-time list of tickets awaiting review, sorted by urgency and creation timestamp.
- **Persona:** Support Agent, Support Manager
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an authenticated agent, *when* opening the workbench queue, *then* the system displays tickets in status `AWAITING_AGENT_REVIEW` with priority indicators, customer wait time, and AI confidence badges.
  2. When an agent opens a ticket in `AWAITING_AGENT_REVIEW`, a concurrency lock metadata lease (`locked_by_agent_id`, `lock_expires_at`, 5-minute TTL) is acquired to prevent concurrent conflicting edits by other agents without altering the ticket's canonical lifecycle state.
- **Verification Method:** [IT], [E2E]

#### FR-HITL-002: Side-by-Side Evidence Inspection UI
- **Title:** Interactive Evidence Inspector with Chunk Highlighting
- **Description:** The Agent Workbench must render the ticket query, AI draft response, and side-by-side source evidence pane. Clicking or hovering over any canonical citation token `[CIT:CHUNK_UUID]` (rendered visually as a numbered badge) in the draft must highlight the exact source chunk and document excerpt in the evidence pane.
- **Persona:** Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a ticket with verified citations, *when* the agent hovers on `[CIT:CHUNK_UUID]`, *then* the UI scrolls to and visually highlights the matching snippet in the source pane within $\le 50\text{ms}$ client DOM render target ($\le 100\text{ms}$ E2E hard ceiling including excerpt fetch, aligned with `NFR-PERF-003`).
  2. The UI must display an explicit Grounding Score indicator (e.g., "Grounding Score: 96% — All 3 claims verified").
- **Verification Method:** [E2E], [MI]

#### FR-HITL-003: Draft Modification, Approval, and Rejection
- **Title:** Agent Decision Actions
- **Description:** The agent must have the capability to: (a) Approve draft without changes, (b) Edit draft text and approve, (c) Reject draft and compose manual response, or (d) Escalate ticket to specialized Tier-2 team.
- **Persona:** Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an edited draft, *when* the agent clicks "Approve & Send", *then* the modified text is dispatched to the customer, ticket status transitions to `DISPATCHED`, and a diff between AI draft and final text is recorded in the audit log.
  2. *Given* a rejected draft, *when* the agent inputs a reason (e.g., "Irrelevant context", "Tone inappropriate"), *then* the reason is persisted for evaluation feedback.
- **Verification Method:** [IT], [E2E]

---

### 12. Conversation Management (CONV)

#### FR-CONV-001: Multi-Turn Thread History Maintenance
- **Title:** Contextual Multi-Turn Conversation Threading
- **Description:** The system must maintain conversation state across multiple customer turns within a ticket, preserving message sequence, timestamps, and sender roles (`Customer`, `AI_Assistant`, `Agent`).
- **Persona:** Customer, Support Agent
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a customer reply to an existing ticket, *when* processed by the RAG pipeline, *then* the retrieval query is contextualized with the prior conversation turns (up to 5 recent turns) to resolve anaphora/pronouns (e.g., "It doesn't work" $\rightarrow$ "Export button in billing settings does not work").
- **Verification Method:** [UT], [IT]

#### FR-CONV-002: Session Concurrency & Idempotency
- **Title:** Idempotent Ticket Interaction
- **Description:** Duplicate webhook submissions or rapid repeated customer clicks must not generate duplicate draft generations or duplicate responses.
- **Persona:** Customer, AI Ops
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* two identical ticket submission payloads with the same `idempotency_key` received within 10 seconds, *then* the system processes the request exactly once and returns the existing ticket record for the second request.
- **Verification Method:** [UT], [IT]

---

### 13. Evaluation Framework (EVAL)

#### FR-EVAL-001: Automated Golden Dataset Benchmark Execution
- **Title:** Automated RAG Pipeline Evaluation Test Runner
- **Description:** The system must include an evaluation runner that executes a golden test dataset ($N \ge 30$ curated query-context-ground_truth tuples) and computes quantitative quality metrics without human intervention.
- **Persona:** AI/ML Engineer, QA Architect
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an evaluation dataset JSON file, *when* the evaluation runner is executed via CLI or script, *then* it runs all test cases and outputs a structured JSON/Markdown evaluation report containing metric scores.
  2. The offline Tier 1 smoke evaluation runner ($N=30$) must execute fully on an 8GB RAM Windows environment without local GPU within $\le 45\text{s}$ target ($\le 60\text{s}$ CI hard timeout, aligned with `NFR-TEST-002`).
- **Verification Method:** [EB], [IT]

#### FR-EVAL-002: Core Metric Calculation
- **Title:** Mathematical Calculation of RAG Quality Metrics
- **Description:** The evaluation suite must compute:
  - **Retrieval:** Hit@k, Mean Reciprocal Rank (MRR@k).
  - **Generation:** Context Faithfulness score, Hallucination rate.
  - **Citation:** Citation Precision (% of citations valid and supportive), Citation Recall.
  - **Abstention:** Abstention Accuracy on unanswerable negative test cases.
- **Persona:** AI/ML Engineer, QA Architect
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* benchmark execution outputs, *when* metrics are calculated, *then* every metric produces a deterministic numerical value in $[0.0, 1.0]$ with no undefined or NaN values.
- **Verification Method:** [UT], [EB]

---

### 14. Observability & Audit Logging (OBS)

#### FR-OBS-001: Structured Pipeline Trace Logging
- **Title:** JSON Structured Event Logging for Every Pipeline Stage
- **Description:** Every step in the request lifecycle (Query Ingestion, Dense Retrieval, Sparse Retrieval, Fusion, Prompt Assembly, LLM Call, Citation Verification, Agent Action) must emit a structured JSON log entry with a shared `correlation_id`.
- **Persona:** AI Ops, System Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* a ticket processed through the platform, *when* logs are inspected for its `correlation_id`, *then* complete timestamps, execution durations (ms), token counts, chunk IDs retrieved, and decision outcomes are present.
- **Verification Method:** [UT], [IT]

#### FR-OBS-002: Agent Action & Override Auditing
- **Title:** Immutable Audit Trail for Human Overrides
- **Description:** All human agent interactions—approvals, edits, rejections, escalations—and lifecycle/erasure events must be recorded in an append-only, HMAC-chained audit trail (`NFR-SEC-004`). Sensitive text fields (original AI draft, modified final message, word-level diff, Levenshtein edit distance) MUST be stored inside the `PS-DEK`-encrypted `payload_ciphertext` bound with structured JCS `AAD` (`record_type="AUDIT_LOG"`, `record_id=str(seq)`, `org_id`, `subject_uuid`, `key_version`, `creation_epoch_utc` `.ffffffZ` per `NFR-SEC-002`) whose cryptographic commitment (`ciphertext_sha256`, `ciphertext_len`, `enc_iv`, `enc_tag`, `aad_sha256`) enters `Payload_i` per the normative 3-case field-encoding specification in `NFR-SEC-004` (including `DATA_ERASURE_RECORD` preserving `key_id=<revoked_psdek>` and `ticket_id=null` under `enc_alg="NONE"`, and system `NONE` events also enforcing `ticket_id=null`), enabling post-erasure ciphertext & hash-chain verification without retaining plaintext PII (`NFR-SEC-002`).
- **Persona:** Support Manager, Compliance Officer
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* an agent editing an AI draft, *when* submitted, *then* an audit record is persisted whose `PS-DEK`-encrypted `payload_ciphertext` encapsulates Levenshtein edit distance and word-level diff between draft and final message, bound into `state_hash` ($H_i$) via `ciphertext_sha256` and `Payload_i`.
- **Verification Method:** [IT]

---

### 15. System Administration (ADM)

#### FR-ADM-001: Configuration & Threshold Management
- **Title:** Dynamic Parameter Configuration
- **Description:** Administrators must be able to view and configure platform operational parameters (e.g., Top-$K$, RRF weights, minimum confidence threshold $\tau_{conf}$, citation verification strictness) via configuration file or environment variables without code modification.
- **Persona:** Administrator
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* updated configuration parameters in the environment/config, *when* the service initializes, *then* the system adopts the new parameters immediately and logs the active configuration values.
- **Verification Method:** [UT], [IT]

#### FR-ADM-002: System Health & Diagnostic Endpoints (Reconciled with `NFR-SEC-004`, `NFR-AVAIL-002`, & `IA-00.14`)
- **Title:** Liveness (`/health/live`) and `TTL=0ms` Shared-State Security-Gated Readiness (`/health/ready`) Probes
- **Description:** The system must expose distinct `/health/live` and `/health/ready` endpoints. `/health/live` reports lightweight process liveness (`ALIVE`) independently of dependency health. `/health/ready` enforces the canonical readiness status **`READY`** (`HTTP 200`) vs **`NOT_READY`** (`HTTP 503`):
  1. **Cold Startup & Node-Wide Coordinator (`startup_coord_lock`):** Cold startup / multi-worker simultaneous restart serializes on `startup_coord_lock`, runs synchronous external WORM anchor reconciliation, ordered WAL-ahead replay, `first_unanchored_utc`/`max_seen_utc` trusted-clock validation, contiguous external KRL/Tombstone replay, KRL/spool `DATA_ERASURE_RECORD` projection, Step 0 capacity counter `(S_spooled, R_4b, R_4a)` reconciliation, and clears any `system_emergency_lockout.json` sentinel (`<= 5.0s` target under `NFR-AVAIL-002`) before publishing `boot_generation_id` and `NORMAL` into **`system_runtime_state`**. Single-worker restarts joining an already-`READY` node require active `boot_generation_id`, zero security lockouts, **confirmed `ENOENT`** on `system_emergency_lockout.json`, and (`Profile B`) `WAL_tip == DB_tip`; any anomaly forces exclusive `startup_coord_lock` (`RECOVERY_RECONCILING`).
  2. **Synchronous `TTL=0ms` Shared-State Check + Fail-Closed Host Emergency Sentinel (`CON-08` / `CON-02` Compliant):** `/health/ready` caches **only** heavy cold-boot remote WORM/KRL reconciliation and synchronously reads local shared `system_runtime_state` (`ADR-002`) PLUS the **host-wide shared emergency lockout sentinel (`system_emergency_lockout.json` under shared runtime ACLs)** with **`MAX_READINESS_CACHE_TTL_MS = 0` (`zero stale RAM TTL`)**. **`ENOENT` is the ONLY safe absent signal**; any active valid sentinel (`<LOCKOUT_CODE>`), corrupt/malformed/truncated sentinel (`EMERGENCY_SENTINEL_CORRUPT`), unreadable/permission-denied sentinel (`EMERGENCY_SENTINEL_UNREADABLE`), stale-generation sentinel (`STALE_EMERGENCY_SENTINEL_PRESENT`), or `ADR-002` lock-contention (`READINESS_STATE_UNAVAILABLE`) MUST immediately fail closed **`HTTP 503 NOT_READY`**.
- **Persona:** Administrator, AI Ops
- **Priority:** Must Have [M]
- **Acceptance Criteria:**
  1. *Given* active healthy `boot_generation_id` in shared `system_runtime_state` (`NORMAL` or `WARNING`, `security_lockout_code = null`, `tombstone_sync_incomplete = false`), confirmed **`ENOENT`** on `system_emergency_lockout.json`, synced `krl_generation_token`, `WAL_tip == DB_tip` (if Profile B), and responsive local DB/WAL/indices, *when* querying `/health/ready` on any worker, *then* that worker reads shared state with `TTL=0ms` and returns `HTTP 200 OK` with `{"status": "READY"}` within `<= 100ms`, while `/health/live` returns `HTTP 200 OK` with `{"status": "ALIVE"}`.
  2. *Given* unresolved boot reconciliation (`RECOVERY_RECONCILING`, `EXTERNAL_STORE_UNAVAILABLE_STARTUP`), any security lockout (`SECURITY_LOCKOUT_HISTORY_REGRESSION`, `HASH_CONFLICT`, `KRL_UNAVAILABLE`, `KRL_GAP`, `KRL_DUPLICATE_SEQ`, `KRL_INTEGRITY`, `KRL_ROLLBACK`, `KRL_AUDIT_MISMATCH`, `WORM_MANIFEST_CORRUPT`, `METADATA_CORRUPTION`, `CLOCK_ROLLBACK`, `GENESIS_CLOCK_INVALID`, `WAL_CORRUPTION`, `WAL_CONFLICT`, `WAL_SEQUENCE_GAP`, `IDEMPOTENCY_CONFLICT`, `SEQ_COLLISION`), audit breaker halt (`WRITE_PAUSED_DEGRADED`, `WAL_UNAVAILABLE_HALTED`, `WAL_CAPACITY_EXHAUSTED`), unreachable DB/knowledge index, ANY non-`ENOENT` emergency sentinel state (`active`, `EMERGENCY_SENTINEL_CORRUPT`, `EMERGENCY_SENTINEL_UNREADABLE`, `STALE_EMERGENCY_SENTINEL_PRESENT`), OR `ADR-002` lock contention (`READINESS_STATE_UNAVAILABLE`), *then* `/health/ready` across **all** workers MUST fail closed immediately with `HTTP 503 Service Unavailable` and `{"status": "NOT_READY", "reason": "<STATE_OR_LOCKOUT_CODE>"}`.
- **Verification Method:** [IT] *(Multi-worker & lock-contention latency `UNVERIFIED — RUNTIME DEFERRED` under Governance HOLD)*.

---

### 16. Functional Requirements Summary Matrix

| Domain | Must Have (M) | Should Have (S) | Could Have (C) | Total Reqs |
| :--- | :---: | :---: | :---: | :---: |
| **Authentication & RBAC (AUTH)** | 2 | 0 | 0 | 2 |
| **Knowledge Base Management (KBM)** | 2 | 0 | 0 | 2 |
| **Document Ingestion (ING)** | 3 | 0 | 0 | 3 |
| **Hybrid Retrieval (RET)** | 3 | 0 | 0 | 3 |
| **Context Assembly (CTX)** | 1 | 1 | 0 | 2 |
| **Answer Generation (GEN)** | 2 | 0 | 0 | 2 |
| **Citation Validation (CIT)** | 3 | 0 | 0 | 3 |
| **Abstention Handling (ABS)** | 1 | 1 | 0 | 2 |
| **Ticket Management (TCK)** | 2 | 0 | 0 | 2 |
| **Human-in-the-Loop (HITL)** | 3 | 0 | 0 | 3 |
| **Conversation Management (CONV)** | 2 | 0 | 0 | 2 |
| **Evaluation Framework (EVAL)** | 2 | 0 | 0 | 2 |
| **Observability & Logging (OBS)** | 2 | 0 | 0 | 2 |
| **System Administration (ADM)** | 2 | 0 | 0 | 2 |
| **Total** | **30** | **2** | **0** | **32** |
