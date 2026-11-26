# SERVIQ: AI Support Operations Platform
## Document 04: Scope & Operational Boundaries Specification

**Document Identifier:** SERVIQ-DOC-04-SCOPE  
**Version:** 1.4.0-REMEDIATED  
**Status:** Remediated for Phase 00.13 Targeted Surgical Remediation (`SERVIQ_ORG_ID` Internal Punctuation & Delimiter Clarity)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (Principal Architect, Senior PM, QA Architect)

---

### 1. Scope Governance & Feasibility Philosophy

To ensure high engineering quality, deterministic verification, and realistic execution for a **solo developer operating in an 8GB RAM Windows environment without a dedicated GPU**, Serviq enforces strict, unambiguous operational boundaries.

Features that inflate infrastructure complexity without advancing the core engineering mission—**Hybrid RAG, Citation Verification, Cite-or-Abstain, HITL Workflows, and AI Evaluation**—are explicitly deferred or excluded.

---

### 2. In-Scope: Minimum Viable Product (MVP Baseline)

The MVP scope encompasses the minimal end-to-end functionality required to operate a reliable, evidence-grounded AI support operations platform:

#### 2.1 Knowledge Ingestion & Hybrid Search
- Support for plain text (.txt), Markdown (.md), and standard text PDF (.pdf) documents up to 15MB.
- Deterministic text extraction, sanitization, and PII redaction.
- Structural semantic chunking (target 300-600 tokens with 50-100 token overlap) with character offset preservation.
- Local, CPU-efficient dual indexing:
  - Dense vector representations (using an external embedding API or lightweight CPU-optimized local embeddings).
  - Sparse lexical index (BM25 algorithm with stemming and stop-word filtering).
- Reciprocal Rank Fusion (RRF) combining dense and sparse search rankings into a single candidate set.

#### 2.2 Grounded Generation & Citation Verification
- Structured prompt context assembly with token budget capping ($\le 2,000$ tokens).
- Evidence-constrained LLM generation (via external LLM API) emitting bracketed citation markers.
- Deterministic citation verification:
  - Provenance check: Verifying that cited chunk IDs exist in the active prompt context.
  - Attribution check: Sentence-level token and entity overlap / entailment verification against source chunk text.
- Formal Cite-or-Abstain protocol: Automatic generation of structured abstention responses when retrieval fails, context is insufficient, or citations are ungrounded.

#### 2.3 Ticket Management & Human-in-the-Loop (HITL) Workbench
- Canonical eight-state ticket lifecycle (`NEW`, `ANALYZING`, `AWAITING_AGENT_REVIEW`, `AGENT_APPROVED`, `DISPATCHED`, `RESOLVED`, `CLOSED`, `ESCALATED`), plus agent concurrency lock lease (`locked_by_agent_id`, `lock_expires_at`, 5-minute TTL on `AWAITING_AGENT_REVIEW`).
- Automated category and urgency tagging (P1 through P4).
- Web-based Agent Workbench interface:
  - Prioritized ticket review queue with AI confidence badges.
  - Side-by-side evidence viewer with interactive citation click/hover highlighting (`<= 50ms` DOM render target).
  - Agent actions: 1-click Approve, In-place Edit & Approve, Reject with structured feedback, and Escalate.
- Append-only HMAC-chained audit logging (`NFR-SEC-004`, conditional Profile A/B WAL durability per `ADR-002`) recording `PS-DEK`-encrypted AI drafts, final agent messages, and edit diffs bound via structured JCS `AAD` and `ciphertext_sha256`.

#### 2.4 Offline & Automated Evaluation Framework
- Standalone CLI/script evaluation test runner (`CON-05` tool TBD in `ADR-001`).
- Two-Tier Golden Dataset architecture: Tier 1 Local CI Smoke Suite ($N=30$ queries, $\le 45\text{s}$ target / $\le 60\text{s}$ hard cap) and Tier 2 Production Benchmark Suite ($N=100$ queries across 8 mutually exclusive archetypes), plus dedicated claim/stress/red-team sub-suites (`docs/05`).
- Automated metric calculation:
  - Retrieval: Hit@3, Hit@5, MRR.
  - Generation: Context Faithfulness, Hallucination Rate.
  - Citation: Citation Precision, Citation Validity.
  - Abstention: Abstention Accuracy on unanswerable test cases.
- Generation of Markdown and JSON evaluation reports.

#### 2.5 Observability & Administration
- Structured JSON logging with unified `correlation_id` across all pipeline stages.
- System diagnostic endpoints (`/health/live`, `/health/ready`).
- Centralized configuration via environment variables.

---

### 3. Out-of-Scope for MVP (Post-MVP Roadmap)

The following capabilities represent valuable enterprise enhancements that are intentionally scheduled for future project iterations (Phase 05+):

| Capability / Feature | Target Phase | Strategic Justification for Post-MVP Deferral |
| :--- | :---: | :--- |
| **Enterprise SSO / SCIM (SAML, Okta, Azure AD)** | Post-MVP (v1.2) | Standard role-based JWT/token authentication satisfies core MVP needs without introducing heavy third-party identity provider complexity. |
| **Multi-Tenant SaaS Isolation** | Post-MVP (v1.3) | Serviq MVP focuses on single-organization deployment (`SERVIQ_ORG_ID` RE2-portable slug `^[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?$`, `1..63` chars, zero leading/trailing `-`/`_`, zero `"::"` or `"/"` delimiters, internal `-`/`_` permitted, per `ASM-07`). Multi-tenant database partitioning and cross-tenant isolation rules are deferred to `v1.3` (`org_id` JCS field isolation preserves clean upgrade path). |
| **OCR for Scanned / Image PDFs** | Post-MVP (v1.1) | Requires heavy Tesseract/OCR libraries that consume excessive CPU/RAM on an 8GB machine; MVP restricts ingestion to digital text documents. |
| **Audio / Telephony Voice Support** | Post-MVP (v2.0) | Real-time speech-to-text (Whisper) and telephony gateways (Twilio) require GPU resources and complex streaming WebRTC infrastructure. |
| **Multi-Lingual Cross-Language RAG** | Post-MVP (v1.2) | Translation layers and cross-lingual embedding models introduce evaluation complexity; MVP targets English documentation. |
| **Autonomous Action Execution (e.g., executing Stripe refunds)** | Post-MVP (v2.0) | High-risk financial/database mutations require advanced transactional agent frameworks; MVP focuses strictly on conversational support, triage, and draft recommendations. |
| **Graph-RAG / Knowledge Graph Triples** | Post-MVP (v1.3) | Extracting entity triples and maintaining a Neo4j graph database requires substantial memory and computational overhead unsuitable for an 8GB RAM host. |

---

### 4. Explicitly Excluded Functionality (Will Never / Not Build)

To protect system integrity, security, and developer bandwidth, the following are permanently excluded from Serviq's product scope:

1. **Unchecked Autonomous Customer Auto-Reply:**
   - *Exclusion:* In the MVP baseline, Serviq enforces a **100% Human-in-the-Loop (HITL)** dispatch gate and **never** dispatches an AI-generated answer directly to a customer without human agent review (`US-CUST-001` covers draft readiness for agent approval). Any future autonomous dispatch mode remains strictly Post-MVP behind an explicit enterprise policy with a $\ge 99.5\%$ confidence bar.
2. **Unconstrained Web Browsing / Internet Scraping:**
   - *Exclusion:* The platform will not allow the LLM to browse the live internet or scrape random external websites during answer generation. Answers must be strictly quarantined to the ingested organizational knowledge base.
3. **Local Fine-Tuning of 70B+ Parameter LLMs:**
   - *Exclusion:* Model training and local parameter fine-tuning are strictly prohibited due to the zero-GPU and 8GB RAM hardware constraint. All generation is accomplished via parameter-frozen retrieval prompting using external LLM APIs.
4. **General-Purpose Open-Domain Chatbot Personas:**
   - *Exclusion:* Serviq is not a conversational companion, coding IDE assistant, or creative writer. It rejects open-domain chit-chat (e.g., "Write a poem about dogs") and immediately abstains or redirects to support topics.
5. **Direct Customer Modification of Knowledge Base:**
   - *Exclusion:* End-customers cannot upload, modify, or suggest edits to the knowledge base. Ingestion is strictly restricted to authenticated Administrators.

---

### 5. Scope Traceability & Constraint Verification

```mermaid
graph TD
    subgraph Constraints["Hardware & Environment Constraints"]
        C1["8GB RAM Host"]
        C2["Zero Dedicated GPU"]
        C3["Solo Developer"]
        C4["Windows Development Environment"]
    end

    subgraph MVPScope["In-Scope MVP Capabilities"]
        M1["Lightweight Dual Indexing (Dense + BM25)"]
        M2["External LLM Generation API"]
        M3["Deterministic Citation Verifier"]
        M4["Agent HITL Workbench UI"]
        M5["Local Golden Dataset Eval Runner"]
    end

    subgraph Exclusions["Explicit Exclusions"]
        E1["No Local 70B LLMs (OOM Prevention)"]
        E2["No Live Web Scraping (Security & Determinism)"]
        E3["No Heavy OCR / Image Processing"]
        E4["No Distributed K8s / Kafka Clusters"]
    end

    C1 --> M1
    C2 --> M2
    C3 --> M4
    C4 --> M5
    C1 -.-> E1
    C2 -.-> E3
    C3 -.-> E4
```

---

### 6. Phase 00 Scope Sign-Off
The boundaries articulated above are locked for Phase 00. Any proposed additions to the MVP scope during Phase 01 architecture design must undergo a formal change control review against the 8GB RAM and solo-developer constraints.
