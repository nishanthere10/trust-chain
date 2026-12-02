# Graph Report - trustchain-agent-context-pack  (2026-12-02)

## Corpus Check
- 79 files · ~94,917 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 6, .example 1, .lock 1)

## Summary
- 1101 nodes · 1838 edges · 72 communities (56 shown, 16 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 66 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `75d01446`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- TrustChain AI — API Design
- DESIGN.md
- TrustChain AI — Viewer Design (adaptation of `DESIGN.md`)
- Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model
- TrustChain AI — Product Requirements Document (PRD)
- TrustChain AI — Current Update
- TrustChain AI — Exact Tech Stack (Phase A: Hackathon 2–6 Dec 2026)
- TrustChain AI — Database Schema
- TrustChain AI — Fresh-Slate Approach (deep dive)
- Phase 5 — Viewer UI (Functional Timeline; Run the 11-Check UI Loop to Green)
- The prompt
- SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)
- TrustChain AI — Rubric Coverage & Gap Audit
- TrustChain AI
- TrustChain AI — Submission Checklist
- TrustChain AI — Agent Operating Rules
- 3. D19 — Confidence Components (Locked)
- TrustChain AI — Updated Technology Stack (V2)
- TrustChain AI — Agent Context Pack (read in this order)
- Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol
- SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)
- TrustChain AI — Benchmark Template
- Phase 6.5 — Verification & Provenance Audit (before packaging)
- Phase 1 — Repo Skeleton + Health Endpoint
- Phase 2 — Deterministic Core (Evidence, Scorer, Conflicts, Confidence, Mask)
- Phase 3 — RAG + Citation Gate + Ollama JSON Mode
- Phase 4 — Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify
- Phase 6 — Seed Replay (20 Outcomes), Benchmarks, Golden Retrieval Eval, 6/6 Tests, Full demo.sh
- Phase 7 — README, PPT Outline, Video Script, Submission Package
- Phase 8 — Freeze, Fresh-Clone Final Test, Submit (No Code)
- TrustChain AI — Phase Execution Guides
- trustchain-ai
- Phase 0.8 — Public Repo Hygiene & Provenance (do TODAY, before Phase 1)
- Phase 7.5 — Rehearsal & Failure Drills (judge-readiness)
- Provenance and Disclosure
- seed.py
- TrustChain AI
- demo.sh
- test_deterministic.py
- confidence.py
- test_trace_api.py
- conflicts.py
- EvidenceGraph
- evidence.py
- ollama_client.py
- RetrievalIndex
- routes.py
- Ponytail
- trace.py
- test_gate.py
- main.py
- test_trustchain.py
- outcomes.py
- run_full_pipeline
- full_pipeline.py
- apply_mask
- begin_immediate
- rag.py
- get_trace

## God Nodes (most connected - your core abstractions)
1. `get_conn()` - 56 edges
2. `RetrievalIndex` - 41 edges
3. `Api` - 30 edges
4. `EvidenceGraph` - 30 edges
5. `run_full_pipeline()` - 27 edges
6. `apply_mask()` - 26 edges
7. `parse_ist()` - 26 edges
8. `_run()` - 22 edges
9. `detect_conflicts()` - 21 edges
10. `_graph()` - 20 edges

## Surprising Connections (you probably didn't know these)
- `8. Evidence log` --references--> `seed()`  [INFERRED]
  current-update.md → trustchain-ai/scripts/seed.py
- `Stages` --references--> `seed()`  [INFERRED]
  .forge/plan.md → trustchain-ai/scripts/seed.py
- `Stages` --references--> `test_pipeline_refuses_an_injected_waiver_draft()`  [INFERRED]
  .forge/plan.md → trustchain-ai/tests/test_gate.py
- `Ponytail Review (for future phases)` --references--> `RetrievalResult`  [INFERRED]
  .forge/plan.md → trustchain-ai/app/ai/rag.py
- `Ponytail Review (for future phases)` --references--> `begin_immediate()`  [INFERRED]
  .forge/plan.md → trustchain-ai/app/db.py

## Import Cycles
- None detected.

## Communities (72 total, 16 thin omitted)

### Community 0 - "TrustChain AI — API Design"
Cohesion: 0.05
Nodes (36): 10. `GET /`, 11. `GET /api/v1/health`, 12. Cross-cutting behaviour, 13. Gaps and decisions (surface these in `../requirements/design.md`), 1. Conventions, 2. Endpoint map, 3. Pipeline behind `POST /api/v1/decisions/run`, 4. `POST /api/v1/decisions/run` (+28 more)

### Community 1 - "DESIGN.md"
Cohesion: 0.06
Nodes (35): Border Radius Scale, Brand & Accent, Breakpoints, Buttons, Cards & Containers, Collapsing Strategy, Colors, Components (+27 more)

### Community 2 - "TrustChain AI — Viewer Design (adaptation of `DESIGN.md`)"
Cohesion: 0.07
Nodes (26): 1. What we take, what we leave, 2.1 Colour, 2.2 Contrast (measured, WCAG 2.2), 2.3 Type, 2.4 Shape and space, 2. Tokens (exact), 3.1 Header (sticky, 64 px, `canvas`), 3.2 Decision hero (32 px padding, 24 px radius) (+18 more)

### Community 3 - "Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model"
Cohesion: 0.11
Nodes (17): 5-Day Execution & Strict Cut-Order Schedule, Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model, Clean Error Attribution in 40 Lines of Python, Exact Scoring & Routing Formula, Key Engineering Baseline, Minimal 7-Key `decision_trace.json` Contract (SQLite + Exportable JSON), Q1. Rule-Based Priors Plus Beta-Binomial Updates Beat Isotonic Regression at n = 20, Q2. A 7-Key Hybrid Schema Combines W3C PROV-O Lineage With OpenTelemetry Span Timing (+9 more)

### Community 4 - "TrustChain AI — Product Requirements Document (PRD)"
Cohesion: 0.07
Nodes (29): 10. Differentiation (why this wins #1), 11. Non-functional requirements, 12. Originality and disclosure, 13. Grading (official SNH rules, verified live 2 Dec 2026), 14. Timeline and milestones, 15. Risks and mitigations, 16. Decisions log, 1. Product overview (+21 more)

### Community 5 - "TrustChain AI — Current Update"
Cohesion: 0.11
Nodes (17): 1. What this file is, 2. Normative read order, 3. Phase protocol — Forge end to end, 4. Graphify protocol, 5. UI loop — run until every frontend check passes, 6. Current state, 7. Phase map (Phase A: Hackathon 2–6 Dec), 8. Evidence log (+9 more)

### Community 6 - "TrustChain AI — Exact Tech Stack (Phase A: Hackathon 2–6 Dec 2026)"
Cohesion: 0.12
Nodes (15): 10. Resolved stack decisions (override here if you disagree), 1. The stack in one table, 2. Python dependencies (exact), 3. Retrieval / RAG (Phase A), 4. LLM configuration, 5. Database, 6. Trace / HMAC, 7. Secrets & env (+7 more)

### Community 7 - "TrustChain AI — Database Schema"
Cohesion: 0.12
Nodes (15): 1. Invariants, 2. PRAGMAs (every connection), 3. DDL, 4.1 `cases`, 4.2 `evidence_items`, 4.3 `consent_ledger`, 4.4 `traces`, 4.5 `outcomes` (+7 more)

### Community 8 - "TrustChain AI — Fresh-Slate Approach (deep dive)"
Cohesion: 0.14
Nodes (13): 10. Honest risks (fresh slate), 1. The approach in one paragraph, 2. What changes vs. the research file (read this first), 3. What stays from the research (the parts that win), 4. Tech stack (exact, fresh slate — no substitutions without asking), 5. Exact features (12 — same list, fresh build), 6. The 7-key trace (exact contract — note the corrected rule ID), 7. Differentiation — why this wins #1 (+5 more)

### Community 9 - "Phase 5 — Viewer UI (Functional Timeline; Run the 11-Check UI Loop to Green)"
Cohesion: 0.08
Nodes (23): 0. Startup Ritual, 10. Graph Update, 11. Update `../current-update.md` §8, 12. Next Phase, 1. Orient, 2. Plan — Build Order with Time Estimates, 3. The 11 UI Checks (inlined from `current-update.md §5`) — exit gate, 4. Acceptance Criteria (checkable) (+15 more)

### Community 10 - "The prompt"
Cohesion: 0.15
Nodes (12): Agent Prompt — Build TrustChain AI from a Fresh Slate (SUPERSEDES the RecoverIQ-clone prompt), API endpoints (exact), Day plan (hold to it; cut in this order if behind: attribution → 20-case replay down to 8–10 cases → dashboard polish; never cut the trace JSON, the conflict demo, the tamper check, or the video), Hard rules, Repo layout (create exactly this), Stack (exact — no substitutions without asking), Step 1 — Skeleton first (Wed night, before any TrustChain logic), Step 2 — Build the modules (deterministic-first) (+4 more)

### Community 11 - "SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)"
Cohesion: 0.17
Nodes (11): AI tools, Deadline, Judging, Originality — resolved 2 Dec 2026 (fresh slate), PPT format (5 sections, in order + AI checklist), SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026), Team / eligibility, Unresolved — needs SpectoV's answer (not stated anywhere) (+3 more)

### Community 12 - "TrustChain AI — Rubric Coverage & Gap Audit"
Cohesion: 0.17
Nodes (11): 1. Official rubric, 2. Feature matrix (PRD F1–F12), 3. Problem statement — 11 requirements, 4. AI checklist (PPT section 04 + checklist), 5. Rival differentiation table (Innovation 20 %), 6.1 Behaviour constants and locked routing rules, 6. Architecture decisions — re-verified, 7. Rubric risk register (+3 more)

### Community 13 - "TrustChain AI"
Cohesion: 0.10
Nodes (18): 1.1 Operational docs (not normative), 1. Source-of-truth hierarchy, 2. Files in this folder, 3. The one-paragraph architecture, 4. Decisions and locked defaults, 5. What is not here yet, 6. Before any code, TrustChain AI — Documentation Index (+10 more)

### Community 14 - "TrustChain AI — Submission Checklist"
Cohesion: 0.25
Nodes (7): 1. The 11 form fields, 2. PPT (5 sections, in order + checklist), 3. Video (max 5 min, 3 beats + proof — order fixed by PRD §9), 4. Pre-submit verification (do all of these), 5. Submission-day order (6 Dec), 6. Blockers to resolve before 6 Dec, TrustChain AI — Submission Checklist

### Community 15 - "TrustChain AI — Agent Operating Rules"
Cohesion: 0.25
Nodes (7): 1. Read before every phase, 2. Run Forge end to end, 3. Keep Graphify current, 4. UI loop, 5. Non-negotiables, 6. Git protocol (mandatory), TrustChain AI — Agent Operating Rules

### Community 16 - "3. D19 — Confidence Components (Locked)"
Cohesion: 0.09
Nodes (21): 0. D9 — Insurance domain mapping (locked), 1.1 Severity predicate, 1.2 Routing, 1.3 Trace invariants, 1.4 Meera fixture, 1.5 Acceptance tests, 1. D2 — Conflict severity and routing, 3.1 Completeness (+13 more)

### Community 17 - "TrustChain AI — Updated Technology Stack (V2)"
Cohesion: 0.07
Nodes (29): 10. Final technology decisions, 1. The architecture decision, 2. Recommended V2 stack, 3. Decisions about the major frameworks, 4. LLM configuration for a 16 GB RAM, 10-core laptop, 5. Data and audit architecture, 6. Security and privacy requirements, 7. Development dependencies and quality gates (+21 more)

### Community 18 - "TrustChain AI — Agent Context Pack (read in this order)"
Cohesion: 0.33
Nodes (5): One-line instruction to give the agent with this folder, Priority — if two files disagree, the earlier one wins, Start here — every phase, TrustChain AI — Agent Context Pack (read in this order), What is NOT in this pack (do not add these)

### Community 19 - "Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol"
Cohesion: 0.05
Nodes (41): Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks (+33 more)

### Community 20 - "SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)"
Cohesion: 0.33
Nodes (5): AI track (his track) — all 5, in plain words, Other tracks (for reference only — not his track), SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026), Submission (due Sun 6 Dec 2026, no time stated — aim morning/afternoon), Why AI-05 is the pick

### Community 21 - "TrustChain AI — Benchmark Template"
Cohesion: 0.29
Nodes (6): 1. Runtime scenarios (PRD F12), 2. Retrieval quality (golden set) — Phase A: RRF only, 3. RAGAS metrics (dev-only), 4. Honesty rules, Reproducibility, TrustChain AI — Benchmark Template (Phase A)

### Community 22 - "Phase 6.5 — Verification & Provenance Audit (before packaging)"
Cohesion: 0.10
Nodes (19): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Verification Steps (+11 more)

### Community 23 - "Phase 1 — Repo Skeleton + Health Endpoint"
Cohesion: 0.08
Nodes (24): 0. Startup Ritual (run before touching anything), 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient (Read These First — in this order), 2. Plan — Task Breakdown (with time estimates), 3. Acceptance Criteria (all must exit 0), 4. Constraints & Non-Negotiables, 5. Test Requirements (this phase) (+16 more)

### Community 24 - "Phase 2 — Deterministic Core (Evidence, Scorer, Conflicts, Confidence, Mask)"
Cohesion: 0.10
Nodes (19): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient (Read First — in this order), 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Constraints, 5. Test Requirements — `tests/test_deterministic.py` (+11 more)

### Community 25 - "Phase 3 — RAG + Citation Gate + Ollama JSON Mode"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Test Requirements, 5. Constraints (+10 more)

### Community 26 - "Phase 4 — Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Test Requirements — `tests/test_trace_api.py`, 5. Constraints (+10 more)

### Community 27 - "Phase 6 — Seed Replay (20 Outcomes), Benchmarks, Golden Retrieval Eval, 6/6 Tests, Full demo.sh"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Constraints, 5. Verification Steps, 6. Review Checklist (+10 more)

### Community 28 - "Phase 7 — README, PPT Outline, Video Script, Submission Package"
Cohesion: 0.11
Nodes (17): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Time Estimates, 3. Acceptance Criteria, 4. Constraints (honesty guardrails — rubric §9), 5. Verification Steps, 6. Review Checklist (+9 more)

### Community 29 - "Phase 8 — Freeze, Fresh-Clone Final Test, Submit (No Code)"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Orient, 2. Plan — Final Steps, 3. Acceptance Criteria, 4. Constraints (non-negotiable), 5. Verification Steps, 6. Review Checklist, 7. Rollback (+8 more)

### Community 30 - "TrustChain AI — Phase Execution Guides"
Cohesion: 0.15
Nodes (12): Behaviour decisions already locked (the agent must not re-derive them), Current Status (2 Dec 2026), Emergency Cut Order (If Behind), Forge Flow (Every Phase), Graphify Protocol, Key Documents (Read Order), Non-Negotiables (All Phases), Phase Dependencies (+4 more)

### Community 32 - "Phase 0.8 — Public Repo Hygiene & Provenance (do TODAY, before Phase 1)"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Next Phase, 1. The problem, stated precisely, 2. Tasks, 3. Test Requirements — Acceptance Criteria (all must exit 0), 4. Constraints, 5. Review Checklist, 6. Verification (+10 more)

### Community 33 - "Phase 7.5 — Rehearsal & Failure Drills (judge-readiness)"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Drill matrix — each drill has a pass condition, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Rollback, 7. Graph update (+8 more)

### Community 34 - "Provenance and Disclosure"
Cohesion: 0.15
Nodes (11): Data, Honest scope, Provenance and Disclosure, Rules, Third-party components, What was built, and when, Data and rules, Fonts and visual assets (+3 more)

### Community 35 - "seed.py"
Cohesion: 0.07
Nodes (28): init_db(), get_ollama_rss(), main(), measure_once(), p50(), p95(), post(), main() (+20 more)

### Community 36 - "TrustChain AI"
Cohesion: 0.50
Nodes (3): Layout, Run (three commands), TrustChain AI

### Community 43 - "test_deterministic.py"
Cohesion: 0.18
Nodes (25): get_conn(), parse_ist(), _case(), _graph(), _item(), _manual_graph(), test_confidence_missing_fields(), test_confidence_posterior_default_50() (+17 more)

### Community 44 - "confidence.py"
Cohesion: 0.15
Nodes (13): agreement(), _band(), calculate_confidence(), _clamp(), completeness(), disagreement_penalty(), freshness(), normalize_value() (+5 more)

### Community 45 - "test_trace_api.py"
Cohesion: 0.12
Nodes (32): api(), Api, _key(), _Prebuilt, _rows(), _run(), test_anchor_row_is_keyed_and_updated(), test_api_responses_are_no_store() (+24 more)

### Community 46 - "conflicts.py"
Cohesion: 0.24
Nodes (9): _balance_delta(), Conflict, detect_conflicts(), _distress(), _is_hard(), _make(), _pending_settlement(), _resolution() (+1 more)

### Community 47 - "EvidenceGraph"
Cohesion: 0.21
Nodes (9): build_query_text(), EvidenceGraph, _band(), score_case(), _score_insurance(), _score_loan(), ScorerResult, test_scorer_meera_reasons() (+1 more)

### Community 48 - "evidence.py"
Cohesion: 0.19
Nodes (7): active_consent(), Case, ConsentRecord, DomainConfig, EvidenceItem, _load_case(), load_evidence_graph()

### Community 50 - "ollama_client.py"
Cohesion: 0.16
Nodes (12): _default_draft(), _template_response(), build_prompt(), draft_with_ollama(), DraftOutput, DraftResponse, is_ollama_reachable(), OllamaUnavailable (+4 more)

### Community 51 - "RetrievalIndex"
Cohesion: 0.13
Nodes (10): RetrievalIndex, main(), warm_index(), rag_index(), seeded_db(), test_index_has_26_rules(), test_rrf_is_deterministic(), test_rrf_top5_contact_hours() (+2 more)

### Community 52 - "routes.py"
Cohesion: 0.19
Nodes (10): calibration(), create_outcome(), DecisionRunRequest, export_trace(), get_case(), get_db(), OutcomeRequest, problem() (+2 more)

### Community 54 - "Ponytail"
Cohesion: 0.40
Nodes (4): Before you write, Levels, Ponytail, The smallest complete change

### Community 61 - "trace.py"
Cohesion: 0.16
Nodes (13): anchor_value(), append_trace(), build_payload(), canonical(), _evidence_snapshot(), _head_seq(), next_trace_id(), _prev_hash() (+5 more)

### Community 62 - "test_gate.py"
Cohesion: 0.21
Nodes (12): check_citation_gate(), finish(), DraftLike, GateResult, _Draft, _graph(), _retrieval(), test_gate_allows_a_waiver_with_a_tier1_token() (+4 more)

### Community 63 - "main.py"
Cohesion: 0.13
Nodes (8): api_guard(), health(), hmac_missing_handler(), _ist_now_iso(), lifespan(), unhandled_handler(), validation_handler(), viewer()

### Community 64 - "test_trustchain.py"
Cohesion: 0.22
Nodes (11): api(), Api, _Prebuilt, _run(), test_conflict_flagged(), test_night_call_blocked(), test_outcome_moves_confidence(), test_tamper_head_truncated() (+3 more)

### Community 65 - "outcomes.py"
Cohesion: 0.23
Nodes (7): AlreadyRecorded, _bucket_dict(), NoPrediction, _now_iso(), read_calibration(), record_outcome(), _predicted_label()

### Community 66 - "run_full_pipeline"
Cohesion: 0.19
Nodes (9): One-liner simplifications (completed), Ponytail Review (4 Dec 2026 — applied to Phases 1–4), Risk the user must know, What was skipped / could be deleted, run_full_pipeline(), _top_rules(), RetrievalResult, template_for() (+1 more)

### Community 67 - "full_pipeline.py"
Cohesion: 0.31
Nodes (5): _case_summary(), FullPipelineResult, ConfidenceResult, PipelineResult, run_deterministic_pipeline()

### Community 68 - "apply_mask"
Cohesion: 0.25
Nodes (5): apply_mask(), MaskResult, _next_day_nine(), test_mask_after_hours_consent_bypass(), test_mask_insurance_noop()

### Community 69 - "begin_immediate"
Cohesion: 0.29
Nodes (4): What needs a test / assert (ponytail rule), begin_immediate(), final_confidence(), test_canonical_bytes_are_stable()

### Community 71 - "get_trace"
Cohesion: 0.33
Nodes (3): get_hmac_key(), get_trace(), HmacKeyMissing

## Knowledge Gaps
- **1 isolated node(s):** `trustchain-ai`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 678 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_conn()` connect `test_deterministic.py` to `test_trustchain.py`, `run_full_pipeline`, `seed.py`, `apply_mask`, `begin_immediate`, `confidence.py`, `test_trace_api.py`, `EvidenceGraph`, `ollama_client.py`, `RetrievalIndex`, `routes.py`, `trace.py`, `test_gate.py`, `main.py`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 12 inferred relationships involving `RetrievalIndex` (e.g. with `_retrieval()` and `test_gate_allows_a_waiver_with_a_tier1_token()`) actually correct?**
  _`RetrievalIndex` has 12 INFERRED edges - model-reasoned connections that need verification._
- **What connects `trustchain-ai` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `TrustChain AI — API Design` be split into smaller, more focused modules?**
  _Cohesion score 0.05405405405405406 - nodes in this community are weakly interconnected._
- **Why does `seed()` connect `seed.py` to `test_trustchain.py`, `TrustChain AI — Current Update`, `test_deterministic.py`, `test_trace_api.py`, `Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol`, `RetrievalIndex`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Are the 10 inferred relationships involving `EvidenceGraph` (e.g. with `_balance_delta()` and `detect_conflicts()`) actually correct?**
  _`EvidenceGraph` has 10 INFERRED edges - model-reasoned connections that need verification._
- **Should `DESIGN.md` be split into smaller, more focused modules?**
  _Cohesion score 0.05555555555555555 - nodes in this community are weakly interconnected._