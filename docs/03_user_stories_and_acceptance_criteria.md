# SERVIQ: AI Support Operations Platform
## Document 03: User Stories & Acceptance Criteria Specification

**Document Identifier:** SERVIQ-DOC-03-US-AC  
**Version:** 1.2.0-REMEDIATED  
**Status:** Remediated for Phase 00.9 Review (Canonical Priority & Audit Action Enum Sync)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (Senior PM, Business Analyst, QA Architect)

---

### 1. Persona Mapping & Story Structure

This document formalizes the complete set of User Stories for Serviq across all primary personas:
- **End-Customer (CUST):** Jane Doe
- **Support Agent (AGT):** Alex Rivera (Tier 1/2)
- **Support Manager (MGR):** Marcus Vance
- **Administrator / AI Ops (ADM):** Elena Rostova

Every user story adheres to the standard format:
> *As a [Persona], I want [Capability / Action], so that [Business Benefit / Value].*

Each story includes:
- **Story Identifier:** `US-[PERSONA]-[NUMBER]`
- **Related Functional Requirements:** Traceability to `FR-*`
- **Related Non-Functional Requirements:** Traceability to `NFR-*`
- **Acceptance Criteria (Given-When-Then):** Measurable, verifiable conditions.

---

### 2. Customer User Stories (CUST)

#### US-CUST-001: Submitting an Inquiry & Grounded Resolution Workflow (MVP HITL Aligned)
- **User Story:** As an End-Customer, I want to submit a product support inquiry and receive an accurate answer backed by official documentation references reviewed by support staff, so that I receive trustworthy guidance without waiting hours for manual documentation searches.
- **Related Requirements:** `FR-TCK-001`, `FR-RET-001`, `FR-GEN-001`, `FR-CIT-001`, `FR-HITL-001`, `NFR-PERF-002`
- **Acceptance Criteria:**
  - **Scenario 1: Grounded Draft Preparation & HITL Verified Answer Delivery**
    - *Given* I have submitted a valid question regarding product configuration (e.g., "How do I configure webhook notifications?"),
    - *When* the knowledge base contains relevant, unambiguous documentation,
    - *Then* my ticket submission is acknowledged immediately and an evidence-grounded draft with clickable source citations (`[CIT:CHUNK_UUID]` rendered as doc references) is prepared in the Agent HITL Workbench within $\le 5\text{ seconds}$ (p95 $\le 4.5\text{s}$), ready for human-agent 1-click dispatch under MVP HITL governance *(or automated dispatch only if an explicit Post-MVP enterprise auto-reply policy is enabled)*.
  - **Scenario 2: Malformed Inquiry Handling**
    - *Given* I submit an empty or whitespace-only message body,
    - *When* submitting the ticket,
    - *Then* the system returns an informative client error asking for a descriptive message, without consuming RAG pipeline resources.

#### US-CUST-002: Graceful Abstention & Routing on Unknown Topics
- **User Story:** As an End-Customer, I want the system to honestly tell me if it does not know the answer rather than fabricating false information, and route my inquiry to a human specialist, so that I never follow incorrect instructions that damage my account or product setup.
- **Related Requirements:** `FR-ABS-001`, `FR-TCK-001`, `NFR-REL-001`
- **Acceptance Criteria:**
  - **Scenario 1: Off-Topic / Uncovered Knowledge Query**
    - *Given* I submit an inquiry about a topic completely unmentioned in the organization's knowledge base (e.g., "Does Serviq support integration with legacy AS/400 mainframes?"),
    - *When* the retrieval engine finds zero chunks exceeding the relevance threshold,
    - *Then* the system delivers an explicit abstention response: *"Our verified documentation does not currently contain guidance for AS/400 mainframes. We have routed your inquiry to our senior technical support team for personalized assistance."*
    - *And* the ticket status is updated to `AWAITING_AGENT_REVIEW` with canonical urgency `P2-High` (`FR-TCK-002`) and abstention flag `abstention_reason = NO_RETRIEVAL_MATCH`.

#### US-CUST-003: Multi-Turn Inquiry Threading
- **User Story:** As an End-Customer, I want to reply to an ongoing ticket with follow-up questions without repeating all my previous context, so that the conversation feels continuous and natural.
- **Related Requirements:** `FR-CONV-001`, `FR-TCK-001`, `NFR-PERF-002`
- **Acceptance Criteria:**
  - **Scenario 1: Follow-Up Pronoun Resolution**
    - *Given* I previously asked "Where do I find the API key in the admin console?",
    - *When* I send a follow-up message stating "It gives me an invalid token error when I test it",
    - *Then* the system contextualizes "it" as the newly generated API key and retrieves documentation specifically addressing API key invalid token errors.

#### US-CUST-004: Interactive Citation Verification
- **User Story:** As an End-Customer, I want to click on citation references in the answer to view the official source documentation snippet, so that I can verify the authenticity of the instructions.
- **Related Requirements:** `FR-CIT-003`, `NFR-ACC-001`
- **Acceptance Criteria:**
  - **Scenario 1: Citation Click Excerpt Modal**
    - *Given* a received answer displaying a canonical citation token `[CIT:CHUNK_UUID]` (rendered visually as `[1] User Settings §3.2`),
    - *When* I click on the citation badge,
    - *Then* a clean modal or tooltip opens displaying the exact verbatim excerpt from the official manual and the document last-updated date.

---

### 3. Support Agent User Stories (AGT)

#### US-AGT-001: Prioritized Agent Review Queue
- **User Story:** As a Support Agent, I want to see a clean, prioritized list of tickets requiring my review with urgency, customer wait time, and AI grounding scores visible at a glance, so that I can tackle the most critical and complex tickets first.
- **Related Requirements:** `FR-TCK-001`, `FR-TCK-002`, `FR-HITL-001`, `NFR-PERF-003`
- **Acceptance Criteria:**
  - **Scenario 1: Queue Loading and Sorting**
    - *Given* I navigate to the Agent Workbench,
    - *When* the dashboard loads,
    - *Then* all pending tickets (`AWAITING_AGENT_REVIEW`) are listed, sorted primarily by urgency (`P1-Critical` descending) and secondarily by customer wait time,
    - *And* each ticket card displays: Subject, Customer Name, Wait Time, Category Badge, and AI Grounding Badge (e.g., `98% Grounded` in green, `Low Grounding` in amber).
  - **Scenario 2: Ticket Concurrency Locking**
    - *Given* another agent is already viewing Ticket #1042,
    - *When* I attempt to open Ticket #1042,
    - *Then* the UI displays a lock banner: *"Currently being reviewed by Agent Sarah (locked 2 mins ago)"*, preventing accidental double-replies.

#### US-AGT-002: Side-by-Side Evidence Inspection
- **User Story:** As a Support Agent, I want to view the AI-generated draft response side-by-side with the exact source document excerpts that were cited, so that I can verify facts within seconds without opening multiple browser tabs.
- **Related Requirements:** `FR-HITL-002`, `FR-CIT-002`, `FR-CIT-003`, `NFR-PERF-003`
- **Acceptance Criteria:**
  - **Scenario 1: Synchronized Hover and Click Highlighting**
    - *Given* I am reviewing a ticket with an AI-generated draft containing canonical citations `[CIT:CHUNK_1]` and `[CIT:CHUNK_2]`,
    - *When* I hover over or click on citation token `[CIT:CHUNK_1]`,
    - *Then* the right-hand evidence pane automatically scrolls to the cited chunk within $\le 50\text{ms}$ DOM target ($\le 100\text{ms}$ E2E ceiling) and highlights the exact matching sentence in yellow,
    - *And* the source document title and chunk version are displayed prominently.

#### US-AGT-003: Editing, Approving, and Dispatching Response Drafts
- **User Story:** As a Support Agent, I want to quickly edit the AI draft if minor wording adjustments are needed and approve it with one click, so that the customer gets an accurate, personalized response in a fraction of the usual drafting time.
- **Related Requirements:** `FR-HITL-003`, `FR-TCK-001`, `FR-OBS-002`, `NFR-PERF-003`
- **Acceptance Criteria:**
  - **Scenario 1: Unmodified Approval**
    - *Given* an AI draft that is 100% accurate and well-phrased,
    - *When* I click "Approve & Send",
    - *Then* the response is dispatched to the customer within 500ms,
    - *And* the ticket transitions to `DISPATCHED`, and the audit log records canonical `Payload_i.action = DRAFT_APPROVED` (plus `RESPONSE_DISPATCHED`) with encrypted `edit_distance = 0` inside `payload_ciphertext` (`FR-OBS-002`).
  - **Scenario 2: Edited Approval**
    - *Given* an AI draft where I add a friendly greeting and adjust a specific parameter,
    - *When* I click "Approve & Send",
    - *Then* the final modified message is dispatched,
    - *And* the audit trail records both the original AI draft, the modified message, and the diff.

#### US-AGT-004: Rejecting Defective Drafts with Feedback
- **User Story:** As a Support Agent, I want to reject a draft that failed to answer the customer's question and provide a structured reason, so that the AI Ops team can improve retrieval and prompt engineering.
- **Related Requirements:** `FR-HITL-003`, `FR-OBS-002`, `FR-EVAL-001`
- **Acceptance Criteria:**
  - **Scenario 1: Draft Rejection Workflow**
    - *Given* an AI draft that completely misunderstood a technical nuance,
    - *When* I click "Reject Draft",
    - *Then* a modal prompts me to select a failure reason (e.g., `IRRELEVANT_CONTEXT`, `FACTUALLY_INCORRECT`, `WRONG_PRODUCT_VERSION`) with optional notes,
    - *And* upon submission, the draft is cleared, a blank reply editor opens for manual composition, and the rejection event is stored in the feedback database.

#### US-AGT-005: Escalating Critical or Novel Issues
- **User Story:** As a Support Agent, I want to escalate a ticket to Tier-2 Engineering or Product teams with pre-populated AI analysis, so that complex technical issues receive specialized attention without starting from scratch.
- **Related Requirements:** `FR-HITL-003`, `FR-TCK-001`, `FR-TCK-002`
- **Acceptance Criteria:**
  - **Scenario 1: Escalation Execution**
    - *Given* a ticket identified as a newly discovered system bug,
    - *When* I click "Escalate", select team `Engineering_Core`, and enter an escalation note,
    - *Then* the ticket status transitions to `ESCALATED`,
    - *And* the full AI retrieval summary, customer conversation, and internal notes are bundled into the escalation payload.

---

### 4. Support Manager User Stories (MGR)

#### US-MGR-001: Operational Dashboard & SLA Oversight
- **User Story:** As a Support Manager, I want a real-time operational dashboard displaying incoming ticket volume, average resolution time, AI draft adoption rate, and SLA breach risks, so that I can balance staffing and ensure SLA targets are met.
- **Related Requirements:** `FR-TCK-001`, `FR-OBS-001`, `FR-OBS-002`, `NFR-PERF-003`
- **Acceptance Criteria:**
  - **Scenario 1: Metric Card Rendering**
    - *Given* I open the Manager Dashboard,
    - *When* the page loads,
    - *Then* the system displays: Active Queue Size, Average Handling Time (AHT) over the last 24h, AI Acceptance Rate (% of drafts approved without total rejection), and Tickets at Risk of SLA Breach (<30 minutes remaining).
  - **Scenario 2: Real-Time Refresh**
    - *Given* new tickets arrive or are resolved,
    - *When* the dashboard is active,
    - *Then* metrics refresh automatically or via a manual 1-click reload button within 500ms.

#### US-MGR-002: Agent Override & Modification Audit
- **User Story:** As a Support Manager, I want to review the diffs between AI drafts and final agent responses across my team, so that I can identify recurring AI inaccuracies or agent training opportunities.
- **Related Requirements:** `FR-OBS-002`, `FR-HITL-003`
- **Acceptance Criteria:**
  - **Scenario 1: Diff Audit Inspection**
    - *Given* I select a resolved ticket in the Audit View,
    - *When* I view the interaction details,
    - *Then* the UI presents a visual text diff highlighting words added (green) and removed (red) by the agent relative to the AI's generated draft.

#### US-MGR-003: Knowledge Gap Analysis via Abstention Trends
- **User Story:** As a Support Manager, I want to review aggregated reports of all queries that resulted in AI abstentions, so that I can direct the technical writing team to author missing documentation for frequent customer questions.
- **Related Requirements:** `FR-ABS-001`, `FR-OBS-001`
- **Acceptance Criteria:**
  - **Scenario 1: Unanswered Query Clustering**
    - *Given* 50 tickets resulted in abstentions over the past week,
    - *When* I navigate to the "Knowledge Gaps" report,
    - *Then* the system lists top ungrounded customer query topics grouped by similarity, showing query frequency and date first encountered.

---

### 5. Administrator / AI Ops User Stories (ADM)

#### US-ADM-001: Document Ingestion, Versioning & Re-Indexing
- **User Story:** As an Administrator / AI Ops Engineer, I want to upload new and updated documentation files (Markdown, TXT, PDF) and have them automatically chunked, embedded, and dual-indexed into dense and lexical stores, so that the support platform always reflects current product truth.
- **Related Requirements:** `FR-KBM-001`, `FR-KBM-002`, `FR-ING-001`, `FR-ING-002`, `FR-ING-003`, `NFR-PERF-004`, `NFR-RES-001`
- **Acceptance Criteria:**
  - **Scenario 1: Document Upload and Processing**
    - *Given* I upload a 10-page PDF product manual via the Admin Console,
    - *When* the ingestion pipeline executes,
    - *Then* text is parsed, chunked into ~400 token segments with 60 token overlap, dense vectors and BM25 tokens are generated, and a confirmation summary displays: *"Document ingested: 28 chunks created, 0 errors"*.
  - **Scenario 2: Updated Version Handling**
    - *Given* I re-upload an updated version of an existing document,
    - *When* ingestion completes,
    - *Then* the document version increments to `v2`, old chunks are deactivated, and new chunks are indexed without requiring a full system restart.

#### US-ADM-002: Automated Golden Benchmark Execution
- **User Story:** As an AI Ops Engineer, I want to execute an automated evaluation test runner against a versioned Golden Dataset of query-context-answer pairs, so that I can scientifically verify that retrieval and generation accuracy meet quality bars before deploying configuration changes.
- **Related Requirements:** `FR-EVAL-001`, `FR-EVAL-002`, `NFR-TEST-002`, `NFR-RES-001`
- **Acceptance Criteria:**
  - **Scenario 1: Benchmark Execution and Scorecard Generation**
    - *Given* an evaluation test suite with 30 golden test cases,
    - *When* I trigger the evaluation runner via CLI command,
    - *Then* the runner processes all 30 Tier 1 smoke-test cases within $\le 45\text{ seconds}$ target ($\le 60\text{s}$ CI hard timeout, aligned with `NFR-TEST-002`) on the 8GB RAM host machine,
    - *And* outputs a Markdown and JSON report showing: Hit@3, Hit@5, MRR, Context Faithfulness, Citation Precision, and Abstention Accuracy.

#### US-ADM-003: Operational Threshold & Retrieval Parameter Tuning
- **User Story:** As an AI Ops Engineer, I want to adjust operational hyperparameters (e.g., dense vs. sparse fusion weights, minimum confidence threshold $\tau_{conf}$, Top-$K$ limit) via environment configuration, so that I can calibrate the cite-or-abstain tradeoff without recompiling code.
- **Related Requirements:** `FR-RET-002`, `FR-RET-003`, `FR-ABS-001`, `FR-ADM-001`
- **Acceptance Criteria:**
  - **Scenario 1: Configuration Hot-Reloading / Env Variable Adoption**
    - *Given* I update `SERVIQ_CONFIDENCE_THRESHOLD=0.80` in the environment configuration,
    - *When* the application starts or reloads configuration,
    - *Then* the RAG verification engine applies the new 0.80 cutoff to subsequent queries, and logs the updated threshold at startup.

#### US-ADM-004: Pipeline Trace Inspection & Diagnostic Health
- **User Story:** As an AI Ops Engineer, I want to view detailed execution traces for any given ticket transaction—including raw search scores, prompt tokens, external LLM latency, and citation verification checks—so that I can rapidly debug edge-case failures.
- **Related Requirements:** `FR-OBS-001`, `FR-ADM-002`, `NFR-PERF-001`, `NFR-PERF-002`
- **Acceptance Criteria:**
  - **Scenario 1: Trace Lookup by Correlation ID**
    - *Given* a reported issue on Ticket #1089 with correlation ID `trace-99a-bc`,
    - *When* I query the diagnostic trace log,
    - *Then* the system returns the complete step-by-step telemetry: Dense search duration (42ms), Sparse search duration (18ms), RRF score breakdown, assembled prompt tokens (1,450 tokens), LLM generation time (1,820ms), and citation verification result (`PASS`, 2/2 citations verified).

---

### 6. User Story Summary & Persona Coverage

| Persona | Story Count | Must Have (M) | Should Have (S) | Total Acceptance Criteria Scenarios |
| :--- | :---: | :---: | :---: | :---: |
| **End-Customer (CUST)** | 4 | 4 | 0 | 5 |
| **Support Agent (AGT)** | 5 | 5 | 0 | 7 |
| **Support Manager (MGR)** | 3 | 3 | 0 | 5 |
| **Administrator / AI Ops (ADM)** | 4 | 4 | 0 | 6 |
| **Total** | **16** | **16** | **0** | **23** |
