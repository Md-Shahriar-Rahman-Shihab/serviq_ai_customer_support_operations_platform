# SERVIQ: AI Support Operations Platform
## Document 10: Permanent Project Documentation & Engineering Governance Policy

**Document Identifier:** SERVIQ-DOC-10-MAINT-POLICY  
**Version:** 2.1.0-REMEDIATED  
**Status:** Approved for Project Governance (Phase 00.7 Aligned)  
**Date:** 2026-11-25  
**Authors:** Technical Documentation Specialist, Principal Architect, QA Auditor, GitHub Maintainer

---

### 1. Purpose & Authority

This document formalizes the permanent engineering governance rules, change management protocols, and operational maintenance procedures for all technical documentation and the root `README.md` across every development phase of project **Serviq**.

Documentation in Serviq is treated as **compiled engineering infrastructure**. Outdated, desynchronized, vague, or fabricated documentation represents an engineering defect of identical severity to broken production code.

---

### 2. Mandatory Project Governance Standards

#### 2.1 README Update Requirements
- The root `README.md` is the primary entry point and source of truth for repository state.
- At any point in the project lifecycle, the `README.md` must accurately reflect the exact state of code, documentation, architecture decisions, and phase gates.
- No feature, framework, or benchmark may be documented as implemented in `README.md` without corresponding physical source code, configuration, or test runner outputs committed to the repository.

#### 2.2 Phase Completion Recording & Audit Verification
- Transition between development phases is governed by strict milestone gates.
- No phase may be transitioned from `In Progress` to `Completed` without:
  1. Completion of all mandatory deliverables specified in the phase charter.
  2. Formal verification of acceptance criteria with reproducible evidence.
  3. Execution of an independent engineering audit recording findings and explicit remediation.
  4. Updating phase badges and roadmap tables across `README.md` and `docs/09_phase00_self_audit.md`.

#### 2.3 Architecture Decision Record (ADR) Tracking
- All significant architectural choices, language runtimes, storage backends, embedding models, and UI frameworks must be documented via formal Architecture Decision Records placed in `docs/adr/`.
- Each ADR must follow the standardized template: Context, Decision Drivers, Considered Options, Pros & Cons, Decision Outcome, and Consequences.
- ADRs adhere to a strict lifecycle: `PROPOSED` $\rightarrow$ `ACCEPTED` $\rightarrow$ `SUPERSEDED` (or `REJECTED`).
- In Phase 00 (reconciled in Phase 00.7), candidate technologies and infrastructure trust boundaries are tracked in `docs/07_constraints_assumptions_unresolved_questions.md` as open inquiries (`ADR-001` through `ADR-007` / `UQ-01` through `UQ-07`). In Phase 01, each will be finalized and linked directly in `README.md`.

#### 2.4 Requirement Change Management Protocol
- Functional (`FR-*`) and Non-Functional (`NFR-*`) requirements are immutable baselines once approved.
- Any modification, addition, or retirement of a requirement requires a formal **Change Request (CR)** documenting:
  - Business or technical driver.
  - Impact analysis on existing user stories and acceptance criteria.
  - Bidirectional update to the Requirements Traceability Matrix (`docs/08_traceability_matrix.md`).
  - Update to the NFR classification count (preserving the 14 Direct + 10 Cross-Cutting = 24 total balance or establishing an explicit revised total with arithmetic proof).

#### 2.5 Evaluation Metric Versioning (Target vs. Actual)
- Across Phases 00 through 03, all 15 metrics in `docs/05_evaluation_framework_and_targets.md` remain strictly designated as **Phase 00 Target Thresholds**.
- In Phase 04 (Testing & Evaluation Benchmarks), when automated test runners execute against the Golden Dataset, actual measured results must be recorded side-by-side:
  - Metric ID, Target Threshold, Smoke-Test Actual ($N=30$), Production Benchmark Actual ($N=100$), and 95% Wilson Score Confidence Interval.
- Metric definitions or target formulas may not be altered post-hoc to retroactively force a failing test to pass.

#### 2.6 Test Evidence Recording & Traceability
- Every test execution cycle must generate machine-readable artifacts (e.g., JUnit XML, structured test-runner JSON reports, coverage summaries) saved into designated report directories.
- Coverage reports must substantiate the `NFR-TEST-001` standard ($\ge 85\%$ line coverage overall, $\ge 95\%$ on citation verifier).
- Evaluation reports must capture per-test-case JSON traces (query, retrieved chunk IDs, generated draft, parsed citations, NLI entailment scores, and latency timestamps).

#### 2.7 Security Documentation & Key Management Updates
- The threat model, PII regex patterns, delimiter specifications, and HMAC audit logging architecture in `docs/02_non_functional_requirements.md` must be updated whenever external dependencies or API interfaces change.
- Key rotation events, compromise drills, and secret audits must be recorded in an operational security log.
- CI/CD pipelines must include automated static secret scanners (`ADR-001` CI tooling per `CON-05`) to enforce the zero-credential repository standard (`NFR-SEC-004`).

#### 2.8 Known Limitation & Technical Debt Tracking
- Technical debt, hardware performance boundaries, and scope constraints must be publicly declared in the "Known Limitations" section of `README.md`.
- As new edge cases emerge (e.g., specific PDF formatting bugs, rate-limit anomalies), they must be logged with an associated issue ticket and risk mitigation strategy before phase sign-off.

#### 2.9 Release Documentation & Versioning Standards
- Serviq adheres to **Semantic Versioning (SemVer 2.0.0)** (`MAJOR.MINOR.PATCH`):
  - `0.x.y`: Pre-implementation and alpha development (Phases 00–04).
  - `1.0.0`: Production-ready MVP baseline (Phase 05).
- Every milestone release must be accompanied by an update to `CHANGELOG.md` detailing: Added features, Changed behaviors, Deprecated capabilities, Removed items, Fixed defects, and Security patches.

---

### 3. Commit & Pull Request Gate Checklist

Before merging any pull request or committing phase transition milestones, the developer must verify the following checklist:

1. [ ] **README Synchronization:** Does `README.md` accurately reflect current code, phase status, and technology selections?
2. [ ] **Link Integrity:** Do all markdown file links (`docs/*.md`) resolve to extant, non-empty files?
3. [ ] **Traceability Parity:** Has `docs/08_traceability_matrix.md` been updated for any modified requirement or test?
4. [ ] **Metric Integrity:** Are targets clearly distinguished from actual measurements with sample sizes and discrete resolutions documented?
5. [ ] **Mermaid Syntax:** Do all diagrams use standard, renderer-compatible syntax (`flowchart TD`, `flowchart LR`)?
6. [ ] **Security Scans:** Have static secret scanners verified zero committed API keys or credentials?
7. [ ] **Filesystem Accuracy:** Does the directory tree in `README.md` match the physical filesystem exactly?

---

### 4. Policy Enforcement
Any pull request or milestone submission failing this checklist must be blocked until documentation parity is restored.
