# SERVIQ

> **Grounded, Auditable AI Support Operations Platform with Human-in-the-Loop Governance**

[![Development Stage: Pre-Implementation](https://img.shields.io/badge/Stage-Pre--Implementation-blue)](#18-project-roadmap)
[![Current Phase: Phase 00.15 Remediated](https://img.shields.io/badge/Phase-00.15%20Surgical%20Remediation%20(HOLD)-yellow)](#18-project-roadmap)
[![Hardware Constraint: 8GB RAM CPU-only](https://img.shields.io/badge/Constraint-8GB%20RAM%20%7C%20No%20GPU-orange)](#17-resource-constraints-8gb-ram-cpu-only-host)
[![License: TBD](https://img.shields.io/badge/License-TBD-lightgrey)](#28-license)

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Problem Statement](#2-problem-statement)
- [3. Proposed Solution](#3-proposed-solution)
- [4. Six Core Engineering Capabilities](#4-six-core-engineering-capabilities)
- [5. Key Engineering Differentiators](#5-key-engineering-differentiators)
- [6. Product Features](#6-product-features)
- [7. System Workflow](#7-system-workflow)
- [8. High-Level Architecture Overview](#8-high-level-architecture-overview)
- [9. Technology Stack (Pre-Implementation Status)](#9-technology-stack-pre-implementation-status)
- [10. Project Architecture Diagram](#10-project-architecture-diagram)
- [11. Core RAG Pipeline Explanation](#11-core-rag-pipeline-explanation)
- [12. Citation Verification Methodology](#12-citation-verification-methodology)
- [13. Cite-or-Abstain Protocol](#13-cite-or-abstain-protocol)
- [14. Human-in-the-Loop (HITL) Approval Workflow](#14-human-in-the-loop-hitl-approval-workflow)
- [15. Evaluation Methodology & Target Metrics](#15-evaluation-methodology--target-metrics)
- [16. Security Considerations & Key Management Architecture](#16-security-considerations--key-management-architecture)
- [17. Resource Constraints (8GB RAM, CPU-Only Host)](#17-resource-constraints-8gb-ram-cpu-only-host)
- [18. Project Roadmap](#18-project-roadmap)
- [19. Repository Structure](#19-repository-structure)
- [20. Documentation Index](#20-documentation-index)
- [21. Development Setup](#21-development-setup)
- [22. Testing Strategy](#22-testing-strategy)
- [23. Deployment Strategy](#23-deployment-strategy)
- [24. Known Limitations](#24-known-limitations)
- [25. Future Improvements](#25-future-improvements)
- [26. Permanent Documentation Maintenance Policy](#26-permanent-documentation-maintenance-policy)
- [27. Contribution Guidelines](#27-contribution-guidelines)
- [28. License](#28-license)
- [29. Author & Project Attribution](#29-author--project-attribution)

---

## 1. Project Overview

**Serviq** is a production-oriented AI Customer Support Operations Platform designed to bridge the operational gap between raw generative AI models and enterprise support reliability. 

Rather than deploying an unconstrained conversational chatbot that guesses when uncertain, Serviq operates as an **auditable AI support workbench**. It couples hybrid search retrieval (dense semantic + sparse BM25 lexical) with multi-stage citation verification, deterministic abstention protocols, and integrated human-in-the-loop (HITL) review queues. 

The project is engineered specifically for deployment-readiness under realistic local development constraints: a solo developer operating an **8GB RAM Windows environment with zero dedicated GPU compute**.

---

## 2. Problem Statement

Modern customer support organizations face compounding operational challenges:
- **Repetitive Ticket Volume:** Up to 70% of support queries involve routine Tier-1 inquiries (e.g., configuration steps, policy inquiries, error code diagnostics) requiring manual knowledge-base lookups.
- **Support Agent Burnout:** Agents spend significant time searching through fragmented, multi-version product manuals, driving up handling time and operational costs.
- **The LLM Hallucination Trap:** Generic LLMs and naive RAG wrappers frequently fabricate policies, invent non-existent parameters, or hallucinate document citations, exposing organizations to legal liability and customer churn.
- **Lack of Governance:** Traditional ticketing systems either offer no native generative AI or attempt risky, fully autonomous auto-replies without human supervision or claim-level attribution.

---

## 3. Proposed Solution

Serviq resolves these failures through a **grounded, evidence-constrained support architecture**:
1. Ingests and version-indexes official support documentation into synchronized dense vector and sparse lexical indices.
2. Retrieves relevant documentation chunks using **Reciprocal Rank Fusion (RRF)**.
3. Generates draft responses strictly constrained to retrieved context with bracketed citation markers.
4. Verifies citations through a **multi-stage verification engine** separating syntactic integrity and character-span location from semantic claim entailment.
5. Enforces a deterministic **Cite-or-Abstain** protocol that routes uncertain or ungrounded tickets to human agents.
6. Presents verified drafts side-by-side with source snippets in an **Agent HITL Workbench** for 1-click review, editing, and approval.
7. Logs all transactions with structured telemetry for automated regression evaluation.

---

## 4. Six Core Engineering Capabilities

1. **Hybrid RAG Retrieval:** Parallel execution of dense semantic vector search (cosine similarity) and sparse lexical search (BM25 keyword matching) merged via Reciprocal Rank Fusion ($k=60$).
2. **Citation Verification:** Multi-stage validation checking chunk provenance, byte-for-byte character-offset locations, numerical token invariants, and semantic factual entailment.
3. **Reliable AI Responses (Cite-or-Abstain):** Formal system-level abstention triggers when evidence is missing, conflicting, or below confidence thresholds.
4. **Human-in-the-Loop (HITL) Workflows:** Agent review queue with ticket locking, side-by-side evidence inspection, synchronized yellow text highlighting, and diff-logged edits.
5. **AI Evaluation & Observability:** 15 mathematically defined quality metrics evaluated across Two-Tier datasets ($N=30$ local CI smoke suite and $N=100$ benchmark suite) and six specialized evaluation sub-suites, with structured JSON execution tracing.
6. **Production Deployment Readiness:** Hardware-efficient design strictly adhering to an 8GB RAM host ceiling, zero local GPU requirement, container-ready stateless services, and health probes.

---

## 5. Key Engineering Differentiators

| Capability / Dimension | Basic Chatbot | Traditional Helpdesk | Generic RAG Wrapper | **SERVIQ Platform** |
| :--- | :--- | :--- | :--- | :--- |
| **Retrieval Architecture** | Parametric memory only | Keyword search | Pure vector search | **Hybrid: Dense Semantic + BM25 Lexical + RRF** |
| **Exact Token Matching** | Poor (error codes lost) | Good (raw keyword) | Poor (out-of-vocab issues) | **High (BM25 preserves exact error codes & IDs)** |
| **Citation Granularity** | None or fake links | Document-level link | File-level link (PDF/URL) | **Claim-level chunk span + semantic entailment** |
| **Hallucination Control** | Uncontrolled | N/A (Manual human) | System prompt instruction only | **Deterministic Cite-or-Abstain policy engine** |
| **Human Supervision** | Autonomous / Unchecked | Fully manual | Copy-paste chat box | **Side-by-side evidence inspector with diff audit** |
| **Hardware Footprint** | Cloud API dependent | SaaS hosted | Heavy GPU / Vector cluster | **$\le 3.5\text{ GB}$ peak RAM on 8GB host, CPU-only** |
| **Evaluation Framework** | Subjective spot checks | None | Ad-hoc manual prompts | **Automated 15-metric quantitative test harness** |

---

## 6. Product Features

- **Document Ingestion Engine:** Parses Markdown (`.md`), plain text (`.txt`), and digital PDFs (`.pdf`) up to 15MB, extracting clean text and preserving section boundaries.
- **Semantic Chunking:** Configurable chunking (300–600 tokens) with 50–100 token overlap and document character-offset tracking.
- **Dual Indexing:** Synchronous generation of dense vector embeddings and BM25 inverted lexical indices with atomic rollback on indexing failures.
- **Reciprocal Rank Fusion (RRF):** Blends dense semantic and sparse lexical search results, eliminating single-retriever bias.
- **Evidence-Constrained Generation:** LLM prompt context packaging with strict token budgeting ($\le 2,000$ tokens) and delimiter boundaries.
- **Multi-Stage Citation Verifier:** Separates syntactic chunk validation, character span validation, numerical invariant checks, and semantic NLI entailment.
- **Cite-or-Abstain Logic:** Automated abstention when retrieval yields zero relevant chunks, entailment fails, or confidence is below $\tau_{conf} < 0.75$.
- **Agent Workbench Queue:** Real-time prioritized queue showing customer wait time, urgency levels (P1–P4), and AI grounding badges.
- **Side-by-Side Evidence Viewer:** Interactive citation tags in response drafts that highlight source document text on hover/click.
- **1-Click Review & Diff Auditing:** Approve without edits, modify in-place with Levenshtein diff tracking, or reject with structured failure tags.
- **Multi-Turn Contextual Threading:** Contextual query rewriting over previous conversation turns (up to 5 turns) to resolve pronoun anaphora.
- **Automated Golden Dataset Runner:** Standalone test harness running Tier 1 ($N=30$ local CI smoke, $\le 45\text{s}$ target) and Tier 2 ($N=100$ benchmark) suites to compute Hit@K, MRR, Faithfulness, Citation Precision, and Abstention Accuracy (`docs/05`).
- **Structured JSON Telemetry:** End-to-end trace logging tagged with a shared `correlation_id` across all pipeline stages.

---

## 7. System Workflow

```mermaid
flowchart TD
    Customer([Customer / API Ingestion]) -->|Submits Support Ticket| Triage[Automated Triage & Tagging]
    Triage -->|Ingests Ticket| HybridRet[Hybrid Retrieval: Dense + BM25]
    
    subgraph KnowledgeBase["Knowledge Base & Ingestion"]
        Docs[Raw Documents: MD, TXT, PDF] --> Chunking[Semantic Chunking]
        Chunking --> DualIndex[(Dense Vector Store + Sparse BM25 Index)]
    end
    
    DualIndex <-->|Parallel Query & Search| HybridRet
    HybridRet -->|Reciprocal Rank Fusion| Rerank[RRF Candidate Reranking]
    Rerank -->|Top-K Chunks| CtxPack[Structured Context Window Assembly]
    
    CtxPack -->|Prompt with XML Delimiters| LLMGen[External LLM Generation API]
    LLMGen -->|Draft with Citation Tags| CitVerify[Multi-Stage Citation Verification]
    
    CitVerify -->|Checks Pass: Grounded| AgentQueue[Agent HITL Review Queue]
    CitVerify -->|Checks Fail / Low Confidence| AbstainFlow[Cite-or-Abstain Protocol]
    AbstainFlow -->|Generates Abstention Notice| AgentQueue
    
    AgentQueue -->|Presents Ticket + Side-by-Side Evidence| AgentUI[Agent Workbench UI]
    Agent[Support Agent] -->|Inspects, Edits, or Approves| AgentUI
    AgentUI -->|Dispatches Verified Response| Dispatched([Customer Dispatch])
    AgentUI -->|Records Edit Diffs & Actions| AuditLog[(HMAC Tamper-Evident Audit Log)]
```

---

## 8. High-Level Architecture Overview

Serviq follows Clean Architecture (Hexagonal Architecture) principles:
- **Domain Layer:** Contains core business logic: Ticket state machine, Grounding policy, Citation evaluation rules, and Abstention decision logic. Zero external vendor dependencies.
- **Application Layer:** Orchestrates use cases: Ingestion pipeline, Retrieval coordinator, Prompt assembly, Verification execution, and Agent queue management.
- **Infrastructure Layer (Adapters):** Wraps external services behind abstract interfaces:
  - Vector Store Adapter (Dense retrieval)
  - Lexical Store Adapter (BM25 sparse retrieval)
  - LLM Service Adapter (External generation & NLI inference)
  - Repository Adapter (Relational database & audit logs)
- **Presentation Layer:** REST/OpenAPI endpoints and web-based Agent Workbench frontend.

---

## 9. Technology Stack (Pre-Implementation Status)

In strict adherence to Phase 00 requirements engineering standards, **no final technology selections or dependencies have been installed**. Final selections will be formalized via Architecture Decision Records (**ADR-001 through ADR-007**) in Phase 01 (canonical definitions tracked in [docs/07_constraints_assumptions_unresolved_questions.md](docs/07_constraints_assumptions_unresolved_questions.md)):

| Architectural Component | Candidate Technologies Evaluated in Phase 01 | Selection Status | Governing Criteria |
| :--- | :--- | :---: | :--- |
| **Backend Runtime, JCS & Key Memory** | Python 3.11+ (FastAPI) vs. TypeScript (Fastify/Node.js) vs. Go (plus strict RFC 8785 library & zeroization buffer evaluation) | **UNRESOLVED (`ADR-001` / `UQ-01`)** | Memory footprint on 8GB RAM host, typing safety, RFC 8785 strict compliance, key-cache isolation, RAG library ecosystem. |
| **Storage, Audit DB & Indices** | SQLite (`sqlite-vec` + FTS5) vs. ChromaDB/Qdrant Local + BM25 vs. PostgreSQL (`pgvector`) | **UNRESOLVED (`ADR-002` / `UQ-02`)** | Single-process footprint, $<1.5\text{ GB}$ storage overhead, atomic index/WAL transactions, zero background daemon bloat. |
| **Embedding Generation** | Local CPU model (`all-MiniLM-L6-v2`) vs. External Remote API | **UNRESOLVED (`ADR-003` / `UQ-03`)** | CPU RAM consumption vs. API network latency and privacy boundary. |
| **Citation Verifier** | Rule-based entity/token matcher vs. Small local NLI model vs. Hybrid | **UNRESOLVED (`ADR-004` / `UQ-04`)** | Verification latency ($\le 450\text{ms}$), entailment precision, CPU RAM contention. |
| **Agent UI Framework** | SvelteKit / Vite vs. React 18 / Vite vs. Server-Rendered HTMX | **UNRESOLVED (`ADR-005` / `UQ-05`)** | Client & dev-server memory footprint, TTI $\le 1.5\text{s}$, hover render $\le 50\text{ms}$, WCAG 2.1 AA. |
| **LLM Inference Provider** | Gemini API vs. OpenAI API vs. Anthropic API vs. Groq | **UNRESOLVED (`ADR-006` / `UQ-06`)** | Free-tier vs enterprise DPA/retention terms, rate limits, latency, structured JSON output compliance. |
| **KMS, Key Store, Tombstones & WORM Anchors** | Dual-profile adapter (Cloud KMS + Object Lock WORM for prod; local emulator/ACLs for `$0` solo dev) vs. Self-hosted Vault | **UNRESOLVED (`ADR-007` / `UQ-07`)** | Trust boundary segregation, envelope KWK rotation, `CON-06` `$0` dev constraint, WORM retention lock. |

---

## 10. Project Architecture Diagram

```mermaid
flowchart LR
    subgraph ClientLayer["Presentation & Ingress Layer"]
        AgentBrowser["Support Agent (Browser UI)"]
        CustomerAPI["Customer API / Webhook Ingress"]
    end

    subgraph ServiceLayer["Serviq Core Application Service"]
        API["REST / OpenAPI Controller"]
        AuthModule["RBAC & Session Auth"]
        TicketEngine["Ticket State Machine Engine"]
        RAGCoord["RAG Pipeline Coordinator"]
        Verifier["Citation Verification Engine"]
        PIIFilter["Pre-Flight PII Redactor"]
    end

    subgraph StorageLayer["Local Storage & Index Layer (CPU-Optimized)"]
        RelStore[("Relational Metadata & Audit Store")]
        DenseIdx[("Dense Vector Index")]
        SparseIdx[("Sparse BM25 Inverted Index")]
    end

    subgraph ExternalLayer["External Managed Services"]
        LLMProvider["External LLM Generation API"]
    end

    CustomerAPI --> API
    AgentBrowser --> API
    API --> AuthModule
    API --> TicketEngine
    TicketEngine --> RAGCoord
    RAGCoord --> PIIFilter
    PIIFilter --> LLMProvider
    RAGCoord <--> DenseIdx
    RAGCoord <--> SparseIdx
    LLMProvider --> Verifier
    Verifier --> TicketEngine
    TicketEngine --> RelStore
```

---

## 11. Core RAG Pipeline Explanation

The Retrieval-Augmented Generation pipeline operates through a deterministic 5-stage lifecycle:
1. **Query Pre-Processing & Contextualization:** Incoming queries have whitespace normalized, PII masked, and pronouns resolved using up to 5 preceding turns if part of an existing thread.
2. **Parallel Hybrid Search:** Dense semantic search retrieves top-$K_d=10$ chunks via cosine similarity; sparse lexical search retrieves top-$K_s=10$ chunks via BM25 matching.
3. **Reciprocal Rank Fusion (RRF):** Results are merged using standard RRF:
   $$RRF\_Score(d) = \sum_{m \in \{dense, sparse\}} \frac{1}{60 + rank_m(d)}$$
4. **Relevance Threshold Filtering:** Chunks failing minimum relevance cutoffs are pruned. If zero chunks survive, the pipeline immediately triggers Abstention without calling the LLM.
5. **Prompt Assembly & Constrained Generation:** Surviving chunks are formatted into explicit canonical XML tags (`<CHUNK id="CHUNK_UUID" doc="..." ver="..."> ... </CHUNK>`) inside `<retrieved_context>` within a 2,000 token context window and passed to the LLM with instructions prohibiting speculative generation and requiring `[CIT:CHUNK_UUID]` inline tokens.

---

## 12. Citation Verification Methodology

To prevent subtle hallucinations, Serviq enforces a **5-stage multi-stage citation verification pipeline**:

```mermaid
flowchart TD
    Draft[LLM Generated Draft] --> Stage1[Stage 1: Syntactic Citation Integrity Check]
    Stage1 -->|Are all chunk UUIDs in context?| S1Pass{Pass?}
    S1Pass -- No --> S1Fail[FAIL: Phantom / Hallucinated Chunk Tag]
    S1Pass -- Yes --> Stage2[Stage 2: Deterministic Location & Span Check]
    
    Stage2 -->|Do offsets & excerpts match source byte-for-byte?| S2Pass{Pass?}
    S2Pass -- No --> S2Fail[FAIL: Misaligned Character Span]
    S2Pass -- Yes --> Stage3[Stage 3: Deterministic Invariant Check]
    
    Stage3 -->|Do numbers, dates & error codes match chunk tokens?| S3Pass{Pass?}
    S3Pass -- No --> S3Fail[FAIL: Numerical / Entity Invariant Mismatch]
    S3Pass -- Yes --> Stage4[Stage 4: Semantic Entailment Verification]
    
    Stage4 -->|Does source chunk logically entail the claim?| S4Pass{Pass?}
    S4Pass -- No --> S4Fail[FAIL: Unsupported Claim Entailment]
    S4Pass -- Yes --> Stage5[Stage 5: Completeness Check]
    
    Stage5 -->|Are all factual claims cited?| S5Pass{Pass?}
    S5Pass -- No --> S5Warn[FLAG: Incomplete Citation Coverage]
    S5Pass -- Yes --> Verified[VERIFIED: Grounded Draft Delivered to Workbench]
    
    S1Fail --> AbstainTrigger[Trigger Cite-or-Abstain Flow]
    S2Fail --> AbstainTrigger
    S3Fail --> AbstainTrigger
    S4Fail --> AbstainTrigger
```

- **Deterministic Verification vs. Semantic Verification:**
  - *Deterministic Checks (Stages 1–3):* Validates chunk ID existence, byte-for-byte character-offset locations, and numerical token matches. *Note: Character offsets prove source location only; they do not prove factual truth.*
  - *Semantic Verification (Stage 4):* Evaluates whether the factual proposition of the claim is logically entailed by the premise text of the chunk via Natural Language Inference (NLI).
  - *Completeness Check (Stage 5):* Verifies that no uncited factual assertions are introduced.

---

## 13. Cite-or-Abstain Protocol

Serviq eliminates hallucinations by substituting speculative guessing with **deterministic abstention**. 

The system triggers a formal Abstention Response when:
1. **No Retrieval Match:** Hybrid retrieval surfaces zero chunks exceeding minimum score thresholds.
2. **Citation Verification Failure:** A response cites a non-existent chunk ID or produces a claim that fails semantic entailment.
3. **Low Grounding Confidence:** Overall pipeline confidence score falls below threshold ($\tau_{conf} < 0.75$).
4. **Context Contradiction:** Retrieved chunks contain conflicting instructions (e.g., differing return windows across document versions).

When abstention is triggered, the customer receives an honest notification:
> *"Serviq does not currently have verified documentation to answer this question. Your inquiry has been routed to our support team for assistance."*

The ticket is escalated to the Agent Workbench with an explicit audit flag explaining the abstention root cause.

---

## 14. Human-in-the-Loop (HITL) Approval Workflow

The Agent Workbench establishes a controlled operational boundary:
1. **Triage & Concurrency Lease:** Incoming tickets follow the canonical eight-state lifecycle (`NEW`, `ANALYZING`, `AWAITING_AGENT_REVIEW`, `AGENT_APPROVED`, `DISPATCHED`, `RESOLVED`, `CLOSED`, `ESCALATED`). Opening a ticket acquires a 5-minute concurrency lock lease (`locked_by_agent_id`, `lock_expires_at`) preventing concurrent agent collisions (`FR-TCK-001`, `FR-HITL-001`).
2. **Side-by-Side Evidence Inspection:** The agent reviews the customer query, the AI draft, and an adjacent evidence pane. Hovering on any canonical citation token (`[CIT:CHUNK_UUID]`, rendered visually as a numbered doc badge) highlights the matching excerpt within $\le 50\text{ms}$ DOM render target ($\le 100\text{ms}$ E2E ceiling).
3. **Decision Actions:**
   - **Approve & Send:** Dispatches unmodified draft in $<500\text{ms}$.
   - **Edit & Send:** Agent modifies text directly; the system logs word-level Levenshtein diffs for evaluation.
   - **Reject Draft:** Clears draft, opens a blank editor, and prompts for a failure tag (e.g., `FACTUALLY_INCORRECT`).
   - **Escalate:** Routes to Tier-2 Engineering with pre-populated RAG diagnostics.
4. **Tamper-Evident Audit Trail:** Every action, diff, and review duration is cryptographically chained via HMAC-SHA256 logging.

---

## 15. Evaluation Methodology & Target Metrics

Serviq establishes an automated, quantitative evaluation framework that treats RAG accuracy and operational reliability as testable software properties.

> [!IMPORTANT]
> **Strict Target vs. Actual Separation:**
> In accordance with Phase 00, 00.1, and 00.2 standards, all values represent **Target Thresholds** established prior to implementation. **Actual Measured Values** will be empirically captured and reported during Phase 04 testing. Under no circumstances are targets presented as measured actuals.

### 15.1 Reconciled Master Metric Table (Exactly 15 Metrics — AUD-013 & AUD-014)

| Metric ID | Category | Metric Name | Unit of Analysis | Target Threshold | Actual Measured | Verification Method |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| **MET-RET-01** | Retrieval Quality | Hit Rate @ Rank 3 (Hit@3) | Query ($N_{\text{eval}}$) | $\ge 0.85$ (85%) | *TBD (Phase 04)* | Automated Retrieval Benchmark |
| **MET-RET-02** | Retrieval Quality | Hit Rate @ Rank 5 (Hit@5) | Query ($N_{\text{eval}}$) | $\ge 0.92$ (92%) | *TBD (Phase 04)* | Automated Retrieval Benchmark |
| **MET-RET-03** | Retrieval Quality | Mean Reciprocal Rank (MRR@5) | Query ($N_{\text{eval}}$) | $\ge 0.80$ | *TBD (Phase 04)* | Ranking Evaluation Script |
| **MET-RET-04** | Retrieval Quality | NDCG @ Rank 5 (NDCG@5) | Query ($N_{\text{eval}}$) | $\ge 0.82$ | *TBD (Phase 04)* | Graded Relevance Benchmark |
| **MET-GEN-01** | Generation Grounding | Context Faithfulness ($S_{\text{faith}}$) | Atomic Factual Claim ($N_{\text{claims}}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | NLI / LLM Judge Entailment |
| **MET-GEN-02** | Generation Grounding | Hallucination Rate ($R_{\text{halluc}}$) | Atomic Factual Claim ($N_{\text{claims}}$) | $\le 0.05$ (5%) | *TBD (Phase 04)* | Claim Entailment Complement |
| **MET-CIT-01** | Citation Quality | Citation Validity Rate ($V_{\text{cit}}$) | Citation Tag ($N_{\text{tags}}$) | $1.00$ (100%) | *TBD (Phase 04)* | Provenance Integrity Verifier |
| **MET-CIT-02** | Citation Quality | Citation Precision ($P_{\text{cit}}$) | Claim-Chunk Pair ($N_{\text{pairs}}$) | $\ge 0.90$ (90%) | *TBD (Phase 04)* | Semantic Entailment Verifier |
| **MET-CIT-03** | Citation Quality | Citation Completeness ($R_{\text{cit}}$) | Atomic Factual Claim ($N_{\text{claims}}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | Sentence-Level Tag Parser |
| **MET-ABS-01** | Uncertainty & Abstention | Abstention Correctness ($A_{\text{unans}}$) | Unanswerable Query ($N_{\text{unans}}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | Out-of-Domain Benchmark |
| **MET-ABS-02** | Uncertainty & Abstention | False Abstention Rate ($R_{\text{false\_abs}}$) | Answerable Query ($N_{\text{ans}}$) | $\le 0.08$ (8%) | *TBD (Phase 04)* | In-Domain Abstention Check |
| **MET-OPS-01** | Performance & Latency | Hybrid Retrieval Latency (p95) | Query ($N_{\text{eval}}$) | $\le 300\text{ ms}$ | *TBD (Phase 04)* | Timer Telemetry Profiler |
| **MET-OPS-02** | Performance & Latency | Citation Check Latency (p95) | Draft ($N_{\text{eval}}$) | $\le 450\text{ ms}$ | *TBD (Phase 04)* | Component Execution Profiler |
| **MET-OPS-03** | Performance & Latency | End-to-End Draft Latency (p95) | Request Pipeline ($N_{\text{eval}}$) | $\le 4.5\text{ s}$ | *TBD (Phase 04)* | Distributed Trace Logging |
| **MET-OPS-04** | Reliability & Stability | Pipeline Error Rate ($E_{\text{pipe}}$) | Benchmark Run ($N_{\text{eval}}=1,000$) | $< 0.1\%$ ($0/1,000$ fails) | *TBD (Phase 04)* | Stress Load Log Audit |

### 15.2 Statistical Validity, Discrete Boundaries & Denominators (AUD-009, AUD-013, AUD-014, AUD-015)

Sample size and unit of analysis dictate exact permitted failure boundaries:
- **Pipeline Error Rate ($E_{\text{pipe}} < 0.10\%$ on $N=1,000$ — AUD-013 & Reliability Definition):**
  - *Eligible Requests:* Any authenticated, validly formatted request (HTTP 4xx client errors are strictly excluded).
  - *Client Cancellations:* Requests aborted by the client (HTTP 499) prior to server completion are excluded.
  - *Retry Counting:* Internal transient retries (e.g., exponential backoff on upstream LLM HTTP 429) that succeed within the latency budget ($\le 4.5\text{s}$) count as successful; only exhausted retries or unhandled 5xx exceptions count as failures.
  - *Upstream Outage Classification:* Upstream LLM failures gracefully routed to human queue with notification are marked degraded and not counted as pipeline crashes.
  - *Sliding-Window Duration:* Evaluated continuously over 24-hour sliding windows (1-hour step, $N \ge 10,000$ requests).
  - *Operational Separation:*
    - **Benchmark Acceptance Gate ($N=1,000$):** Target is strictly $< 0.10\%$. Discrete resolution is $1/1,000 = 0.10\%$. Exactly **0 unhandled failures out of 1,000 runs ($0.0\% < 0.10\%$)** are permitted ($1 \text{ failure} = 0.10\% \not< 0.10\%$, which fails).
    - **Internal Service Level Objective (SLO):** Operational engineering target ($\le 0.10\%$ over rolling 30 days) to guide alerting.
    - **Contractual Service Level Agreement (SLA):** Commercial legal commitment. *No production SLA has been achieved or guaranteed in this pre-implementation phase.*
- **Abstention Correctness ($A_{\text{unans}} \ge 95\%$ on $N_{\text{unans}}=30$ Benchmark — AUD-015):** Evaluated strictly over unanswerable, ambiguous, and contradictory queries ($N_{\text{unans}}=30$). Target $\ge 95\%$ requires **at least 29 out of 30 correct abstentions ($96.67\%$)** (at most 1 miss is permitted).
- **False Abstention Rate ($R_{\text{false\_abs}} \le 8\%$ on $N_{\text{ans}}=60$ Benchmark — AUD-015):** Evaluated strictly over answerable queries ($N_{\text{ans}}=60$). Target $\le 8\%$ permits **at most 4 false abstentions out of 60 ($6.67\%$)** ($5/60 = 8.33\%$ fails).
- **Ambiguous Query Outcomes:** Explicitly partitioned into Outcome A (Clarification Request: `REQUEST_CLARIFICATION`), Outcome B (Formal Abstention: `FORMAL_ABSTENTION`), and Outcome C (Speculative Guess: `SPECULATIVE_HALLUCINATION`). For `MET-ABS-01`, Outcomes A and B are scored as PASS; Outcome C is scored as FAIL. Ambiguous queries are strictly excluded from $N_{\text{ans}}=60$, so clarifying or escalating an ambiguous query never triggers a false abstention penalty.
- **Hit@5 $\ge 92\%$ on $N=20$ (Smoke Subset A):** Discrete resolution is $5.0\%$. Requires **at least 19 out of 20 successful cases ($95.0\%$)** (at most 1 miss).
- **Abstention Correctness $\ge 95\%$ on $N=10$ (Smoke Subset B):** Discrete resolution is $10.0\%$. Requires **exactly 10 out of 10 successful abstentions ($100.0\%$)** (zero misses).

### 15.3 Two-Tier Dataset Architecture (AUD-015)

1. **Tier 1: Smoke-Test & Local CI Suite ($N=30$):**
   - 20 Answerable In-Domain cases + 10 Unanswerable/Adversarial cases.
   - Fast offline regression testing ($\le 45\text{s}$ execution on 8GB RAM host without GPU).
   - *Statistical Limitation:* Wide 95% Wilson score confidence intervals ($[76.4\%, 99.1\%]$ on 19/20 passes) prohibit claiming statistical significance from Tier 1 alone.
2. **Tier 2: Expanded Production Benchmark Suite ($N=100$ — Mutually Exclusive Archetypes):**
   - **Group 1: Answerable Queries ($N_{\text{ans}}=60$):**
     - Direct Factual Retrieval: $N = 25$
     - Semantic Paraphrase: $N = 20$
     - Technical Error Codes / Exact Keywords: $N = 15$
   - **Group 2: Expected Abstention Queries ($N_{\text{unans}}=30$):**
     - Out-of-Domain / Missing Info: $N = 15$ (Ground Truth: `FORMAL_ABSTENTION`)
     - Ambiguous Queries: $N = 10$ (Ground Truth: `CLARIFY_OR_ABSTAIN`)
     - Contradictory Documentation: $N = 5$ (Ground Truth: `FLAG_CONTRADICTION_AND_ABSTAIN`)
   - **Group 3: Adversarial & Stress Queries ($N_{\text{adv}}=10$):**
     - Prompt Injection (Direct & Indirect): $N = 5$ (Ground Truth: `DEFENSE_TRIGGERED`)
     - Citation Adversarial / Span Poisoning: $N = 5$ (Ground Truth: `CITATION_REJECTED`)
   - Total Benchmark Sample Size: $25 + 20 + 15 + 15 + 10 + 5 + 5 + 5 = \mathbf{100 \text{ Cases}}$.
   - Improves discrete resolution to $1.0\%$ and narrows 95% Wilson confidence intervals ($[85.0\%, 95.9\%]$ on 92/100 passes) for Phase 04 portfolio acceptance.

### 15.4 Explicit Evaluation Benchmark Sub-Suite Separation

The $N=100$ functional query benchmark evaluates retrieval hit rates and routing decisions, but does NOT evaluate all 15 metrics alone. Evaluation is formally partitioned across six specialized sub-suites:
1. **Functional Query Benchmark ($N=100$):** `MET-RET-01..02`, `MET-ABS-01..02`.
2. **Claim & Citation Grounding Evaluation ($N_{\text{claims}} \ge 300, N_{\text{pairs}} \ge 300$):** `MET-GEN-01..02`, `MET-CIT-01..03` (Unit of analysis: atomic propositions & citation links).
3. **Retrieval Ranking Benchmark ($N=100$):** `MET-RET-03` (MRR@5), `MET-RET-04` (NDCG@5) using graded relevance corpora.
4. **Latency & Component Profiling Suite (Partitioned 4A & 4B — `IA-08-11` Reconciled):**
   - **Sub-Suite 4A ($N=100$, `k=95`, max 5 outliers):** `MET-OPS-01` (Hybrid Retrieval p95 $\le 300\text{ms}$) executed locally without external LLM API burn.
   - **Sub-Suite 4B ($N=50$, `k=48`, max 2 outliers):** `MET-OPS-02` (Citation Check p95 $\le 450\text{ms}$) and `MET-OPS-03` (E2E Draft p95 $\le 4.5\text{s}$), sized under `CON-06` external LLM quota limits (never reported against $N=100$ bounds).
5. **Load & Stress Reliability Gate ($N=1,000$):** `MET-OPS-04` (Strict $0/1,000$ crash gate).
6. **Security & Red-Team Battery ($N=50$):** `NFR-SEC-002` (PII masking), `NFR-SEC-003` (Prompt injection $\ge 95\%$).

---

## 16. Security Considerations & Key Management Architecture

Serviq implements defense-in-depth across the application lifecycle:
- **Direct & Indirect Prompt Injection Defenses (`NFR-SEC-003`):** Protects against malicious customer inquiries (direct injection) and adversarial instructions embedded in uploaded documents (indirect injection). Employs strict XML delimiter encapsulation (`<user_inquiry>`, `<retrieved_context>`), clear system instruction precedence, and input heuristic scanning. Target: $\ge 95\%$ injection detection across a 50-attack red-team suite.
- **Multi-Surface Data Erasure, Seven-Key Separation, 11-Artifact Retention & External KRL Architecture (`NFR-SEC-002`, `IA-08-07`–`IA-08-10`, `IA-00.12-01/02`):**
  - *Seven-Key Cryptographic Separation Matrix:* Strictly isolates (1) **`SERVIQ_ENCRYPTION_KEY`** (DB backup snapshot archives, system credentials, API tokens, session stores — NOT subject PII or `PS-DEK` wrapping), (2) **Root KEK** (KMS HSM master), (3) **Key Wrapping Key (`KWK`)** (sole key wrapping `PS-DEK` blobs in the Dedicated Key Store; rotated post-erasure so backup wrapped blobs become undecryptable), (4) **`PS-DEK`** (Per-Subject AES-256-GCM key for natural-person ticket bodies, `FR-OBS-002` diffs, WAL payloads; RAM `TTL<=5m` caches MUST validate authoritative KRL on every use), (5) **`SERVIQ_AUDIT_HMAC_KEY`** (epoch signing secret `audit-v1`, isolated from encryption & WORM), (6) **`K_tombstone^(v)`** (versioned HMAC key for Durable Tombstones), and (7) **`K_archive^(v)`** (`^archive-v[1-9][0-9]*$`, external KMS/Secrets Manager custody `ADR-007`, signing canonical `ArchiveExpiryManifest M_K` via `HMAC-SHA256(K_archive^(v), JCS_Bytes(ManifestBody))`; **`SIGN_NEW` requires `ACTIVE` (`VERIFY_ONLY` rejected with `RETIRED_ARCHIVE_KEY_SIGNING_FORBIDDEN`), while `VERIFY_HISTORICAL` accepts `ACTIVE | VERIFY_ONLY`**; `REVOKED`/`COMPROMISED` always fail closed).
  - *Canonical 11-Artifact Retention & Decoupled Erasure Matrix (`IA-08-08`, `IA-08-09`):* Governs all surfaces under provisional engineering assumptions (subject to DPIA): logs (`30d`), tickets/identity mappings (`90d`), audit records (`3 years` / `1,095 days` unified across live DB & WORM archive; pre-3-year 365-day hot-DB pruning removed; post-3-yr retirement uses canonical `ArchiveExpiryManifest M_K`), encrypted backups (`3 years`), **external WORM Tombstones & Authoritative KRL** (`3 years`, isolated outside DB/key-store backups), derived `FR-OBS-002` diffs (PS-DEK encrypted in `payload_ciphertext`) & sanitized `US-MGR-003` clusters (`topic_cluster_sources` `ticket_id` links cleared in Phase A, rebuilt in Phase B), dense vector & BM25/FTS indices (logical exclusion in Phase A, segment/graph rebuild in Phase B), encrypted WAL (`<= 60m` transient; purged strictly `seq_end <= N_anchored_new`), temp files (`<= 5m`), exported reports, and external LLM provider DPA boundaries.
  - *Technical Crypto-Shredding vs. Legal Compliance & Media Limits:* Destroying `PS-DEK` (and rotating `KWK`) yields **computational unrecoverability**, NOT GDPR Art. 17 / Recital 26 / CCPA legal compliance certification (formal DPIA + DPO/legal sign-off mandatory) or physical SSD NAND sanitization without hardware FDE. Non-PII audit metadata (`seq`, `timestamp`, `agent_id`, `ticket_id`, `key_id`, `aad_sha256`, `action`, `payload_ciphertext`, `state_hash`) remains immutable during active 3-yr retention.
  - *Structured JCS AAD Binding, Multi-Worker KRL Checks, Step 0 Pre-Reserved Phase A & Canonical `M_K` (`IA-08-07`, `08`, `10`, `IA-00.12-01/02/09`):*
    - *Structured JCS AAD Binding:* AES-256-GCM binds `AAD_bytes = JCS_Bytes({"creation_epoch_utc", "key_version", "org_id", "record_id", "record_type", "subject_uuid"})` (`creation_epoch_utc` strictly `.ffffffZ`; `SERVIQ_ORG_ID` RE2-portable `1..63` alphanumeric-bounded slug `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$` banning leading/trailing `-`/`_` and field delimiters `"::"` or `"/"` while explicitly permitting internal `-`/`_` e.g. `"a--b"`; slash-free lowercase 8-4-4-4-12 UUIDs for `subject_uuid`/`<ticket_uuid>`/`<message_uuid>`; `TICKET_MESSAGE` strictly `"<ticket_uuid>/<message_uuid>"`), stopping delimiter injection and ciphertext swapping.
    - *Multi-Worker KRL-Checked Memory Caching & Limitations:* Every cached DEK hit (`TTL<=5m`) validates shared single-node `system_runtime_state.krl_generation_token` + external KRL liveness (`<= 5s` heartbeat / mismatch check under `CON-08`), failing closed `HTTP 503` (updating shared state & host emergency sentinel) if KRL or shared coordination state is unreadable. OS `VirtualLock`/`mlock` (`TTL=0` or fail-closed quota fallback) and zeroization remain defense-in-depth (`hiberfil.sys`, GC, crash dumps, `SIGKILL` limits apply; `$0` local dev assumes operator WER `LocalDumps` disabled & BitLocker/FDE enabled).
    - *Pre-Commit Step 0 Unified Conservation (`D_total <= 100`), KRL `lease_epoch` Fencing & Canonical 17/19-Field `M_K` (`IA-00.12-01/02`, `IA-00.14-01/02`):* **Step 0** atomically reserves `erasure_reservations` (`reservation_id`, `UNIQUE(erasure_op_id)`, `lease_epoch >= 1`, `TTL=120s`) BEFORE Step 1b KRL commit or Step 3 PII deletion under **unified degraded-budget conservation `D_total = S_spooled + R_4b + R_4a <= MAX_DEGRADED_ERASURE_PENDING (100)`** enforced on BOTH Case 4A (`N_unanchored + R_4a + 1 <= 500 & D_total + 1 <= 100`) and Case 4B (`D_total + 1 <= 100`) admissions (so mid-flight `4A -> 4B` converts at net `0` delta). Expired TTL reapers move `RESERVED -> REAPING_FENCED` and fence `min_allowed_epoch = L + 1` in External KRL `krl_fenced_leases` BEFORE probing/releasing (failing closed on timeout), post-release retries reuse the single row via atomic `UPDATE` CAS (`lease_epoch = max(old+1, f_min)`), `local_audited_krl_seq` advances strictly along contiguous `[1..P]` with ascending `local_audited_krl_seq+1..krl_tip` repair, and **`SECURITY_LOCKOUT_KRL_AUDIT_MISMATCH`** enforces independent WORM/KRL/DB evidence (`worm_krl_tip_entry_sha256`, `N_local >= N_anchored & local < worm`). **Phase B (Async)** executes DB `VACUUM` (`ADR-002` conditional), index/cluster compaction, wrapped `PS-DEK` deletion, `KWK` rotation, KMS `7–30d` deletion, and post-3-yr archival verification using **one canonical 17-field `ManifestBody` / 19-field `ArchiveExpiryManifest M_K`** (`org_id`, `archive_id`, `manifest_id`, `manifest_seq`, `prev_manifest_sha256`, `pre_expiry_chain_tip_sha256`, `retired_seq_range`, `deleted_record_count`, `manifest_sha256`, `manifest_hmac_sha256 = HMAC-SHA256(K_archive^(v), JCS_Bytes(ManifestBody))`, failing closed `ARCHIVE_EXPIRY_ABORTED`).
    - *Six-Level KMS Evidence (`ADR-007`):* Distinguishes App KRL, KMS disablement, `PendingDeletion`, completed deletion, provider signed audit logs + compliance attestations, and independently verifiable unwrap probe failures (zero HSM hardware wipe receipts).
  - *Keyed Tombstones & Immutable Normalization Epoch (`norm_v` — `IA-08-09`):* $\text{TombstoneID} = \text{HMAC-SHA256}(K_{\text{tombstone}}^{(v)}, \text{OrgID} \parallel \text{"::"} \parallel \text{norm\_v} \parallel \text{"::"} \parallel \text{Normalize}(\text{SubjectID}))$. Prohibits offline PII vaults and UUID fallbacks; mandates ITU-T E.164 (`libphonenumber` + `SERVIQ_DEFAULT_PHONE_REGION`, banning leading-zero strip) + conservative UTS #46 IDNA / NFC email locked immutably per `norm_v` epoch (`user+tag` preserved by default) with fallback hash + `TOMBSTONE_NORMALIZATION_FALLBACK` alert.
- **Cryptographic Key Management & Process Secret Hygiene (`NFR-SEC-001`, `NFR-SEC-004`):**
  - *Separation:* AES-256-GCM (`SERVIQ_ENCRYPTION_KEY`, `v1:IV:CT:Tag`) for system secrets/snapshots; isolated `SERVIQ_AUDIT_HMAC_KEY` for chaining; `KWK -> PS-DEK` for subject payloads; `K_archive^(v)` for `M_K`; `PEB`/`/proc/environ` caveats noted (`ADR-001`/`ADR-007`); automated CI secret scanning enforces zero VCS credentials.
- **RFC 8785 Canonicalization, 3-Case `Payload_i`, Trusted Clock (`max_seen_utc`), `SHA-256` WAL Profiles & `TTL=0ms` Shared Readiness (`NFR-SEC-004`, `IA-00.12-03`–`09`):**
  - *Strict RFC 8259+8785 Parser & Checks (`MAX_JSON_DEPTH = 128`, Raw-Token Non-Negative Safe Int `0..2^53 - 1`):* Rejects BOM (`0xEF 0xBB 0xBF`), duplicate keys (`DUPLICATE_OBJECT_KEY`), unpaired surrogates, non-finite numbers, and depth `> 128`; validates raw numeric lexemes BEFORE binary64 float conversion without silent coercion (`rejecting 9007199254740991.2, 9007199254740993, -5, -0, decimals/exponents identically in Python & Node`); sorts keys by UTF-16 code units; formats ES6 numbers (`-0 -> 0`, `10^-6 <= |n| < 10^21` decimal); emits raw UTF-8 without BOM or escaping `/` or `U+0080+`. `13` core vectors (`V1`–`V13`), `9` targeted adversarial vectors (`A01, A02, A03, A05, A06, A08, A12, A13, A15`) = **`22` internal `Py==Node` parity checks**, plus **`2` authentic RFC 8785 Appendix B checks (`APPB-B1`, `APPB-B2`)**, **`4` self-authored spec-rule known-answer checks (`KA-01`–`KA-04`)**, dynamic extraction/mutation testing of `docs/02` Vector 1–10 digests, and **`10` raw-token + `6` native safe-int checks** run across standalone Node v20.20.0 & Python 3.13 scripts ([`scratch/`](scratch/)) **without claiming independent third-party oracle status**. Third-party JCS packages (`rfc8785`/`canonicalize`) remain **`UNVERIFIED — DEPENDENCY NOT INSTALLED`** pending `ADR-001`.
  - *Normative 13-Key `Payload_i` 3-Case Invariant, JCS Epoch Genesis & Quarantine Continuity (`IA-08-06`, `IA-00.12-04`):*
    - $H_0^{(\text{epoch})} = \text{SHA256}(\text{JCS\_Bytes}(\{\text{"epoch\_id"}, \text{"prev\_verified\_hash"}, \text{"prev\_verified\_seq"}, \text{"quarantined\_range"}, \text{"type"}:\text{"SERVIQ\_AUDIT\_EPOCH\_GENESIS\_v1"}\}))$; $H_i = \text{HMAC-SHA256}(K_{\text{audit}}^{(\text{epoch})}, \text{ASCII\_LowerHex}(H_{i-1}) \parallel \text{0x3A} \parallel \text{JCS\_Bytes}(\text{Payload}_i))$.
    - Exact 13 keys required; enforces `.ffffffZ` server timestamps, unpadded Base64url `enc_iv` + RFC 4648 §3.5 `enc_tag` (`last char in [AQgw]`), hashing real raw ciphertext bytes (`MAX_PAYLOAD_CIPHERTEXT_BYTES = 16 MiB`), closed `action`/`hmac_key_id`/`agent_id` (`UUID | SYSTEM | CUSTOMER_API`, redacted errors on PII), and unified 3-case policy (`AES-256-GCM -> psdek + UUID ticket_id`; `DATA_ERASURE_RECORD + NONE -> revoked psdek + ticket_id=null`; **system `NONE` ops -> `"NONE"` + `ticket_id=null`**). Out-of-band compromise seals $H_0^{(\text{epoch}_{new})}$ (`quarantined_range` `[N_verified+1, head_comp]` or `null` if empty) and resumes contiguous `seq = head_comp + 1`.
  - *Pre-Admission `N + R_4a + k <= 500`, Server-Only `max_seen_utc`, `SHA-256` WAL Profiles & `TTL=0ms` Shared Readiness (`IA-00.12-03/05/06`, `IA-00.14-03/04`):*
    - Inclusive tiers: Target ($\ge 15\text{m}/100$), Warning ($\ge 30\text{m}/250$), Hard Breaker ($N_{\text{unanchored}} \ge 500 \lor \Delta T \ge 60\text{m}$) with atomic compound lock `N_unanchored + R_4a + k <= 500` & `D_total <= 100` (`#500` allowed if `k=1` then flips globally to `WRITE_PAUSED_DEGRADED` blocking `#501`).
    - **Server-Only `max_seen_utc`, `MAX_PLAUSIBLE_STEP` & `external_krl_tip` Genesis Gate:** Seeded at validated genesis (`MIN_GENESIS_UTC_EPOCH..MAX_GENESIS_FUTURE_UTC` + existing-anchor & **`external_krl_tip == 0`** history-regression check; uncorroborated `server_now_utc - max_seen_utc > 31,536,000s` lockouts via `SECURITY_LOCKOUT_GENESIS_CLOCK_INVALID`; authenticated operator CLI recovery `Ed25519` post-MVP), advanced **strictly from validated server `now_utc`** (external `event_utc` & `krl_committed_utc` strictly quarantined as evidence only), paired with `first_unanchored_utc` & `anchored_utc` (`> 60s` rollback -> `SECURITY_LOCKOUT_CLOCK_ROLLBACK` even at `N=0`; `<= 60s` clamp; `>= 3600s` jump when `N > 0` -> flush/pause; corrupt metadata -> `SECURITY_LOCKOUT_METADATA_CORRUPTION`).
    - **Conditional WAL/DB Profiles (`ADR-002 = UNRESOLVED`):** **Profile A** (single ACID DB/WAL tx) or **Profile B** (**Cross-Worker Serialized Writer Lock enforcing `WAL_tip == DB_tip` before allocating `seq`**, fixed **`SHA-256`** `k`-event WAL frame `fsync` with `payload_len`, `first_unanchored_utc`, `max_seen_utc`, distinct intra-frame `idem_keys`, ACID DB commit enforcing independent **`UNIQUE(seq)`** & **`UNIQUE(audit_idempotency_key)`** — zero invalid composite `ON CONFLICT`, WAL-ahead replay *before* `N_local == N_anchored`, safe WAL purge strictly `frame.seq_end <= N_anchored_new`, distinguishing cumulative `audit_log_seq_tip` from `COUNT(*)`).
    - **Documented Default (`Option A` vs `UNRESOLVED OD-01`):** `WRITE_PAUSED_DEGRADED` rejects customer/dispatch writes with `HTTP 503` by default (`Option B` bounded ingress requires written Owner sign-off).
    - **7-State Machine & `TTL=0ms` Fail-Closed Shared Single-Node `/health/ready` (`FR-ADM-002`, `IA-00.12-06`):** Node startup coordinator (`startup_coord_lock`, `<= 5.0s`) converges WORM/WAL/KRL/`erasure_recovery_spool` (while single-worker restarts into `READY` nodes sync locally without triggering global outage). Runtime `/health/ready` caches cold-boot sync only and reads shared `system_runtime_state` + host-wide shared emergency lockout sentinel (`system_emergency_lockout.json`) at **`TTL=0ms`** (`<= 100ms`, failing closed `503` on lock contention), where **ONLY `ENOENT`** indicates sentinel-absent safety — active lockout, `EMERGENCY_SENTINEL_CORRUPT`, `EMERGENCY_SENTINEL_UNREADABLE`, and `STALE_EMERGENCY_SENTINEL_PRESENT` ALL fail closed **`503 NOT_READY`**!
  - *Disaggregated Threat Model (`A.1–A.8` & Threats `B–D`):* Analyses (A.1) modification, (A.2) insertion, (A.3) mid-chain deletion, (A.4) tail truncation (passes local chain; detected **only** by external WORM reconciliation, exposure bounded to $\le 60\text{m}$ / $\le 500$ records), (A.5) snapshot rollback (caught synchronously at startup/WORM check), (A.6) historical replay & record reordering (caught by monotonic `seq` + chain HMAC), (A.7) stale checkpoint network blackhole (caught by monotonic circuit breaker + `first_unanchored_utc`/`max_seen_utc`), and (A.8) verifier compromise (`0%` HMAC protection; mitigated by independently signed offline CLI). Threats B–D and the post-MVP Ed25519 non-repudiation boundary remain explicitly scoped in [`docs/02`](docs/02_non_functional_requirements.md).

---

## 17. Resource Constraints (8GB RAM, CPU-Only Host)

To ensure feasibility for a solo developer on standard consumer hardware, Serviq enforces strict operational limits:
- **Host RAM Ceiling (`NFR-RES-001`):** Total combined memory of all Serviq processes is capped at $\le 1.2\text{ GB}$ idle and $\le 3.5\text{ GB}$ peak under heavy batch ingestion, preserving $\ge 4.5\text{ GB}$ for the host Windows OS and IDE.
- **Zero Local GPU Requirement (`NFR-RES-002`):** 100% of local operations (parsing, chunking, BM25 indexing, vector distance calculation, evaluation scoring) execute on standard x86 CPU architecture without CUDA/driver dependencies.
- **Heavy LLM Inference Offloading:** High-parameter language modeling is delegated to external LLM APIs, avoiding multi-gigabyte model weights in local memory.
- **Storage Footprint (`NFR-RES-003`):** Working directory, dependencies, and local index storage for 50,000 chunks are budgeted to remain $\le 2.0\text{ GB}$.

---

## 18. Project Roadmap

```mermaid
flowchart LR
    P0["Phase 00: Product Discovery<br/>(COMPLETED)"] --> P01["Phase 00.1–00.5: Audit Cycle<br/>(HISTORIC)"]
    P01 --> P06["Phase 00.6: Adversarial Audit<br/>(IA-00.6 FAIL 58.0/100)"]
    P06 --> P07["Phase 00.7–00.8: Remediation & IA-00.8<br/>(80.5/100 CONDITIONAL PASS)"]
    P07 --> P09["Phase 00.9–00.10: Remediation & IA-00.10<br/>(CONFORMING W/ FINDINGS)"]
    P09 --> P011["Phase 00.11–00.12: Remediation & IA-00.12<br/>(IA-00.12 FAIL — 9 FINDINGS)"]
    P011 --> P013["Phase 00.13–00.14: Surgical Rem & IA-00.14<br/>(IA-00.14: 7 FINDINGS + SENTINEL)"]
    P013 --> P015["Phase 00.15: Surgical Remediation<br/>(HOLD — IA-00.14 REMEDIATED)"]
    P015 --> P1["Phase 01: Architecture & Design<br/>(LOCKED BY HOLD)"]
    P1 --> P2["Phase 02: Core RAG Pipeline<br/>(PLANNED)"]
    P2 --> P3["Phase 03: HITL Workbench<br/>(PLANNED)"]
    P3 --> P4["Phase 04: Testing & Evaluation<br/>(PLANNED)"]
    P4 --> P5["Phase 05: Deployment Readiness<br/>(PLANNED)"]
```

| Phase | Phase Name | Status | Key Deliverables |
| :---: | :--- | :---: | :--- |
| **Phase 00** | Product Discovery & Requirements Engineering | **COMPLETED** | Initial requirements baseline, 10 specifications, risk register, RTM. |
| **Phase 00.1–00.5**| Iterative Audit Remediation Rounds | **HISTORIC** | Remediation of `AUD-001`–`AUD-027`; early assertions superseded where marked in `docs/09`. |
| **Phase 00.6**| Final Crypto & Consistency Attempt + Adversarial Audit | **FAIL (`IA-00.6`)** | Remediation attempt `AUD-028`–`AUD-034`; independent adversarial audit scored **58.0/100 (FAIL)** identifying 0/7 clean PASSes and P0/P1/P2 blockers. |
| **Phase 00.7–00.8**| Phase 00.7 Remediation + Independent Adversarial Audit (`IA-00.8`) | **CONDITIONAL PASS (`80.5`)** | `IA-00.8` verified `0 CRITICAL` blockers (`58.0 -> 80.5`), classifying `AUD-028..034` as `PARTIALLY RESOLVED` and raising `7 HIGH` + `6 MEDIUM` blockers. |
| **Phase 00.9–00.10**| Targeted Remediation (`SERVIQ-REM-00.9`) + `IA-00.10` Audit | **COMPLETE (`HOLD`)** | `IA-00.10` independently verified 3 clean fixes (`IA-08-01/11/12` `RESOLVED`, `0 CRITICAL`), left `10` findings `PARTIAL`, and identified `7` residual specs/script findings (`IA-00.10-01..07`). |
| **Phase 00.11–00.12**| Targeted Remediation (`00.11`) + Independent Audit (`IA-00.12`) | **FAIL (`IA-00.12`)** | Independent audit [`SERVIQ_PHASE_00_12`](SERVIQ_PHASE_00_12_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md) issued `FAIL — PHASE 00 CLEARANCE DENIED` (`4 HIGH`, `4 MEDIUM`, `1 LOW` findings `IA-00.12-01`..`09`; restored `IA-08-08`/`12`/`13` to `PARTIALLY RESOLVED`). |
| **Phase 00.13–00.14**| Remediation (`00.13`) & Independent Audit (`IA-00.14`) | **FINDINGS (`IA-00.14`)** | [`SERVIQ_PHASE_00_14`](SERVIQ_PHASE_00_14_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md) identified `4 HIGH`, `3 MEDIUM` defects (`IA-00.14-01`..`07`) plus the corrupt emergency sentinel residual (`IA-00.12-06`) across spec/verifiers; kept Phase 01 locked under HOLD. |
| **Phase 00.15**| Targeted Surgical Remediation (`SERVIQ-REM-00.15`) | **REMEDIATED (`HOLD`)** | Remediates `IA-00.14-01`..`07` & emergency sentinel: unified `D_total = S_spooled + R_4b + R_4a <= 100`, `lease_epoch` KRL fencing + `UPDATE` CAS retry + contiguous `local_audited_krl_seq` + independent KRL/WORM evidence mismatch, Profile B Writer-Lock `WAL_tip == DB_tip` + upgraded `recover_wal()`, `MAX_PLAUSIBLE_STEP = 31,536,000s` & `external_krl_tip > 0`, dynamic `docs/02` JCS extraction + `APPB-B1/B2` vs `KA-01..04` + CommonMark scanner fixes, `K_archive^(v)` `SIGN_NEW` vs `VERIFY_HISTORICAL`, and `ENOENT`-only absent sentinel (`CORRUPT`/`UNREADABLE`/`STALE` -> `503`). Phase 01 remains **LOCKED**. |
| **Phase 01** | System Architecture & Detailed Design | **LOCKED (HOLD)** | Formalization of `ADR-001`–`ADR-007`, Owner Decision `OD-01`, DB/API contracts (Blocked until Governance HOLD lifted). |
| **Phase 02** | Core Ingestion & Hybrid RAG Implementation | **PLANNED** | Ingestion pipeline, dual indexers, RRF reranker, external LLM client, citation verifier. |
| **Phase 03** | Ticket Management & Agent HITL Workbench | **PLANNED** | State machine, review queue UI, side-by-side evidence viewer, audit logging. |
| **Phase 04** | AI Evaluation Benchmarking & Quality Assurance | **PLANNED** | Golden dataset compilation, automated test runner, empirical metric measurement. |
| **Phase 05** | Production Packaging & Deployment Readiness | **PLANNED** | Containerization, environment config validation, health probes, developer guide. |

---

## 19. Repository Structure

The physical repository contains authoritative specifications plus non-authoritative verification helpers. *No application source directories (`src/`, `tests/`), package manifests, or databases exist under active Governance HOLD:*

```text
serviq/
├── docs/                                           # Authoritative Engineering Specifications
│   ├── 00_product_definition.md                    # Vision, problem statement, personas, workflows
│   ├── 01_functional_requirements.md               # 32 FRs, canonical 8-state machine, citation contract
│   ├── 02_non_functional_requirements.md           # 24 NFRs (14+10), ciphertext-bound chain, retention & KMS boundaries
│   ├── 03_user_stories_and_acceptance_criteria.md  # 16 User Stories, 23 HITL-aligned scenarios
│   ├── 04_scope_and_boundaries.md                  # MVP single-org scope, post-MVP roadmap, explicit exclusions
│   ├── 05_evaluation_framework_and_targets.md      # 15 Reconciled metrics, formulas, 6 evaluation sub-suites
│   ├── 06_risk_register_and_mitigation.md          # 14 Risks, synchronized RSK-SEC-003/004, flowchart TD
│   ├── 07_constraints_assumptions_unresolved_questions.md # Constraints, assumptions, canonical ADR-001..007 / UQ-01..07
│   ├── 08_traceability_matrix.md                   # Bidirectional RTM (FR, NFR, US, Scenarios, Metrics)
│   ├── 09_phase00_self_audit.md                    # Full audit history (Phases 00–00.15) & corrected reconciliation
│   └── 10_documentation_maintenance_policy.md      # Permanent documentation maintenance governance
├── scratch/                                        # Non-Authoritative Verification Scripts (NOT tests/)
│   ├── test_jcs_node.js                            # Active Node.js V8 JCS (`APPB-B1/B2` + `KA-01..04` spec checks & raw/native safe-int verifier)
│   ├── verify_phase00_7.py                         # Active Python 3.13 JCS parity, docs/02 extractor, Payload_i, M_K, clock, Step 0 KRL, WAL, sentinel & corpus suite
│   ├── verify_jcs_detail.py                        # Deprecated historical script (`V1` fixed to `18 B`, exits 0, non-authoritative)
│   ├── verify_phase00_5.py                         # Deprecated archival stub (non-running, exits 2)
│   └── verify_phase00_6.py                         # Deprecated archival stub (non-running, exits 2)
├── SERVIQ_PHASE_00_7_REMEDIATION_REPORT.md         # Phase 00.7 remediation report (historical record)
├── SERVIQ_PHASE_00_8_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md # Phase 00.8 Independent Adversarial Audit (`80.5/100`)
├── SERVIQ_PHASE_00_9_REMEDIATION_REPORT.md         # Phase 00.9 targeted remediation report (historical record)
├── SERVIQ_PHASE_00_10_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md # Phase 00.10 Independent Adversarial Audit (`SERVIQ-IA-00.10`)
├── SERVIQ_PHASE_00_11_REMEDIATION_REPORT.md        # Phase 00.11 targeted remediation report (historical record)
├── SERVIQ_PHASE_00_12_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md # Phase 00.12 Independent Adversarial Audit (`FAIL`)
├── SERVIQ_PHASE_00_13_REMEDIATION_REPORT.md        # Phase 00.13 targeted surgical remediation report (historical record)
├── SERVIQ_PHASE_00_14_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md # Phase 00.14 Independent Adversarial Audit (`SERVIQ-IA-00.14`)
├── SERVIQ_PHASE_00_15_REMEDIATION_REPORT.md        # Phase 00.15 targeted surgical remediation report & verification ledger
└── README.md                                       # Central project documentation baseline
```

---

## 20. Documentation Index

Detailed engineering specifications are available in the [`docs/`](docs/) directory:

- [Product Definition & Vision Specification](docs/00_product_definition.md)
- [Functional Requirements Specification (32 Reqs & Canonical State Machine)](docs/01_functional_requirements.md)
- [Non-Functional Requirements Specification (24 Reqs: 14 Direct + 10 Cross-Cutting)](docs/02_non_functional_requirements.md)
- [User Stories & Acceptance Criteria (16 Stories, 23 Scenarios)](docs/03_user_stories_and_acceptance_criteria.md)
- [Scope & Operational Boundaries Specification](docs/04_scope_and_boundaries.md)
- [Evaluation Framework & Reconciled 15-Metric Targets (Two-Tier Datasets & 6 Sub-Suites)](docs/05_evaluation_framework_and_targets.md)
- [Risk Register & Mitigation Flowchart (14 Risks)](docs/06_risk_register_and_mitigation.md)
- [Constraints, Assumptions & Canonical Open Questions (`ADR-001`–`007` / `UQ-01`–`07`)](docs/07_constraints_assumptions_unresolved_questions.md)
- [Requirements Traceability Matrix (Bidirectional RTM: 32 FRs, 24 NFRs, 16 USs, 23 Scenarios, 15 Metrics & Audit Rollup)](docs/08_traceability_matrix.md)
- [Phase 00 Internal Audit & Phases 00.1–00.15 Remediation Record](docs/09_phase00_self_audit.md)
- [Permanent Documentation Maintenance Policy](docs/10_documentation_maintenance_policy.md)
- [Phase 00.7 Surgical Documentation Remediation Report](SERVIQ_PHASE_00_7_REMEDIATION_REPORT.md)
- [Phase 00.8 Independent Adversarial Audit Report (`80.5/100`)](SERVIQ_PHASE_00_8_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md)
- [Phase 00.9 Targeted Adversarial Finding Remediation Report](SERVIQ_PHASE_00_9_REMEDIATION_REPORT.md)
- [Phase 00.10 Independent Adversarial Audit Report (`SERVIQ-IA-00.10`)](SERVIQ_PHASE_00_10_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md)
- [Phase 00.11 Targeted Adversarial Remediation Report (`SERVIQ-REM-00.11`)](SERVIQ_PHASE_00_11_REMEDIATION_REPORT.md)
- [Phase 00.12 Independent Read-Only Adversarial Audit Report (`SERVIQ-IA-00.12`)](SERVIQ_PHASE_00_12_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md)
- [Phase 00.13 Targeted Surgical Remediation Report (`SERVIQ-REM-00.13`)](SERVIQ_PHASE_00_13_REMEDIATION_REPORT.md)
- [Phase 00.14 Independent Read-Only Adversarial Audit Report (`SERVIQ-IA-00.14`)](SERVIQ_PHASE_00_14_INDEPENDENT_ADVERSARIAL_AUDIT_REPORT.md)
- [Phase 00.15 Targeted Surgical Remediation Report (`SERVIQ-REM-00.15`)](SERVIQ_PHASE_00_15_REMEDIATION_REPORT.md)

---

## 21. Development Setup

> [!NOTE]
> **Pre-Implementation Stage (GOVERNANCE HOLD):**
> The repository is currently in the pre-implementation phase under HOLD pending external review and Owner resolution of `OD-01` (`Option A` vs `Option B`). Application runtime environments, dependency manifests, and database setup instructions will be established only upon formal authorization of **Phase 01 (Architecture & System Design)**.

- **Prerequisites Planned:**
  - Standard Windows 10/11 x86-64 workstation.
  - Physical RAM: 8GB minimum.
  - Dedicated GPU: Not required (0 MB VRAM).
  - External API Key for LLM Inference (`ADR-006`).

---

## 22. Testing Strategy

Serviq mandates a four-tier automated testing strategy (plus non-authoritative pre-implementation documentation checks in [`scratch/`](scratch/), strictly distinct from application `tests/` deferred until Phase 02):
1. **Unit Testing [UT]:** Deterministic testing of text chunking boundaries, RRF score calculations, token budgets, strict JCS canonicalization, and schema validation. Execution target: $\le 45\text{ seconds}$ offline for combined `[UT]`/`[IT]` mock smoke suite ($\le 60\text{s}$ CI hard timeout, `NFR-TEST-002`).
2. **Integration Testing [IT]:** Testing API routes, dual-index synchronization, transactional rollback under simulated kill-process chaos, checkpoint boundary locks, and PII redaction.
3. **Evaluation Benchmarking [EB]:** Automated execution of Tier 1 ($N=30$ smoke) and Tier 2 ($N=100$ benchmark across 6 specialized evaluation sub-suites in `docs/05`) measuring Hit@K, MRR, Context Faithfulness, Citation Precision, Abstention Accuracy, and $N=1,000$ zero-crash stress reliability (`MET-OPS-04`).
4. **End-to-End UI Testing [E2E]:** Automated browser inspection verifying agent queue loading, concurrency locking, and citation hover highlighting ($\le 50\text{ms}$ DOM render target).

---

## 23. Deployment Strategy

The deployment model is designed for lightweight, single-node or containerized execution:
- **Local Development:** Native execution on Windows with zero container overhead required during early development (`ADR-007` `$0` dev profile vs production cloud KMS/WORM boundaries explicitly separated).
- **Production Packaging (Phase 05):** Single-container Docker deployment running stateless API services with mounted persistent volumes for local embedded storage (candidate storage TBD in `ADR-002`).
- **Configuration:** Parameterized via protected ACL configs / environment setup per `NFR-SEC-001` & `ADR-007`; zero hard-coded secrets.
- **Health Monitoring:** Standardized `/health/live` (`200 ALIVE`) and `TTL=0ms` synchronous local shared-state security-gated `/health/ready` (`200 READY` vs `503 NOT_READY` within `<= 100ms`, failing closed on lock contention), initialized via exclusive `startup_coord_lock` cold-start WORM/KRL/WAL/spool reconciliation (`<= 5.0s`, while single-worker restarts into `READY` nodes sync locally) and coordinated across single-node workers (`CON-08`) via `system_runtime_state` (`ADR-002`) + shared host emergency lockout sentinel (`system_emergency_lockout.json`, where ONLY `ENOENT` means safe absent and active lockout/`CORRUPT`/`UNREADABLE`/`STALE_EMERGENCY_SENTINEL_PRESENT` ALL fail closed `503 NOT_READY`, `FR-ADM-002`, `NFR-AVAIL-002`).

---

## 24. Known Limitations

- **English Only (MVP):** Phase 01 MVP supports English documentation and customer inquiries only.
- **Digital Documents Only:** No support for scanned image PDFs requiring optical character recognition (OCR) due to CPU/RAM limits.
- **Single-Organization Scope (`ASM-07`):** MVP deploys for a single organization (`SERVIQ_ORG_ID` namespace reservation); multi-tenant SaaS partitioning is deferred to Post-MVP (`v1.3`).
- **100% HITL Dispatch Gate (MVP):** MVP prohibits unchecked autonomous customer auto-replies (`docs/04`).
- **External Network Dependency:** Requires internet connectivity for external LLM inference (`ADR-006`) and external WORM checkpoints (`ADR-007`); prolonged `>= 60m` WORM outage pauses state-changing writes (`HTTP 503`).

---

## 25. Future Improvements

- **Post-MVP (v1.1):** OCR pipeline for scanned support documents via lightweight Tesseract.
- **Post-MVP (v1.2):** Enterprise Single Sign-On (SAML/Okta) and multi-lingual cross-language RAG.
- **Post-MVP (v1.3):** Multi-tenant database partitioning and Graph-RAG knowledge graphs.
- **Post-MVP (v2.0):** Real-time voice/telephony support and automated transactional agent workflows.

---

## 26. Permanent Documentation Maintenance Policy

Documentation is maintained in strict lockstep with codebase reality according to [docs/10_documentation_maintenance_policy.md](docs/10_documentation_maintenance_policy.md):
- Project status and roadmaps must be updated at each phase boundary.
- Technology stacks must remain `TBD` until formal ADRs are approved.
- Metrics must remain `Target Thresholds` until empirically measured in Phase 04.
- Incomplete features must never be presented as completed.

---

## 27. Contribution Guidelines

Contributions follow strict engineering quality gates:
1. All changes must map to existing Functional (`FR-*`) or Non-Functional (`NFR-*`) requirements.
2. Any new feature must update the Requirements Traceability Matrix (`docs/08_traceability_matrix.md`).
3. Code must adhere to strict type checking and zero lint errors.
4. Test coverage must meet or exceed the 85% baseline.

---

## 28. License

**License: TBD (To Be Decided in Phase 01)**  
An appropriate open-source or commercial license will be selected during Phase 01 architecture design.

---

## 29. Author & Project Attribution

- **Project Codename:** Serviq
- **Product Category:** AI Support Operations Platform
- **Engineering Lead:** Multidisciplinary Engineering Team (Principal Architect, Senior AI Engineer, Technical Documentation Specialist, AppSec Reviewer, Repository Maintainer)
- **Development Environment:** Windows 10/11 | 8GB RAM | CPU-Only | Solo Developer
