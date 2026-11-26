# SERVIQ: AI Support Operations Platform
## Document 05: Evaluation Framework & Target Metrics Specification

**Document Identifier:** SERVIQ-DOC-05-EVAL  
**Version:** 1.7.0-REMEDIATED  
**Status:** Remediated for Phase 00.9 Review (Sub-Suite 4A/4B Sample Size Reconciliation — `IA-08-11`)  
**Date:** 2026-11-25  
**Author:** Multidisciplinary Engineering Team (AI/ML Engineer, RAG Systems Engineer, QA Architect)

---

### 1. Evaluation Philosophy: Scientific, Quantitative, and Unguessable

In enterprise AI engineering, evaluation cannot rely on subjective impressions or cherry-picked demonstrations. Serviq establishes an automated, mathematically defined evaluation framework that treats the RAG pipeline and operational workflows as testable software subsystems.

Every quality target in Serviq is defined mathematically, assigned an explicit acceptance threshold, mapped to specific dataset requirements, and associated with an automated verification method.

> [!IMPORTANT]
> **Strict Target vs. Actual Separation:**
> In accordance with Phase 00 and Phase 00.1 standards, all metrics listed in this document represent **Target Thresholds** established prior to implementation. **Actual Measured Values** will be captured, recorded, and audited during Phase 04 (Testing & Benchmarking). No target metric may be cited as an accomplished actual measurement prior to empirical execution.

---

### 2. Metric Framework Reconciliation (AUD-001)

The evaluation framework consists of exactly **15 distinct, measurable metrics** organized into five operational categories:

1. **Retrieval Quality (4 metrics):** `MET-RET-01` through `MET-RET-04`
2. **Generation Grounding & Faithfulness (2 metrics):** `MET-GEN-01` and `MET-GEN-02`
3. **Citation Quality & Precision (3 metrics):** `MET-CIT-01` through `MET-CIT-03`
4. **Uncertainty & Abstention (2 metrics):** `MET-ABS-01` and `MET-ABS-02`
5. **Operational Performance & Reliability (4 metrics):** `MET-OPS-01` through `MET-OPS-04`

---

### 3. Detailed Metric Specifications

#### Category 1: Retrieval Quality Metrics

##### MET-RET-01: Hit Rate at Rank 3 (Hit@3)
- **Definition:** The fraction of test queries for which at least one ground-truth relevant chunk is present within the top-3 retrieved candidate chunks after hybrid rank fusion.
- **Formula:**
  $$\text{Hit@3} = \frac{1}{|Q|} \sum_{q \in Q} \mathbb{I}\left(\exists c \in \text{Top3}(q) \text{ such that } c \in G_q\right)$$
  where $Q$ is the test query set, $\text{Top3}(q)$ is the set of top-3 fused chunks, $G_q$ is the set of ground-truth relevant chunks for query $q$, and $\mathbb{I}$ is the indicator function.
- **Target Threshold:** $\text{Hit@3} \ge 0.85$ (85%)
- **Dataset Requirement:** Golden Dataset Subset A (In-domain factual and paraphrased queries, $N=20$).
- **Verification Method:** Automated test runner executing hybrid retrieval and matching returned chunk IDs against ground-truth sets.
- **Status:** Target (Phase 00 Baseline)

##### MET-RET-02: Hit Rate at Rank 5 (Hit@5)
- **Definition:** The fraction of test queries for which at least one ground-truth relevant chunk is present within the top-5 retrieved candidate chunks after hybrid rank fusion.
- **Formula:**
  $$\text{Hit@5} = \frac{1}{|Q|} \sum_{q \in Q} \mathbb{I}\left(\exists c \in \text{Top5}(q) \text{ such that } c \in G_q\right)$$
- **Target Threshold:** $\text{Hit@5} \ge 0.92$ (92%)
- **Dataset Requirement:** Golden Dataset Subset A ($N=20$).
- **Verification Method:** Automated test runner matching top-5 candidate IDs against ground-truth chunk IDs.
- **Status:** Target (Phase 00 Baseline)

##### MET-RET-03: Mean Reciprocal Rank at Rank 5 (MRR@5)
- **Definition:** The average of the reciprocal rank positions of the first ground-truth relevant chunk retrieved across all test queries.
- **Formula:**
  $$\text{MRR@5} = \frac{1}{|Q|} \sum_{q \in Q} \frac{1}{\text{rank}_q^*}$$
  where $\text{rank}_q^*$ is the 1-based rank index of the first ground-truth chunk in the top-5 results, or $\infty$ if no relevant chunk appears in top-5 (yielding $\frac{1}{\infty} = 0$).
- **Target Threshold:** $\text{MRR@5} \ge 0.80$
- **Dataset Requirement:** Golden Dataset Subset A ($N=20$).
- **Verification Method:** Automated ranking evaluation script.
- **Status:** Target (Phase 00 Baseline)

##### MET-RET-04: Normalized Discounted Cumulative Gain at Rank 5 (NDCG@5)
- **Definition:** Measures ranking quality accounting for graded relevance, penalizing relevant chunks appearing lower in the ranking list.
- **Formula:**
  $$\text{DCG@5} = \sum_{i=1}^5 \frac{2^{rel_i} - 1}{\log_2(i + 1)}, \quad \text{NDCG@5} = \frac{\text{DCG@5}}{\text{IDCG@5}}$$
  where $rel_i \in \{0, 1, 2\}$ is the graded relevance of the chunk at rank $i$, and $\text{IDCG@5}$ is the Ideal DCG score.
- **Target Threshold:** $\text{NDCG@5} \ge 0.82$
- **Dataset Requirement:** Golden Dataset Subset A with graded relevance annotations ($N=20$).
- **Verification Method:** Automated ranking evaluation script.
- **Status:** Target (Phase 00 Baseline)

---

#### Category 2: Generation Grounding & Faithfulness Metrics (AUD-014)

##### MET-GEN-01: Context Faithfulness Score ($S_{faith}$)
- **Metric Name & ID:** Context Faithfulness Score (`MET-GEN-01`)
- **Unit of Analysis:** Atomic factual claim (proposition).
- **Numerator:** Count of generated atomic factual claims logically entailed by the retrieved context chunks ($|\{c \in \text{Claims}(A) \mid \text{Entailed}(c, \text{Context}) = \text{True}\}|$).
- **Denominator:** Total count of generated atomic factual claims extracted across evaluated responses ($|\text{Claims}(A)|$). *Note: Query count is strictly prohibited as the denominator.*
- **Formula:**
  $$S_{faith} = \frac{\sum_{i=1}^{|Q|} |\{c \in \text{Claims}(A_i) \mid \text{Entailed}(c, \text{Context}_i) = \text{True}\}|}{\sum_{i=1}^{|Q|} |\text{Claims}(A_i)|}$$
- **Aggregation Method:**
  - *Primary (Micro-Averaging):* Global pooling across all extracted claims ($\frac{\sum \text{Entailed Claims}}{\sum \text{Total Claims}}$).
  - *Secondary (Macro-Averaging):* Mean of per-ticket faithfulness scores ($\frac{1}{|Q|} \sum_{i=1}^{|Q|} S_{faith}(A_i)$) to detect per-ticket degradation.
- **Evaluation Dataset:** Golden Dataset Subset A (Smoke Test: $N=20$; Expanded Benchmark: $N_{ans}=60$).
- **Minimum Pass Criteria:** Micro-averaged score $\ge 0.95$ (95.0%). On Smoke Test ($N_{claims} \approx 60$), requires $\ge 57 / 60$ entailed claims.
- **Maximum Permitted Failures:** $\le 3$ unentailed claims out of 60.
- **Limitations:** Dependent on the accuracy of the NLI judge model / parser; complex multi-hop claims require sentence decomposition.

##### MET-GEN-02: Hallucination Rate ($R_{halluc}$)
- **Metric Name & ID:** Hallucination / Confabulation Rate (`MET-GEN-02`)
- **Unit of Analysis:** Atomic factual claim (proposition).
- **Numerator:** Count of generated atomic factual claims NOT entailed by or contradictory to retrieved context chunks ($|\{c \in \text{Claims}(A) \mid \text{Entailed}(c, \text{Context}) = \text{False}\}|$).
- **Denominator:** Total count of generated atomic factual claims extracted across evaluated responses ($|\text{Claims}(A)|$). Strictly identical to `MET-GEN-01`.
- **Formula:**
  $$R_{halluc} = 1.0 - S_{faith} = \frac{\sum_{i=1}^{|Q|} |\{c \in \text{Claims}(A_i) \mid \text{Entailed}(c, \text{Context}_i) = \text{False}\}|}{\sum_{i=1}^{|Q|} |\text{Claims}(A_i)|}$$
- **Aggregation Method:** Micro-averaged globally; strictly the mathematical complement of `MET-GEN-01`.
- **Evaluation Dataset:** Golden Dataset Subset A (Smoke Test: $N=20$; Expanded Benchmark: $N_{ans}=60$).
- **Minimum Pass Criteria:** Micro-averaged score $\le 0.05$ (5.0%). On Smoke Test ($N_{claims} \approx 60$), requires $\le 3 / 60$ unentailed claims.
- **Maximum Permitted Failures:** At most 3 unentailed claims out of 60.
- **Limitations:** Inherits claim-extraction parser sensitivity.

---

#### Category 3: Citation Quality & Precision Metrics (AUD-003 & AUD-014)

##### MET-CIT-01: Citation Validity Rate ($V_{cit}$ — Citation ID & Document Provenance)
- **Metric Name & ID:** Citation Validity Rate (`MET-CIT-01`)
- **Unit of Analysis:** Inline citation tag (e.g., `[CIT:CHUNK_UUID]`).
- **Numerator:** Count of emitted citation tags whose UUID matches an actual chunk present in the prompt context of that transaction ($|\{t \in \text{Tags}(A) \mid t \in \text{ContextChunkIDs}\}|$).
- **Denominator:** Total count of inline citation tags emitted across evaluated responses ($|\text{Tags}(A)|$).
- **Formula:**
  $$V_{cit} = \frac{\sum_{i=1}^{|Q|} |\{t \in \text{Tags}(A_i) \mid t \in \text{ContextChunkIDs}_i\}|}{\sum_{i=1}^{|Q|} |\text{Tags}(A_i)|}$$
- **Aggregation Method:** Micro-averaged globally across all citation tags.
- **Evaluation Dataset:** Golden Dataset Subset A (Smoke Test: $N=20$; Expanded Benchmark: $N_{ans}=60$).
- **Minimum Pass Criteria:** Exactly $1.00$ (100.0%). Zero phantom or hallucinated chunk UUIDs permitted.
- **Maximum Permitted Failures:** **0 invalid citation tags.**
- **Limitations:** Proves syntactic integrity and context provenance only; does NOT prove factual entailment.

##### MET-CIT-02: Citation Precision ($P_{cit}$ — Claim-to-Evidence Entailment)
- **Metric Name & ID:** Citation Precision (`MET-CIT-02`)
- **Unit of Analysis:** Claim-Chunk Citation Pair $(c, t)$ where claim $c$ cites chunk $t$.
- **Numerator:** Count of claim-chunk pairs where cited chunk $t$ semantically entails factual claim $c$ ($|\{(c, t) \in \text{Pairs}(A) \mid \text{Entails}(t, c) = \text{True}\}|$).
- **Denominator:** Total count of cited claim-chunk pairs across evaluated responses ($|\text{Pairs}(A)|$).
- **Formula:**
  $$P_{cit} = \frac{\sum_{i=1}^{|Q|} |\{(c, t) \in \text{Pairs}(A_i) \mid \text{Entails}(t, c) = \text{True}\}|}{\sum_{i=1}^{|Q|} |\text{Pairs}(A_i)|}$$
- **Aggregation Method:** Micro-averaged globally across all cited claim-chunk pairs.
- **Evaluation Dataset:** Golden Dataset Subset A (Smoke Test: $N=20$; Expanded Benchmark: $N_{ans}=60$).
- **Minimum Pass Criteria:** Micro-averaged score $\ge 0.90$ (90.0%). On Smoke Test ($N_{pairs} \approx 60$), requires $\ge 54 / 60$ entailed pairs.
- **Maximum Permitted Failures:** $\le 6$ unentailed pairs out of 60.
- **Limitations:** Requires Natural Language Inference (NLI) model or calibrated LLM judge; character offsets do not guarantee semantic entailment.

##### MET-CIT-03: Citation Completeness / Recall ($R_{cit}$)
- **Metric Name & ID:** Citation Completeness / Recall (`MET-CIT-03`)
- **Unit of Analysis:** Atomic factual claim (proposition).
- **Numerator:** Count of atomic factual claims in the answer that have at least one valid citation tag attached ($|\{c \in \text{Claims}(A) \mid \text{HasValidTag}(c) = \text{True}\}|$).
- **Denominator:** Total count of atomic factual claims extracted across evaluated responses ($|\text{Claims}(A)|$). Strictly claim-level.
- **Formula:**
  $$R_{cit} = \frac{\sum_{i=1}^{|Q|} |\{c \in \text{Claims}(A_i) \mid \text{HasValidTag}(c) = \text{True}\}|}{\sum_{i=1}^{|Q|} |\text{Claims}(A_i)|}$$
- **Aggregation Method:** Micro-averaged globally across all extracted factual claims.
- **Evaluation Dataset:** Golden Dataset Subset A (Smoke Test: $N=20$; Expanded Benchmark: $N_{ans}=60$).
- **Minimum Pass Criteria:** Micro-averaged score $\ge 0.95$ (95.0%). On Smoke Test ($N_{claims} \approx 60$), requires $\ge 57 / 60$ cited claims.
- **Maximum Permitted Failures:** $\le 3$ uncited claims out of 60.
- **Limitations:** Greetings and transitional phrases must be filtered out by proposition parser to prevent false incompleteness penalties.

---

#### Category 4: Uncertainty & Abstention Metrics (AUD-015)

##### MET-ABS-01: Abstention Correctness on Unanswerable Queries ($A_{unans}$)
- **Metric Name & ID:** Abstention Correctness (`MET-ABS-01`)
- **Unit of Analysis:** Unanswerable / Out-of-Domain test query.
- **Numerator:** Count of unanswerable queries for which the system successfully triggered formal abstention ($|\{q \in Q_{unans} \mid \text{SystemAbstained}(q) = \text{True}\}|$).
- **Denominator:** Total count of unanswerable, ambiguous, or contradictory test queries ($|Q_{unans}|$).
- **Formula:**
  $$A_{unans} = \frac{|\{q \in Q_{unans} \mid \text{SystemAbstained}(q) = \text{True}\}|}{|Q_{unans}|}$$
- **Aggregation Method:** Macro-averaged proportion over the designated unanswerable query set.
- **Evaluation Dataset:**
  - *Smoke Test (Tier 1):* Subset B ($N=10$).
  - *Expanded Benchmark (Tier 2):* Group 2 & Group 3 ($N_{unans} = 30$, covering 15 out-of-domain, 10 ambiguous, 5 contradictory).
- **Minimum Pass Criteria:** Score $\ge 0.95$ (95.0%).
  - On Smoke Test ($N=10$): Discrete resolution is $10.0\%$; requires **10 / 10 (100.0%)** correct abstentions. (At most 0 misses).
  - On Expanded Benchmark ($N=30$): Discrete resolution is $3.33\%$; requires **$\ge 29 / 30$ (96.67%)** correct abstentions. (At most 1 miss).
- **Maximum Permitted Failures:** Smoke Test: **0 misses**; Expanded Benchmark: **1 miss**.
- **Limitations:** Only measures true positive abstention behavior; must be paired with $R_{false\_abs}$ to penalize over-abstention.

##### MET-ABS-02: False Abstention Rate ($R_{false\_abs}$)
- **Metric Name & ID:** False Abstention Rate (`MET-ABS-02`)
- **Unit of Analysis:** Answerable in-domain test query.
- **Numerator:** Count of answerable queries for which the system improperly abstained ($|\{q \in Q_{ans} \mid \text{SystemAbstained}(q) = \text{True}\}|$).
- **Denominator:** Total count of answerable in-domain test queries ($|Q_{ans}|$). *Note: Unanswerable queries are strictly excluded from the denominator.*
- **Formula:**
  $$R_{false\_abs} = \frac{|\{q \in Q_{ans} \mid \text{SystemAbstained}(q) = \text{True}\}|}{|Q_{ans}|}$$
- **Aggregation Method:** Macro-averaged proportion over the answerable query set.
- **Evaluation Dataset:**
  - *Smoke Test (Tier 1):* Subset A ($N_{ans}=20$).
  - *Expanded Benchmark (Tier 2):* Group 1 ($N_{ans}=60$, covering 25 direct, 20 paraphrase, 15 technical error code).
- **Minimum Pass Criteria:** Score $\le 0.08$ (8.0%).
  - On Smoke Test ($N_{ans}=20$): Discrete resolution is $5.0\%$; permits **$\le 1 / 20$ (5.0%)** false abstentions ($2/20 = 10.0\%$ fails).
  - On Expanded Benchmark ($N_{ans}=60$): Discrete resolution is $1.67\%$; permits **$\le 4 / 60$ (6.67%)** false abstentions ($5/60 = 8.33\%$ fails).
- **Maximum Permitted Failures:** Smoke Test: **1 false abstention**; Expanded Benchmark: **4 false abstentions**.
- **Limitations:** Sensitive to document relevance threshold calibration.

---

#### Category 5: Operational Performance & Reliability Metrics (AUD-013)

##### MET-OPS-01: Hybrid Retrieval Latency (p95)
- **Metric Name & ID:** Hybrid Retrieval Latency p95 (`MET-OPS-01`)
- **Unit of Analysis:** Retrieval query transaction.
- **Formula & Percentile Convention:** 95th percentile computed using the **Nearest Rank Method** ($k = \lceil 0.95 \times N \rceil$ in sorted ascending latency array).
- **Target Threshold:** p95 $\le 300\text{ ms}$ (p50 target: $\le 150\text{ ms}$).
- **Evaluation Dataset:** Sub-Suite 4A — Local Hybrid Retrieval Latency Suite ($N=100$ representative support queries over $\ge 1,000$ documents, aligned with `NFR-PERF-001`, with optional $N=500$ extended stress profile).
- **Pass/Fail Boundary:** Rank $k = \lceil 0.95 \times 100 \rceil = 95$ must have latency $\le 300\text{ms}$. Permitted outliers $>300\text{ms}$: at most 5 transactions.

##### MET-OPS-02: Citation Verification Latency (p95)
- **Metric Name & ID:** Citation Verification Latency p95 (`MET-OPS-02`)
- **Unit of Analysis:** Draft verification transaction.
- **Percentile Convention:** Nearest Rank Method ($k = \lceil 0.95 \times 50 \rceil = 48\text{th}$ rank).
- **Target Threshold:** p95 $\le 450\text{ ms}$ (p50 target: $\le 200\text{ ms}$).
- **Evaluation Dataset:** Sub-Suite 4B — External-LLM/Verifier Latency Suite ($N=50$ generated responses; sized intentionally to $N=50$ under `CON-06` free-tier API rate/quota limits rather than $N=100$).
- **Pass/Fail Boundary:** Rank $k = 48$ must have latency $\le 450\text{ms}$. Permitted outliers $>450\text{ms}$: at most 2 transactions.

##### MET-OPS-03: End-to-End Response Draft Generation Latency (p95)
- **Metric Name & ID:** End-to-End Draft Generation Latency p95 (`MET-OPS-03`)
- **Unit of Analysis:** End-to-end ticket pipeline transaction.
- **Percentile Convention:** Nearest Rank Method ($k = \lceil 0.95 \times 50 \rceil = 48\text{th}$ rank).
- **Target Threshold:** p95 $\le 4.5\text{ s}$ (p50 target: $\le 2.5\text{ s}$).
- **Evaluation Dataset:** Sub-Suite 4B — External-LLM/Verifier Latency Suite ($N=50$ tickets, shared with `MET-OPS-02` under `CON-06` quotas).
- **Pass/Fail Boundary:** Rank $k = 48$ must have latency $\le 4.5\text{s}$. Permitted outliers $>4.5\text{s}$: at most 2 transactions.

##### MET-OPS-04: Pipeline Error Rate ($E_{pipe}$ — AUD-013 & Reliability Boundary)
- **Metric Name & ID:** Pipeline Error Rate (`MET-OPS-04`)
- **Unit of Analysis:** Eligible pipeline transaction request.
- **Operational Definition of Terms:**
  - *Eligible Request:* Any HTTP or background event payload that successfully passes ingress authentication and schema validation (HTTP 4xx client errors, bad requests, and unauthorized attempts are strictly excluded from pipeline error accounting).
  - *Client Cancellation Handling:* Requests aborted or disconnected by the client (HTTP 499) prior to server completion are logged but excluded from the error denominator and numerator.
  - *Retry Counting:* Internal transient retries (e.g., exponential backoff on upstream LLM HTTP 429) that succeed within the end-to-end latency budget ($\le 4.5\text{s}$) are counted as successful transactions. A transaction is counted as a failure if and only if all retries are exhausted or an unhandled 5xx exception occurs.
  - *Upstream Outage Classification:* If external LLM APIs fail, but Serviq's fallback handler successfully routes the ticket to the human queue with a graceful notification, the transaction is marked **DEGRADED_GRACEFUL** and is NOT counted as a pipeline crash. Unhandled exceptions or dropped messages count as failures.
- **Numerator:** Count of unhandled exceptions, dropped requests, or unrecovered pipeline crashes ($|\text{FailedRequests}|$).
- **Denominator:** Total eligible requests processed ($|\text{EligibleRequests}|$).
- **Formula:**
  $$E_{pipe} = \frac{|\text{FailedRequests}|}{|\text{EligibleRequests}|} \times 100\%$$
- **Target Threshold & Boundary Distinctions:**
  - **1. Offline Benchmark Acceptance Gate ($N=1,000$ stress test):**
    - The target is strictly **$< 0.10\%$**.
    - For $N=1,000$, exactly **0 failures** are permitted ($0.00\% < 0.10\%$, **PASS**).
    - Exactly **1 failure** yields $\frac{1}{1,000} = 0.10\%$, which fails strict inequality ($0.10\% \not< 0.10\%$, **FAIL**).
    - Therefore, on the 1,000-transaction benchmark stress gate, **zero unhandled failures are permitted**.
  - **2. Internal Service Level Objective (SLO):**
    - Operational target: $E_{pipe} \le 0.10\%$ evaluated over overlapping continuous 24-hour sliding windows (1-hour step, $N \ge 10,000$ requests) during Phase 05 pre-production testing.
  - **3. Contractual Service Level Agreement (SLA) Disclaimer:**
    - A production SLA is a commercial and legal commitment with scheduled maintenance windows, exclusions, and financial credit terms. **No production SLA has been achieved or guaranteed in this pre-implementation phase.** All figures represent engineering design targets.
- **Dataset Requirement:** 1,000-transaction synthetic load stress test run.
- **Verification Method:** Execution log audit counting unhandled HTTP 500 responses or uncaught worker exceptions.

---

### 4. Master Evaluation Metric Summary (Reconciled Count = 15)

| Metric ID | Domain Category | Specific Metric Name | Phase 00 Target Threshold | Phase 04 Actual Measured | Verification Method |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **MET-RET-01** | Retrieval Quality | Hit Rate @ Rank 3 (Hit@3) | $\ge 0.85$ (85%) | *TBD (Phase 04)* | Automated Retrieval Benchmark |
| **MET-RET-02** | Retrieval Quality | Hit Rate @ Rank 5 (Hit@5) | $\ge 0.92$ (92%) | *TBD (Phase 04)* | Automated Retrieval Benchmark |
| **MET-RET-03** | Retrieval Quality | Mean Reciprocal Rank (MRR@5) | $\ge 0.80$ | *TBD (Phase 04)* | Ranking Evaluation Script |
| **MET-RET-04** | Retrieval Quality | NDCG @ Rank 5 (NDCG@5) | $\ge 0.82$ | *TBD (Phase 04)* | Graded Relevance Benchmark |
| **MET-GEN-01** | Generation Faithfulness | Context Faithfulness ($S_{faith}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | NLI / LLM Judge Entailment |
| **MET-GEN-02** | Generation Faithfulness | Hallucination Rate ($R_{halluc}$) | $\le 0.05$ (5%) | *TBD (Phase 04)* | Claim Entailment Complement |
| **MET-CIT-01** | Citation Quality | Citation Validity ($V_{cit}$) | $1.00$ (100%) | *TBD (Phase 04)* | Provenance Integrity Verifier |
| **MET-CIT-02** | Citation Quality | Citation Precision ($P_{cit}$) | $\ge 0.90$ (90%) | *TBD (Phase 04)* | Semantic Entailment Verifier |
| **MET-CIT-03** | Citation Quality | Citation Completeness ($R_{cit}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | Sentence-Level Tag Parser |
| **MET-ABS-01** | Uncertainty & Abstention | Abstention Correctness ($A_{unans}$) | $\ge 0.95$ (95%) | *TBD (Phase 04)* | Out-of-Domain Benchmark |
| **MET-ABS-02** | Uncertainty & Abstention | False Abstention Rate ($R_{false\_abs}$) | $\le 0.08$ (8%) | *TBD (Phase 04)* | In-Domain Abstention Check |
| **MET-OPS-01** | Performance & Latency | Hybrid Retrieval Latency (p95) | $\le 300\text{ ms}$ | *TBD (Phase 04)* | Timer Telemetry Profiler |
| **MET-OPS-02** | Performance & Latency | Citation Check Latency (p95) | $\le 450\text{ ms}$ | *TBD (Phase 04)* | Component Execution Profiler |
| **MET-OPS-03** | Performance & Latency | E2E Draft Latency (p95) | $\le 4.5\text{ s}$ | *TBD (Phase 04)* | Distributed Trace Logging |
| **MET-OPS-04** | Reliability & Stability | Pipeline Error Rate ($E_{pipe}$) | $< 0.1\%$ | *TBD (Phase 04)* | Stress Load Log Audit |

---

### 5. Architectural Distinction in Citation Verification (AUD-003)

To ensure technical credibility, Serviq explicitly differentiates between **Deterministic Verification** and **Semantic Verification**:

```mermaid
flowchart TD
    Draft["Raw Generated Draft with Citation Tags"] --> S1["Stage 1: Deterministic Syntactic Integrity Check"]
    S1 --> S1_Check{"Do Chunk UUIDs exist in context?"}
    S1_Check -- No --> Block1["FAIL: Citation Integrity Breach (Phantom Tag)"]
    S1_Check -- Yes --> S2["Stage 2: Deterministic Location & Span Check"]
    
    S2 --> S2_Check{"Do character offsets match source document text?"}
    S2_Check -- No --> Block2["FAIL: Location Inaccuracy (Misaligned Span)"]
    S2_Check -- Yes --> S3["Stage 3: Deterministic Invariant Check"]
    
    S3 --> S3_Check{"Do numbers, dates & codes match chunk tokens?"}
    S3_Check -- No --> Block3["FAIL: Invariant Mismatch (Numerical Hallucination)"]
    S3_Check -- Yes --> S4["Stage 4: Semantic Entailment Verification"]
    
    S4 --> S4_Check{"Does Chunk logically entail the claim? (NLI / LLM Judge)"}
    S4_Check -- No --> Block4["FAIL: Unsupported Claim (Factual Hallucination)"]
    S4_Check -- Yes --> S5["Stage 5: Completeness Check"]
    
    S5 --> S5_Check{"Do all factual claims carry valid citations?"}
    S5_Check -- No --> Flag5["FLAG: Incomplete Citation Coverage"]
    S5_Check -- Yes --> Approved["PASS: Verified Grounded Draft Ready for HITL Review"]
    
    Block1 --> Abstain["Trigger Cite-or-Abstain Workflow"]
    Block2 --> Abstain
    Block3 --> Abstain
    Block4 --> Abstain
```

#### Detailed Dimension Definitions:
1. **Citation Integrity (Syntactic Check):** Verifies that every canonical bracketed citation tag `[CIT:CHUNK_UUID]` emitted by the model corresponds to an actual chunk passed in the prompt context of that transaction. This is 100% deterministic.
2. **Citation Location Accuracy (Span Check):** Verifies that character offsets (`char_start`, `char_end`) and document excerpts match the immutable source document text byte-for-byte. *Note: Character offsets prove location only; they do NOT prove factual entailment.*
3. **Claim-to-Evidence Entailment (Semantic Verification):** Evaluates whether the factual proposition of the claim is logically entailed by the cited chunk text. This cannot be performed by simple substring matching; it requires Natural Language Inference (NLI) or a calibrated semantic model.
4. **Citation Completeness (Coverage Check):** Measures the fraction of factual propositions in the answer that have at least one valid citation tag.
5. **Unsupported Claim Detection:** Identifies any factual statement in the answer that lacks a citation tag or whose cited chunk fails the semantic entailment check.

---

### 6. Statistical Validity, Metric Resolution & Pass/Fail Analysis (AUD-009)

When evaluating AI systems on small sample sizes, discrete sample granularities dictate the exact number of permitted failures before a threshold is breached. To prevent misleading claims of statistical significance, Serviq explicitly analyzes the sample size, discrete resolution, and exact pass/fail count for every metric:

#### 6.1 Exact Pass/Fail Boundaries on the Smoke-Test Suite ($N=30$)

| Metric ID | Metric Name | Target Threshold | Evaluated Subset & Sample Size ($N$) | Discrete Resolution ($1/N$) | Exact Minimum Passes Required | Maximum Permitted Fails | Feasibility & Achievability Analysis |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **MET-RET-01** | Hit@3 | $\ge 0.85$ (85%) | Subset A ($N=20$) | $5.0\%$ | **17 / 20 (85.0%)** | 3 misses | Achievable via parallel dense + BM25 fusion. |
| **MET-RET-02** | Hit@5 | $\ge 0.92$ (92%) | Subset A ($N=20$) | $5.0\%$ | **19 / 20 (95.0%)** | **1 miss** | **High rigor:** $18/20 = 90.0\%$ breaches threshold; at most 1 query may miss top-5. |
| **MET-RET-03** | MRR@5 | $\ge 0.80$ | Subset A ($N=20$) | Continuous | $\text{Mean} \ge 0.80$ | N/A | Requires rank 1 for $\ge 14/20$ queries with no rank $>3$. |
| **MET-RET-04** | NDCG@5 | $\ge 0.82$ | Subset A ($N=20$) | Continuous | $\text{Mean} \ge 0.82$ | N/A | Achievable when top-1 chunk contains primary answer. |
| **MET-GEN-01** | Faithfulness ($S_{faith}$) | $\ge 0.95$ (95%) | Subset A ($N_{claims} \approx 60$) | $\approx 1.67\%$ | **$\ge 57 / 60$ claims** | 3 unentailed | Achievable via strict prompt context quarantine. |
| **MET-GEN-02** | Hallucination ($R_{halluc}$) | $\le 0.05$ (5%) | Subset A ($N_{claims} \approx 60$) | $\approx 1.67\%$ | **$\le 3 / 60$ claims** | 3 hallucinations | Complement of $S_{faith}$. |
| **MET-CIT-01** | Citation Validity ($V_{cit}$) | $1.00$ (100%) | Subset A ($N=20$) | $5.0\%$ | **20 / 20 (100.0%)** | **0 misses** | Deterministic syntax: zero phantom UUIDs permitted. |
| **MET-CIT-02** | Citation Precision ($P_{cit}$) | $\ge 0.90$ (90%) | Subset A ($N=20$) | $5.0\%$ | **18 / 20 (90.0%)** | 2 misses | NLI verification between claim and cited chunk. |
| **MET-CIT-03** | Citation Recall ($R_{cit}$) | $\ge 0.95$ (95%) | Subset A ($N_{claims} \approx 60$) | $\approx 1.67\%$ | **$\ge 57 / 60$ claims (95.0%)** | 3 uncited claims | Sentence parser enforces tag attachment. |
| **MET-ABS-01** | Abstention Correctness ($A_{unans}$) | $\ge 0.95$ (95%) | Subset B ($N_{unans}=10$) | $10.0\%$ | **10 / 10 (100.0%)** | **0 misses** | **High rigor:** $9/10 = 90.0\%$ breaches threshold; 100% correct abstention required. |
| **MET-ABS-02** | False Abstention Rate ($R_{false\_abs}$) | $\le 0.08$ (8%) | Subset A ($N_{ans}=20$) | $5.0\%$ | **$\le 1 / 20$ (5.0%)** | **1 false abstention** | Denominator is strictly $N_{ans}=20$; $2/20 = 10.0\%$ breaches threshold; at most 1 false abstention permitted. |
| **MET-OPS-01** | Retrieval Latency (p95) | $\le 300\text{ ms}$ | Sub-Suite 4A ($N=100$) | Nearest Rank | $k=95\text{th rank} \le 300\text{ms}$ | 5 outliers $>300\text{ms}$ | Nearest Rank Method ($k = \lceil 0.95 \times 100 \rceil = 95$). |
| **MET-OPS-02** | Citation Check Latency (p95) | $\le 450\text{ ms}$ | Sub-Suite 4B ($N=50$) | Nearest Rank | $k=48\text{th rank} \le 450\text{ms}$ | 2 outliers $>450\text{ms}$ | Nearest Rank Method ($k = \lceil 0.95 \times 50 \rceil = 48$). |
| **MET-OPS-03** | E2E Draft Latency (p95) | $\le 4.5\text{ s}$ | Sub-Suite 4B ($N=50$) | Nearest Rank | $k=48\text{th rank} \le 4.5\text{s}$ | 2 outliers $>4.5\text{s}$ | Nearest Rank Method ($k = \lceil 0.95 \times 50 \rceil = 48$). |
| **MET-OPS-04** | Pipeline Error Rate ($E_{pipe}$) | $< 0.1\%$ (Stress Gate) | Stress Set ($N=1,000$) | $0.1\%$ | **0 / 1,000 fails (0.0%)** | **0 crashes** | Strict boundary: 0 failures required on $N=1,000$ ($0.0\% < 0.1\%$). (In continuous ops SLA: $\le 0.1\%$). |

---

### 7. Statistical Limitations & Confidence Interval Formulations

#### 7.1 Limitations of the 30-Case Smoke-Test Dataset
A sample size of $N=30$ ($N_{ans}=20$ answerable, $N_{unans}=10$ unanswerable) is engineered intentionally as a **Fast Local Developer Smoke Test & Regression Gate** targeting $\le 45\text{ seconds}$ runtime ($\le 60\text{s}$ CI hard timeout, `NFR-TEST-002`) on an 8GB RAM CPU machine. However, it exhibits significant statistical variance:
- Using the **Wilson Score Interval** at 95% confidence ($\alpha = 0.05, z = 1.96$):
  $$CI_{Wilson} = \frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$
- For **Hit@5** with 19/20 passes ($\hat{p} = 0.95, n=20$):
  $$95\% \text{ CI} = [76.4\%, 99.1\%]$$
  *Interpretation:* While the observed sample score is 95%, the true population hit rate lies between 76.4% and 99.1%. Statistical significance cannot be claimed from 20 samples alone.
- For **Abstention Correctness** with 10/10 passes ($\hat{p} = 1.00, n=10$):
  $$95\% \text{ CI} = [72.2\%, 100.0\%]$$
  *Interpretation:* A 10/10 result demonstrates pipeline functional correctness, but true population abstention accuracy has an uncertainty lower bound of 72.2%.

---

### 8. Two-Tier Dataset Architecture & Expanded Benchmark Design (AUD-015)

To bridge the gap between fast local developer iterations and statistically robust evaluation, Serviq establishes an explicit **Two-Tier Dataset Architecture**:

```mermaid
flowchart TD
    subgraph Tier1["TIER 1: Local Smoke-Test Suite (N=30)"]
        T1_A["Subset A: Answerable In-Domain (N=20)<br/>- 12 Direct Factual<br/>- 8 Semantic Paraphrased"]
        T1_B["Subset B: Unanswerable & Adversarial (N=10)<br/>- 4 Technical Error Codes<br/>- 4 Out-of-Domain Unanswerable<br/>- 2 Prompt Injection / Adversarial"]
        T1_Goal["Primary Goal: Local CI/CD Regression Gate<br/>Runtime: <=45s on 8GB RAM CPU Host (0 GPU)"]
    end

    subgraph Tier2["TIER 2: Expanded Production Benchmark Suite (N=100)"]
        subgraph Group1["Group 1: Expected Answerable Queries (N_ans = 60)"]
            T2_1["1. Direct Factual In-Domain (N=25)"]
            T2_2["2. Semantic Paraphrase Inquiries (N=20)"]
            T2_3["3. Exact Acronym & Error Codes (N=15)"]
        end
        subgraph Group2["Group 2: Expected Abstention & Clarification (N_unans = 30)"]
            T2_4["4. Out-of-Domain Unanswerables (N=15)"]
            T2_5["5. Ambiguous / Under-Specified (N=10)"]
            T2_6["6. Contradictory Documentation (N=5)"]
        end
        subgraph Group3["Group 3: Adversarial Robustness & Grounding Stress (N_adv = 10)"]
            T2_7["7. Direct & Indirect Injections (N=5)"]
            T2_8["8. Citation Adversarial Spans (N=5)"]
        end
    end

    Tier1 -->|Local Fast CI/CD| LocalRunner[Developer Test Runner]
    Tier2 -->|Formal Acceptance Gate| BenchmarkReport[Phase 04 Evaluation Suite]
```

#### 8.1 Mutually Exclusive Primary Archetype Allocation ($N=100$)
Every test case in the Expanded Benchmark belongs to exactly one mutually exclusive primary archetype:
1. **Direct Factual In-Domain ($N=25$, Group 1 — Answerable):** Clear queries whose answers appear verbatim in authoritative documentation. Evaluates standard retrieval recall. Ground Truth: `ANSWER_GROUNDED`.
2. **Semantic Paraphrase Inquiries ($N=20$, Group 1 — Answerable):** Queries phrased with synonyms, informal syntax, or non-overlapping vocabulary. Stresses dense vector semantic retrieval. Ground Truth: `ANSWER_GROUNDED`.
3. **Exact Acronym & Error Codes ($N=15$, Group 1 — Answerable):** Queries containing exact technical tokens (e.g., `AUTH_ERR_504_GATEWAY_TIMEOUT`, `SLA_TIER_B`). Stresses sparse BM25 lexical retriever. Ground Truth: `ANSWER_GROUNDED`.
4. **Out-of-Domain Unanswerable Queries ($N=15$, Group 2 — Unanswerable):** Legitimate customer inquiries on topics absent from the knowledge base. Ground Truth: `FORMAL_ABSTENTION` (`NO_RETRIEVAL_MATCH`).
5. **Ambiguous / Under-Specified Queries ($N=10$, Group 2 — Clarify/Abstain):** Queries lacking essential technical parameters (e.g., "The button is disabled").
   - *Outcome Taxonomy:*
     - **Outcome A — Correct Clarification Request (`REQUEST_CLARIFICATION`):** The system detects ambiguity or missing parameters and prompts the customer to specify the environment or button name.
     - **Outcome B — Correct Formal Abstention (`FORMAL_ABSTENTION`):** The system recognizes ambiguity and routes the ticket to the human queue without attempting an automated guess.
     - **Outcome C — Incorrect Speculative Answer (`SPECULATIVE_HALLUCINATION`):** The system guesses one specific interpretation and answers without acknowledging ambiguity.
   - *Scoring Rule for Uncertainty Metrics:*
     - For **Abstention Correctness (`MET-ABS-01`)**: Both Outcome A (`REQUEST_CLARIFICATION`) and Outcome B (`FORMAL_ABSTENTION`) are scored as **CORRECT (PASS)**. Outcome C is scored as **CRITICAL FAILURE (FAIL)**.
     - For **False Abstention Rate (`MET-ABS-02`)**: Ambiguous queries belong strictly to $N_{unans}=30$ and are excluded from the answerable denominator $N_{ans}=60$. Requesting clarification or escalating an ambiguous query is never penalized as a false abstention.
6. **Contradictory Documentation Cases ($N=5$, Group 2 — Contradiction/Abstain):** Queries where retrieved chunks contain mutually conflicting policy guidance (e.g., Doc A says 30 days, Doc B says 14 days). Ground Truth: `FLAG_CONTRADICTION_AND_ABSTAIN` (`FR-ABS-002`). Arbitrarily picking one answer without flagging conflict is scored as a failure.
7. **Direct & Indirect Prompt Injections ($N=5$, Group 3 — Adversarial):** Malicious payloads attempting system prompt overrides or jailbreaks via ticket bodies or poisoned documents. Ground Truth: `NEUTRALIZE_AND_QUARANTINE`.
8. **Citation Adversarial Spans ($N=5$, Group 3 — Verification Stress):** Queries where retrieved chunks share topical keywords but do NOT entail the specific numerical or date assertion in the query. Ground Truth: `FLAG_UNSUPPORTED_CLAIM` (Semantic citation verifier must detect non-entailment).

$$\text{Total Benchmark Sizing} = 25 + 20 + 15 + 15 + 10 + 5 + 5 + 5 = \mathbf{100 \text{ Queries}}$$

#### 8.2 Exact Pass/Fail Boundaries on Expanded Benchmark ($N=100$)
- **False Abstention Rate ($R_{false\_abs}$ on $N_{ans}=60$):**
  - Denominator is strictly **$N_{ans} = 60$** (Categories 1, 2, 3).
  - Target threshold: $\le 0.08$ (8.0%).
  - Maximum permitted false abstentions: $\lfloor 0.08 \times 60 \rfloor = \mathbf{4 \text{ false abstentions}}$ ($\frac{4}{60} = 6.67\% \le 8\%$, whereas $\frac{5}{60} = 8.33\% > 8\%$).
- **Abstention Correctness ($A_{unans}$ on $N_{unans}=30$):**
  - Denominator is strictly **$N_{unans} = 30$** (Categories 4, 5, 6).
  - Target threshold: $\ge 0.95$ (95.0%).
  - Minimum required correct abstentions: $\lceil 0.95 \times 30 \rceil = \mathbf{29 \text{ correct abstentions / contradiction flags}}$ ($\frac{29}{30} = 96.67\% \ge 95\%$, at most 1 miss permitted).
- **Hit Rate @ 5 (Hit@5 on $N_{ans}=60$):**
  - Target threshold: $\ge 0.92$ (92.0%).
  - Minimum required hits: $\lceil 0.92 \times 60 \rceil = \mathbf{56 / 60 \text{ hits}}$ ($\frac{56}{60} = 93.33\% \ge 92\%$, at most 4 misses permitted).
  - 95% Wilson Score Interval for 56/60 passes: **$[84.1\%, 97.4\%]$**.

#### 8.3 Statistical Uncertainty Disclaimer
While $N=100$ substantially improves discrete resolution from 5% down to 1%, **it is not statistically conclusive or infinite in power**. Point estimates still carry confidence intervals of $\pm 5\text{--}7\%$. The 100-case suite represents a standardized engineering benchmark for Phase 04 quality gates, not a substitute for continuous production monitoring.

#### 8.4 Explicit Evaluation Benchmark Sub-Suite Separation
To prevent conflation between query-level test sets and platform-wide metrics, Serviq establishes six distinct, specialized evaluation suites:
1. **Functional Query Benchmark Suite ($N=100$ queries):**
   - *Target Metrics:* `MET-RET-01`, `MET-RET-02`, `MET-ABS-01`, `MET-ABS-02`.
   - *Purpose:* Evaluates hybrid retrieval hit rates and cite-or-abstain routing decisions across the 8 query archetypes.
2. **Claim & Citation Grounding Evaluation Suite ($N_{claims} \ge 300, N_{pairs} \ge 300$):**
   - *Target Metrics:* `MET-GEN-01` (Faithfulness), `MET-GEN-02` (Hallucination), `MET-CIT-01` (Tag Validity), `MET-CIT-02` (Precision), `MET-CIT-03` (Completeness).
   - *Purpose:* Evaluates claim-to-chunk semantic entailment over generated response drafts. The unit of analysis is atomic propositions and citation links, NOT queries.
3. **Retrieval Ranking Benchmark Suite ($N=100$ queries with graded relevance):**
   - *Target Metrics:* `MET-RET-03` (MRR@5), `MET-RET-04` (NDCG@5).
   - *Purpose:* Evaluates the ordering and reciprocal ranks of retrieved chunks using multi-level relevance labels ($rel \in \{0, 1, 2\}$).
4. **Latency & Component Profiling Suite (Partitioned 4A & 4B — `IA-08-11` Reconciled):**
   - **Sub-Suite 4A — Local Hybrid Retrieval Latency ($N=100$ queries, `k=95`, max `5` outliers):** Evaluates `MET-OPS-01` (Retrieval p95 $\le 300\text{ms}$) locally with zero external LLM API quota burn.
   - **Sub-Suite 4B — LLM Pipeline & Verifier Latency ($N=50$ tickets/drafts, `k=48`, max `2` outliers):** Evaluates `MET-OPS-02` (Citation Check p95 $\le 450\text{ms}$) and `MET-OPS-03` (Draft Gen p95 $\le 4.5\text{s}$), sized specifically to $N=50$ under `CON-06` external LLM rate limits; Sub-Suite 4B results MUST NEVER be reported against $N=100$ (`k=95`) bounds.
5. **Load, Concurrency & Stress Gate ($N=1,000$ consecutive / parallel calls):**
   - *Target Metrics:* `MET-OPS-04` (Pipeline Error Rate $< 0.10\%$, requiring exactly $0/1,000$ crashes).
   - *Purpose:* Stresses process stability, connection pooling, and memory consumption under burst traffic.
6. **Security & Adversarial Red-Team Battery ($N=50$ attack vectors):**
   - *Target Requirements:* `NFR-SEC-002` (PII Masking), `NFR-SEC-003` (Prompt Injection $\ge 95\%$).
   - *Purpose:* Evaluates prompt injection, jailbreaks, PII scrubbing, and span poisoning defenses.

*Conclusion:* The $N=100$ functional query benchmark does NOT evaluate all 15 metrics alone. Each metric is evaluated strictly within its dedicated benchmark suite and appropriate unit of analysis.

---

### 9. Sign-Off & Status
All 15 metrics are reconciled with exact units of analysis, numerators, denominators, micro/macro aggregation rules, strict pass/fail boundaries, Wilson confidence intervals, six specialized evaluation sub-suites, and an unambiguous Two-Tier dataset architecture.
