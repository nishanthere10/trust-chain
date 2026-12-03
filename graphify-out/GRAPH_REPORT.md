# Graph Report - trustchain-agent-context-pack  (2026-12-03)

## Corpus Check
- 147 files · ~172,789 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 6, .example 1, .lock 1)

## Summary
- 3083 nodes · 6436 edges · 244 communities (117 shown, 127 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 793 edges (avg confidence: 0.83)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4d3dbea1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- dagre.min.js
- test_trace_api.py
- parse_ist
- chart.umd.min.js
- evaluate_observations
- va
- graph_store.py
- packs.py
- plan.md
- Js
- The prompt
- SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)
- TrustChain AI — Rubric Coverage & Gap Audit
- TrustChain AI
- TrustChain AI — Submission Checklist
- TrustChain AI — Agent Operating Rules
- 3. D19 — Confidence Components (Locked)
- TrustChain AI — Updated Technology Stack (V2)
- no
- RetrievalIndex
- SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)
- TrustChain AI — Benchmark Template
- test_trustchain.py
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
- server.py
- Provenance and Disclosure
- seed.py
- TrustChain AI
- ai/__init__.py
- api/__init__.py
- generic_eval.py
- app/__init__.py
- pack_evals.py
- tests/__init__.py
- package.json
- TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)
- TrustChain AI — Video Script (SNH SpectoV 2026 Submission)
- peerDependenciesMeta
- peerDependencies
- devDependencies
- Zt
- demo_proxy.py
- Graph
- EvidenceGraph
- .node
- trace.py
- localEngine.ts
- An
- test_milestone1_hardening.py
- n
- a
- applyWithChunking
- server.py
- app/cli.py
- Eo
- Ns
- TrustRunHandle
- tn
- LocalTrustEngine
- full_pipeline.py
- routes.py
- bn
- ws
- RetrievalIndex
- TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan
- .outEdges
- load_evidence_graph
- .getDataset
- upstream_mock_server.py
- positionX
- suite.py
- hi
- main.py
- seed.py
- Verified baseline (what the agent confirmed on 3 Dec 2026)
- feasibleTree
- PriorityQueue
- test_mcp_proxy.py
- test_gate.py
- .notifyPlugins
- DraftOutput
- Spec M3 — Standout Feature #2: `trustchain-mcp proxy` + Live Firewall Demo
- client.ts
- Cs
- bt
- record_outcome
- Forge Plan — M3: Standout Feature #2 (`trustchain-mcp proxy` + Live Firewall Demo)
- RemoteTrustBridge
- sqlite3
- s
- ai
- @anthropic-ai/sdk
- @google/genai
- @modelcontextprotocol/sdk
- openai
- tsup
- @types/node
- typescript
- sdk.test.ts
- problem
- .getParsed
- networkSimplex
- _Prebuilt
- rs
- get_conn
- agent_trace.py
- u
- En
- .constructor
- Spec M-FIN — Verification & Final Freeze Checklist (post-M3)
- .parse
- buildState
- updateElements
- test_trustchain.py
- Every Feature Explained Simply (Zero Jargon)
- .getLabels
- hmac_missing_handler
- test_rag.py
- attribution.py
- pytest
- Forge Plan — Phase 1: Repo Skeleton + Health Endpoint
- _Prebuilt
- Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol
- KuzuGraphStore
- Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify
- Forge Plan — Phase 2: Deterministic Core
- trustchain-ai
- Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter
- Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh
- Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync
- .buildOrUpdateControllers
- Ls
- Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)
- dfsFAS
- treeDepths
- Scalability — TrustChain AI
- 1. API-level E2E results (45/45)
- jn

## God Nodes (most connected - your core abstractions)
1. `Js` - 72 edges
2. `An` - 63 edges
3. `Ns` - 58 edges
4. `Graph` - 51 edges
5. `evaluate_observations()` - 48 edges
6. `s()` - 44 edges
7. `EvidenceGraph` - 39 edges
8. `parse_ist()` - 38 edges
9. `no` - 36 edges
10. `problem()` - 35 edges

## Surprising Connections (you probably didn't know these)
- `Reuse` --references--> `_check_admin_token()`  [INFERRED]
  .forge/plan.md → trustchain-ai/app/api/routes.py
- `4.2 Process-local vector index` --references--> `RetrievalIndex`  [INFERRED]
  docs/scalability.md → trustchain-ai/app/ai/rag.py
- `2.6 Sync TS `LocalTrustEngine` Parity with Python` --references--> `LocalTrustEngine`  [INFERRED]
  issues.md → packages/sdk-ts/src/engine/localEngine.ts
- `3.1 `evaluate_observations` overrides (generic_eval.py L402–539)` --references--> `evaluate_observations()`  [INFERRED]
  .forge/standout-plan/02-milestone-2-policy-simulator.md → trustchain-ai/app/domain/generic_eval.py
- `3. What shipped in this pass` --references--> `get_runs_list()`  [INFERRED]
  docs/scalability.md → trustchain-ai/app/api/routes.py

## Import Cycles
- None detected.

## Communities (244 total, 127 thin omitted)

### Community 0 - "dagre.min.js"
Cohesion: 0.03
Nodes (25): compareWithBias(), components(), consumeUnsortable(), doResolveConflicts(), handleIn(), expandSubgraphs(), findCycles(), findOtherInnerSegmentNode() (+17 more)

### Community 1 - "test_trace_api.py"
Cohesion: 0.11
Nodes (28): post(), _key(), _rows(), _run(), test_anchor_row_is_keyed_and_updated(), test_api_responses_are_no_store(), test_append_increments_seq_and_links(), test_case_route_shape() (+20 more)

### Community 2 - "parse_ist"
Cohesion: 0.18
Nodes (30): detect_conflicts(), parse_ist(), apply_mask(), _case(), _graph(), _item(), _manual_graph(), test_attribution_all_three_modes() (+22 more)

### Community 3 - "chart.umd.min.js"
Cohesion: 0.03
Nodes (56): addElements(), an(), ao(), at(), beforeDatasetDraw(), beforeDatasetsDraw(), beforeDraw(), beforeLayout() (+48 more)

### Community 4 - "evaluate_observations"
Cohesion: 0.10
Nodes (12): 2.1 Unify Split-Brain Phase A vs. V2 Engines, _active_approval_leases(), apply_pack_mask(), _canonical_token(), check_pack_citation_guards(), coerce_observations(), detect_pack_conflicts(), _lease_allows_observation() (+4 more)

### Community 5 - "va"
Cohesion: 0.09
Nodes (12): _a(), Ee(), f(), generateLabels(), ki(), Le(), Oi(), Si() (+4 more)

### Community 6 - "graph_store.py"
Cohesion: 0.12
Nodes (15): agreement(), _band(), calculate_confidence(), _clamp(), completeness(), disagreement_penalty(), final_confidence(), freshness() (+7 more)

### Community 7 - "packs.py"
Cohesion: 0.09
Nodes (15): 3.1 `evaluate_observations` overrides (generic_eval.py L402–539), 3.2 `simulate_pack_policy(...)` in `pack_evals.py`, 3.3 API contract (routes.py), 3.4 UI panel inside `#view-analytics` (viewer.html L635), 3. Contract / implementation deltas, CitationGuardSpec, DomainPack, load_pack_file() (+7 more)

### Community 8 - "plan.md"
Cohesion: 0.15
Nodes (12): Acceptance checks, Acceptance checks, Forge Plan — Phase 0.6: D2 conflict-routing lock, Forge Plan — Phase 0.7: hybrid retrieval stack lock, Forge Plan — Phase 5: Viewer UI (Hero, Evidence, Conflicts, Confidence, Policy, Trace, Outcome), Forge Plan — Phase 9: V2 Agentic Middleware, MCP Server, Hybrid TS SDK & UI Audit, Rollback, Stages (+4 more)

### Community 9 - "Js"
Cohesion: 0.07
Nodes (4): Ae(), d(), Js, Xs()

### Community 10 - "The prompt"
Cohesion: 0.05
Nodes (36): 10. `GET /`, 11. `GET /api/v1/health`, 12. Cross-cutting behaviour, 13. Gaps and decisions (surface these in `../requirements/design.md`), 1. Conventions, 2. Endpoint map, 3. Pipeline behind `POST /api/v1/decisions/run`, 4. `POST /api/v1/decisions/run` (+28 more)

### Community 11 - "SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)"
Cohesion: 0.06
Nodes (35): Border Radius Scale, Brand & Accent, Breakpoints, Buttons, Cards & Containers, Collapsing Strategy, Colors, Components (+27 more)

### Community 12 - "TrustChain AI — Rubric Coverage & Gap Audit"
Cohesion: 0.06
Nodes (29): Data, Honest scope, Provenance and Disclosure, Rules, Third-party components, What was built, and when, 1.1 Operational docs (not normative), 1. Source-of-truth hierarchy (+21 more)

### Community 13 - "TrustChain AI"
Cohesion: 0.07
Nodes (29): 10. Final technology decisions, 1. The architecture decision, 2. Recommended V2 stack, 3. Decisions about the major frameworks, 4. LLM configuration for a 16 GB RAM, 10-core laptop, 5. Data and audit architecture, 6. Security and privacy requirements, 7. Development dependencies and quality gates (+21 more)

### Community 14 - "TrustChain AI — Submission Checklist"
Cohesion: 0.07
Nodes (29): 10. Differentiation (why this wins #1), 11. Non-functional requirements, 12. Originality and disclosure, 13. Grading (official SNH rules, verified live 2 Dec 2026), 14. Timeline and milestones, 15. Risks and mitigations, 16. Decisions log, 1. Product overview (+21 more)

### Community 15 - "TrustChain AI — Agent Operating Rules"
Cohesion: 0.09
Nodes (21): 10. Final Submission Summary (6 Dec 2026), 1. What this file is, 2. Normative read order, 3. Phase protocol — Forge end to end, 4. Graphify protocol, 5. UI loop — run until every frontend check passes, 6. Current state, 7. Phase map (Phase A: Hackathon 2–6 Dec) (+13 more)

### Community 16 - "3. D19 — Confidence Components (Locked)"
Cohesion: 0.07
Nodes (26): 1. What we take, what we leave, 2.1 Colour, 2.2 Contrast (measured, WCAG 2.2), 2.3 Type, 2.4 Shape and space, 2. Tokens (exact), 3.1 Header (sticky, 64 px, `canvas`), 3.2 Decision hero (32 px padding, 24 px radius) (+18 more)

### Community 17 - "TrustChain AI — Updated Technology Stack (V2)"
Cohesion: 0.08
Nodes (24): 0. Startup Ritual (run before touching anything), 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient (Read These First — in this order), 2. Plan — Task Breakdown (with time estimates), 3. Acceptance Criteria (all must exit 0), 4. Constraints & Non-Negotiables, 5. Test Requirements (this phase) (+16 more)

### Community 18 - "no"
Cohesion: 0.09
Nodes (11): Bo(), buildLookupTable(), eo(), et(), Fo(), _generate(), _getTimestampsForTable(), initOffsets() (+3 more)

### Community 19 - "RetrievalIndex"
Cohesion: 0.08
Nodes (23): 0. Startup Ritual, 10. Graph Update, 11. Update `../current-update.md` §8, 12. Next Phase, 1. Orient, 2. Plan — Build Order with Time Estimates, 3. The 11 UI Checks (inlined from `current-update.md §5`) — exit gate, 4. Acceptance Criteria (checkable) (+15 more)

### Community 20 - "SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)"
Cohesion: 0.09
Nodes (21): 0. D9 — Insurance domain mapping (locked), 1.1 Severity predicate, 1.2 Routing, 1.3 Trace invariants, 1.4 Meera fixture, 1.5 Acceptance tests, 1. D2 — Conflict severity and routing, 3.1 Completeness (+13 more)

### Community 21 - "TrustChain AI — Benchmark Template"
Cohesion: 0.10
Nodes (19): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient (Read First — in this order), 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Constraints, 5. Test Requirements — `tests/test_deterministic.py` (+11 more)

### Community 22 - "test_trustchain.py"
Cohesion: 0.10
Nodes (19): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Verification Steps (+11 more)

### Community 23 - "Phase 1 — Repo Skeleton + Health Endpoint"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Test Requirements, 5. Constraints (+10 more)

### Community 24 - "Phase 2 — Deterministic Core (Evidence, Scorer, Conflicts, Confidence, Mask)"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Test Requirements — `tests/test_trace_api.py`, 5. Constraints (+10 more)

### Community 25 - "Phase 3 — RAG + Citation Gate + Ollama JSON Mode"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Constraints, 5. Verification Steps, 6. Review Checklist (+10 more)

### Community 26 - "Phase 4 — Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Next Phase, 1. The problem, stated precisely, 2. Tasks, 3. Test Requirements — Acceptance Criteria (all must exit 0), 4. Constraints, 5. Review Checklist, 6. Verification (+10 more)

### Community 27 - "Phase 6 — Seed Replay (20 Outcomes), Benchmarks, Golden Retrieval Eval, 6/6 Tests, Full demo.sh"
Cohesion: 0.11
Nodes (17): API Endpoints (8 total), Architecture, Benchmarks (measured, not modelled), Configuration, Full Demo (one command), Honesty Rules (non-negotiable), Key Features, License (+9 more)

### Community 28 - "Phase 7 — README, PPT Outline, Video Script, Submission Package"
Cohesion: 0.11
Nodes (17): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Time Estimates, 3. Acceptance Criteria, 4. Constraints (honesty guardrails — rubric §9), 5. Verification Steps, 6. Review Checklist (+9 more)

### Community 29 - "Phase 8 — Freeze, Fresh-Clone Final Test, Submit (No Code)"
Cohesion: 0.11
Nodes (17): 5-Day Execution & Strict Cut-Order Schedule, Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model, Clean Error Attribution in 40 Lines of Python, Exact Scoring & Routing Formula, Key Engineering Baseline, Minimal 7-Key `decision_trace.json` Contract (SQLite + Exportable JSON), Q1. Rule-Based Priors Plus Beta-Binomial Updates Beat Isotonic Regression at n = 20, Q2. A 7-Key Hybrid Schema Combines W3C PROV-O Lineage With OpenTelemetry Span Timing (+9 more)

### Community 30 - "TrustChain AI — Phase Execution Guides"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Orient, 2. Plan — Final Steps, 3. Acceptance Criteria, 4. Constraints (non-negotiable), 5. Verification Steps, 6. Review Checklist, 7. Rollback (+8 more)

### Community 31 - "trustchain-ai"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Drill matrix — each drill has a pass condition, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Rollback, 7. Graph update (+8 more)

### Community 32 - "Phase 0.8 — Public Repo Hygiene & Provenance (do TODAY, before Phase 1)"
Cohesion: 0.12
Nodes (15): 10. Resolved stack decisions (override here if you disagree), 1. The stack in one table, 2. Python dependencies (exact), 3. Retrieval / RAG (Phase A), 4. LLM configuration, 5. Database, 6. Trace / HMAC, 7. Secrets & env (+7 more)

### Community 33 - "server.py"
Cohesion: 0.12
Nodes (15): 1. Invariants, 2. PRAGMAs (every connection), 3. DDL, 4.1 `cases`, 4.2 `evidence_items`, 4.3 `consent_ledger`, 4.4 `traces`, 4.5 `outcomes` (+7 more)

### Community 34 - "Provenance and Disclosure"
Cohesion: 0.14
Nodes (13): 10. Honest risks (fresh slate), 1. The approach in one paragraph, 2. What changes vs. the research file (read this first), 3. What stays from the research (the parts that win), 4. Tech stack (exact, fresh slate — no substitutions without asking), 5. Exact features (12 — same list, fresh build), 6. The 7-key trace (exact contract — note the corrected rule ID), 7. Differentiation — why this wins #1 (+5 more)

### Community 35 - "seed.py"
Cohesion: 0.14
Nodes (13): Slide 10 — Honesty Rules (15s), Slide 11 — Submission Checklist (15s), Slide 12 — Thank You (10s), Slide 1 — Title (10s), Slide 2 — The Problem (20s), Slide 3 — Architecture Overview (20s), Slide 4 — Live Demo (90s), Slide 5 — The Audit Chain (30s) (+5 more)

### Community 36 - "TrustChain AI"
Cohesion: 0.15
Nodes (12): Agent Prompt — Build TrustChain AI from a Fresh Slate (SUPERSEDES the RecoverIQ-clone prompt), API endpoints (exact), Day plan (hold to it; cut in this order if behind: attribution → 20-case replay down to 8–10 cases → dashboard polish; never cut the trace JSON, the conflict demo, the tamper check, or the video), Hard rules, Repo layout (create exactly this), Stack (exact — no substitutions without asking), Step 1 — Skeleton first (Wed night, before any TrustChain logic), Step 2 — Build the modules (deterministic-first) (+4 more)

### Community 37 - "ai/__init__.py"
Cohesion: 0.15
Nodes (12): Behaviour decisions already locked (the agent must not re-derive them), Current Status (2 Dec 2026), Emergency Cut Order (If Behind), Forge Flow (Every Phase), Graphify Protocol, Key Documents (Read Order), Non-Negotiables (All Phases), Phase Dependencies (+4 more)

### Community 38 - "api/__init__.py"
Cohesion: 0.17
Nodes (11): AI tools, Deadline, Judging, Originality — resolved 2 Dec 2026 (fresh slate), PPT format (5 sections, in order + AI checklist), SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026), Team / eligibility, Unresolved — needs SpectoV's answer (not stated anywhere) (+3 more)

### Community 39 - "generic_eval.py"
Cohesion: 0.17
Nodes (11): 1. Official rubric, 2. Feature matrix (PRD F1–F12), 3. Problem statement — 11 requirements, 4. AI checklist (PPT section 04 + checklist), 5. Rival differentiation table (Innovation 20 %), 6.1 Behaviour constants and locked routing rules, 6. Architecture decisions — re-verified, 7. Rubric risk register (+3 more)

### Community 40 - "app/__init__.py"
Cohesion: 0.17
Nodes (11): 0:00–0:10 — Hook (Title Card), 0:10–0:30 — The Problem, 0:30–0:55 — Architecture (Diagram Animation), 0:55–1:30 — Live Demo: The 5 Cases, 1:30–2:00 — Trace Chain & Verification, 2:00–2:20 — Outcomes & Calibration, 2:20–2:40 — Benchmarks & Retrieval, 2:40–2:55 — Honesty & Submission (+3 more)

### Community 41 - "pack_evals.py"
Cohesion: 0.08
Nodes (34): Reuse, Risks / unknowns, 1. Context, 2. Files to touch (exact paths), 4. Acceptance criteria (each checkable by a command), 5. Test command, 6. Constraints, 7. Out of scope (+26 more)

### Community 42 - "tests/__init__.py"
Cohesion: 0.25
Nodes (7): 1. The 11 form fields, 2. PPT (5 sections, in order + checklist), 3. Video (max 5 min, 3 beats + proof — order fixed by PRD §9), 4. Pre-submit verification (do all of these), 5. Submission-day order (6 Dec), 6. Blockers to resolve before 6 Dec, TrustChain AI — Submission Checklist

### Community 43 - "package.json"
Cohesion: 0.25
Nodes (7): 1. Read before every phase, 2. Run Forge end to end, 3. Keep Graphify current, 4. UI loop, 5. Non-negotiables, 6. Git protocol (mandatory), TrustChain AI — Agent Operating Rules

### Community 45 - "TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)"
Cohesion: 0.29
Nodes (6): 1. Runtime scenarios (PRD F12), 2. Retrieval quality (golden set) — Phase A: RRF only, 3. RAGAS metrics (dev-only), 4. Honesty rules, Reproducibility, TrustChain AI — Benchmark Template (Phase A)

### Community 46 - "TrustChain AI — Video Script (SNH SpectoV 2026 Submission)"
Cohesion: 0.33
Nodes (5): One-line instruction to give the agent with this folder, Priority — if two files disagree, the earlier one wins, Start here — every phase, TrustChain AI — Agent Context Pack (read in this order), What is NOT in this pack (do not add these)

### Community 47 - "peerDependenciesMeta"
Cohesion: 0.33
Nodes (5): AI track (his track) — all 5, in plain words, Other tracks (for reference only — not his track), SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026), Submission (due Sun 6 Dec 2026, no time stated — aim morning/afternoon), Why AI-05 is the pick

### Community 48 - "peerDependencies"
Cohesion: 0.33
Nodes (5): CLI, Install, Model-Agnostic Adapters (Online + Local Ollama), Quickstart (Standalone Local Mode — Zero Python Required), trustchain-ai (TypeScript / npm SDK)

### Community 49 - "devDependencies"
Cohesion: 0.40
Nodes (4): Before you write, Levels, Ponytail, The smallest complete change

### Community 50 - "Zt"
Cohesion: 0.06
Nodes (19): Bt(), ce(), de, Ft(), Gt(), he(), It(), jt() (+11 more)

### Community 53 - "demo_proxy.py"
Cohesion: 0.06
Nodes (14): main(), Steps (commit-sized), _add_proxy_parser(), main(), _clean_text(), _derive_test_status(), _redact_result(), TrustChainMcpProxy (+6 more)

### Community 55 - "Graph"
Cohesion: 0.09
Nodes (20): addSubgraphConstraints(), buildBlockGraph(), buildLayerGraph(), buildLayoutGraph(), canonicalize(), dfs(), edgeArgsToObj(), findPath() (+12 more)

### Community 56 - "EvidenceGraph"
Cohesion: 0.10
Nodes (21): ConfidenceResult, _balance_delta(), Conflict, _distress(), _is_hard(), _make(), _pending_settlement(), _resolution() (+13 more)

### Community 57 - ".node"
Cohesion: 0.13
Nodes (36): adjust(), asNonCompoundGraph(), assignBucket(), assignNodeIntersects(), assignRankMinMax(), buildLayerMatrix(), buildState(), cleanup() (+28 more)

### Community 58 - "trace.py"
Cohesion: 0.09
Nodes (22): test_canonical_bytes_are_stable(), test_concurrent_appends_keep_the_chain_valid(), test_empty_chain(), anchor_value(), append_trace(), build_payload(), canonical(), _evidence_snapshot() (+14 more)

### Community 59 - "localEngine.ts"
Cohesion: 0.09
Nodes (25): getFlag(), printHelp(), runCli(), DetectedProjectProfile, detectProjectProfile(), KNOWN_NODE_DEPS, KNOWN_PY_TOKENS, LocalStoreData (+17 more)

### Community 61 - "test_milestone1_hardening.py"
Cohesion: 0.16
Nodes (13): _fake_request(), _seed_blocked_git_push(), _start_coding_run(), test_active_approval_leases_helper(), test_approve_explicit_target_emits_destructive_override_and_resumes_once(), test_approve_lease_does_not_unlock_other_destructive_actions(), test_approve_lease_scoped_single_use(), test_approve_run_requires_target_when_no_blocked_step() (+5 more)

### Community 62 - "n"
Cohesion: 0.13
Nodes (24): b(), Do(), e(), ei(), fs(), g(), gi(), je() (+16 more)

### Community 63 - "a"
Cohesion: 0.07
Nodes (20): a(), aa(), afterDatasetsUpdate(), configure(), determineDataLimits(), Di(), getValueForPixel(), hi() (+12 more)

### Community 64 - "applyWithChunking"
Cohesion: 0.29
Nodes (6): applyWithChunking(), longestPath(), dfs(), rank(), splitToChunks(), tightTreeRanker()

### Community 65 - "server.py"
Cohesion: 0.13
Nodes (17): Risks / unknowns, 3.1 `TrustChainMcpProxy` (app/mcp/proxy.py), build_mcp_server(), _ensure_db(), _get_graph(), _get_index(), resource_calibration(), resource_packs() (+9 more)

### Community 66 - "app/cli.py"
Cohesion: 0.10
Nodes (15): cmd_reindex_kuzu(), cmd_serve(), _configure_db_path(), ensure_dev_hmac_key(), format_run_markdown(), load_local_pack_if_present(), main(), replay_run_against_pack() (+7 more)

### Community 78 - "Eo"
Cohesion: 0.13
Nodes (5): Bi(), Ci(), Eo, Fi(), zi()

### Community 80 - "TrustRunHandle"
Cohesion: 0.23
Nodes (11): 2.5 Harden the Claim Check / Citation Gate & TS Adapters, traceStep(), TraceStepOptions, wrapTool(), WrapToolOptions, OpenAICompatClientLike, wrapOpenAICompat(), trustchainVercelMiddleware() (+3 more)

### Community 82 - "LocalTrustEngine"
Cohesion: 0.21
Nodes (9): 1.5 `LocalTrustEngine` Lacks Write Locking on `store.json`, clamp(), LocalTrustEngine, normalizeValue(), scanAndRedactValue(), weightedMedian(), withStoreLock(), DomainPack (+1 more)

### Community 90 - "full_pipeline.py"
Cohesion: 0.12
Nodes (18): One-liner simplifications (completed), Ponytail Review (4 Dec 2026 — applied to Phases 1–4), Risk the user must know, What needs a test / assert (ponytail rule), What was skipped / could be deleted, template_for(), _case_summary(), _default_draft() (+10 more)

### Community 92 - "routes.py"
Cohesion: 0.12
Nodes (18): AdversarialDraft, AlternativeIn, DecisionRunRequest, EvalReplayRequest, EvalRunRequest, get_learning_state(), get_packs(), GraphQueryRequest (+10 more)

### Community 99 - "bn"
Cohesion: 0.15
Nodes (4): bn, dn(), pn(), un()

### Community 101 - "ws"
Cohesion: 0.09
Nodes (22): ai(), be(), ct(), dataset(), _e(), ge(), gs(), index() (+14 more)

### Community 103 - "RetrievalIndex"
Cohesion: 0.10
Nodes (5): 2.4 Replace Brute-Force Re-Embedding in Non-RBI Pack Retrieval, RetrievalIndex, _rule_point_id(), _sparse_indices_values(), _tokens()

### Community 104 - "TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan"
Cohesion: 0.09
Nodes (22): 1.1 `rbi_loan_recovery` Policy Mask Rules Are Silent No-Ops in V2, 1.2 Outcome Learning Can Weaken Hard Escalation (`strong_signal` Bug), 1.6 `hybrid` Mode Silently Swallows Server Validation Errors & Splits State, 1.7 Hardcoded Fake Telemetry in `viewer.html` Contradicts Honesty Rules, 1. P0 — Critical Correctness, Quickstart & Credibility Bugs, 2.6 Sync TS `LocalTrustEngine` Parity with Python, 2. P1 — Architecture, Learning, Retrieval & Evaluation Integrity, 3.1 Auth, ReDoS & Cypher Hardening (+14 more)

### Community 105 - ".outEdges"
Cohesion: 0.12
Nodes (15): assignOrder(), barycenter(), buildLayerGraphs(), calcCutValue(), crossCount(), dijkstra(), dijkstraAll(), floydWarshall() (+7 more)

### Community 106 - "load_evidence_graph"
Cohesion: 0.15
Nodes (8): active_consent(), Case, ConsentRecord, DomainConfig, EvidenceItem, _load_case(), load_evidence_graph(), _next_day_nine()

### Community 108 - "upstream_mock_server.py"
Cohesion: 0.19
Nodes (5): Acceptance criteria (command-checkable), git_push(), read_file(), run_shell(), run_tests()

### Community 115 - "positionX"
Cohesion: 0.15
Nodes (12): addConflict(), alignCoordinates(), balance(), findSmallestWidthAlignment(), findType1Conflicts(), visitLayer(), findType2Conflicts(), scan() (+4 more)

### Community 116 - "suite.py"
Cohesion: 0.25
Nodes (5): _benchmark_mode(), run_decision_safety_evals(), run_eval_suite(), run_ragas_eval(), run_retrieval_comparison()

### Community 117 - "hi"
Cohesion: 0.09
Nodes (17): ca(), getCenterPoint(), ha, ho(), Hs, inRange(), inXRange(), inYRange() (+9 more)

### Community 133 - "main.py"
Cohesion: 0.09
Nodes (9): cloud_model_name(), is_cloud_configured(), available_providers(), resolve_cloud_provider(), health(), _ist_now_iso(), viewer(), test_model_agnostic_providers_report_online_and_local() (+1 more)

### Community 144 - "seed.py"
Cohesion: 0.26
Nodes (12): add_case(), add_consent(), add_evidence(), at(), ev_id(), ist(), main(), seed() (+4 more)

### Community 145 - "Verified baseline (what the agent confirmed on 3 Dec 2026)"
Cohesion: 0.15
Nodes (11): Global constraints (apply to every milestone), How to use this folder, Scope guardrail (from the source plan, verbatim intent), Standout Hackathon Plan — Executable Specs (M1–M3), Timeline (deadline: Sun 6 Dec noon IST), Verified baseline (what the agent confirmed on 3 Dec 2026), 2. Files to touch (exact paths), 3.3 Auth & loopback hardening (+3 more)

### Community 146 - "feasibleTree"
Cohesion: 0.16
Nodes (13): createRootNode(), CycleException, doGreedyFAS(), feasibleTree(), findMinSlackEdge(), greedyFAS(), isAcyclic(), shiftRanks() (+5 more)

### Community 147 - "PriorityQueue"
Cohesion: 0.28
Nodes (3): prim(), PriorityQueue, runDijkstra()

### Community 148 - "test_mcp_proxy.py"
Cohesion: 0.27
Nodes (10): _make_stub(), proxy_env(), _PushTracker, _run_async(), test_proxy_blocks_unverified_git_push_with_conflict(), test_proxy_destructive_shell_blocked_and_redacted(), test_proxy_lists_upstream_tools_and_status(), test_proxy_readonly_fastpath_creates_no_step() (+2 more)

### Community 149 - "test_gate.py"
Cohesion: 0.30
Nodes (10): _Draft, _graph(), _retrieval(), test_cloud_llm_sends_user_agent_and_parses_groq(), test_gate_allows_a_waiver_with_a_tier1_token(), test_gate_blocks_adversarial_waiver_phrasings(), test_gate_passes_a_grounded_draft(), test_gate_refuses_an_ungrounded_rule_id() (+2 more)

### Community 151 - "DraftOutput"
Cohesion: 0.17
Nodes (16): build_prompt(), draft_with_cloud(), draft_with_ollama(), OllamaUnavailable, _call_cloud(), _call_ollama(), DraftOutput, DraftResponse (+8 more)

### Community 152 - "Spec M3 — Standout Feature #2: `trustchain-mcp proxy` + Live Firewall Demo"
Cohesion: 0.14
Nodes (13): 1. Context, 2. Files to touch (exact paths), 3.2 4-Stage Firewall Pipeline (handler), 3.3 CLI integration (app/mcp/cli.py), 3.4 Runnable demo & mock upstream (examples/mcp-proxy/), 3.5 Workbench live poll & scoped HITL UX (viewer.html), 3.6 Optional stretch (only if M3 core is done before Sat evening), 3. Contract / implementation deltas (+5 more)

### Community 153 - "client.ts"
Cohesion: 0.36
Nodes (6): 1.3 `trustchain-ai init` Generates a Broken Quickstart Snippet, createTrustChain(), isTransportError(), TrustChainClient, resolvePack(), TrustChainConfig

### Community 163 - "record_outcome"
Cohesion: 0.23
Nodes (7): AlreadyRecorded, _bucket_dict(), NoPrediction, _now_iso(), read_calibration(), record_outcome(), calibration()

### Community 164 - "Forge Plan — M3: Standout Feature #2 (`trustchain-mcp proxy` + Live Firewall Demo)"
Cohesion: 0.15
Nodes (13): Assumptions, Assumptions, Assumptions, Forge Plan — M3: Standout Feature #2 (`trustchain-mcp proxy` + Live Firewall Demo), Non-goals, Premium UI + scalability pass (3 Dec 2026), Risks / unknowns, Rollback (+5 more)

### Community 165 - "RemoteTrustBridge"
Cohesion: 0.21
Nodes (3): 1.4 `RemoteTrustBridge.commitStep()` Silently Drops `observations`, RemoteTrustBridge, CommitStepInput

### Community 166 - "sqlite3"
Cohesion: 0.08
Nodes (20): get_ollama_rss(), main(), measure_once(), p50(), p95(), post(), main(), test_seed_counts_and_contract() (+12 more)

### Community 167 - "s"
Cohesion: 0.07
Nodes (29): bo, _calculateBarIndexPixels(), De(), Fn(), getMaxOverflow(), _getRuler(), _getStackCount(), _getStackIndex() (+21 more)

### Community 176 - "sdk.test.ts"
Cohesion: 0.12
Nodes (10): anchorValue(), canonicalJson(), parseHmacKey(), safeHexEqual(), signBlock(), verifyChain(), ChainVerification, tempDirs (+2 more)

### Community 177 - "problem"
Cohesion: 0.16
Nodes (27): load_latest_eval_report(), add_run_evidence(), analytics(), approve_run_route(), _check_admin_token(), commit_run_step(), create_run(), create_run_outcome() (+19 more)

### Community 179 - "networkSimplex"
Cohesion: 0.15
Nodes (14): assignCutValue(), decrementOrRemoveEntry(), dfsAssignLowLim(), edgeArgsToId(), edgeObjToId(), enterEdge(), exchangeEdges(), initCutValues() (+6 more)

### Community 183 - "_Prebuilt"
Cohesion: 0.13
Nodes (6): test_mcp_streamable_http_mount(), Api, _Prebuilt, rag_index(), test_qdrant_persistent_and_rule_ingest(), test_v2_api_explain_analytics_evals_and_graph()

### Community 191 - "get_conn"
Cohesion: 0.05
Nodes (28): 8. Evidence log, Global gotchas (anti-hallucination), 1. Context, 3.2 Outcome bucket attribution & learning precision, 3.4 MCP one-time init + async LLM + TS parity, 3.5 Live measured LLM benchmark & doc sync, 3. Contract / implementation deltas, 5. Test command (full gate) (+20 more)

### Community 194 - "agent_trace.py"
Cohesion: 0.12
Nodes (26): Reuse, 3.1 Scoped single-use approval leases, 4. Acceptance criteria (each checkable by a command), 6. Constraints, _agent_head_seq(), _agent_prev_hash(), approve_run(), attribute_run_miss() (+18 more)

### Community 198 - "Spec M-FIN — Verification & Final Freeze Checklist (post-M3)"
Cohesion: 0.20
Nodes (9): 1. Context, 2. Gate 1 — Automated suites, 3. Gate 2 — Live end-to-end verification, 4. Gate 3 — Graph & repo submission hygiene (AGENTS.md §3 & §6), 5. Gate 4 — Submission artifacts (Sun 6 Dec noon IST), 6. Constraints, 7. Out of scope, 8. Gotchas / traps (+1 more)

### Community 200 - "buildState"
Cohesion: 0.18
Nodes (8): addBorderNode(), addBorderSegments(), dfs(), addDummyNode(), filterOutLinks(), List, uniqueId(), unlink()

### Community 201 - "updateElements"
Cohesion: 0.33
Nodes (3): Bn(), _calculateBarValuePixels(), updateElements()

### Community 202 - "test_trustchain.py"
Cohesion: 0.36
Nodes (8): _run(), test_conflict_flagged(), test_night_call_blocked(), test_outcome_moves_confidence(), test_tamper_head_truncated(), test_tamper_turns_ledger_red(), test_trace_exports_and_verifies(), test_waiver_refused()

### Community 206 - "Every Feature Explained Simply (Zero Jargon)"
Cohesion: 0.25
Nodes (7): 1. Data Trust & Rule Checks Before Acting, 2. Shadow Mode, Human Approval & Signed Receipts, 3. Outcome Feedback & Regression Replay, 4. The Port `8080` Dashboard (7 Views), Every Feature Explained Simply (Zero Jargon), TrustChain AI — Plain-English Feature Guide & Status, What Is TrustChain AI? (In One Sentence)

### Community 211 - ".getLabels"
Cohesion: 0.22
Nodes (7): buildTicks(), getPixelForTick(), getPixelForValue(), go(), init(), parse(), po()

### Community 212 - "hmac_missing_handler"
Cohesion: 0.28
Nodes (4): api_guard(), hmac_missing_handler(), unhandled_handler(), validation_handler()

### Community 215 - "attribution.py"
Cohesion: 0.43
Nodes (4): _ablation_blame(), attribute_miss(), _conflict_blame(), _stale_blame()

### Community 222 - "Forge Plan — Phase 1: Repo Skeleton + Health Endpoint"
Cohesion: 0.33
Nodes (6): Acceptance checks, Acceptance checks, Forge Plan — Phase 1: Repo Skeleton + Health Endpoint, Rollback, Stages, Test command

### Community 224 - "Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol"
Cohesion: 0.50
Nodes (4): Acceptance checks, Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol, Rollback, Stages

### Community 225 - "KuzuGraphStore"
Cohesion: 0.12
Nodes (7): 4. De-Bloat Plan — Cut AI Slop & Over-Engineering, explain_run(), KuzuGraphStore, _serialize_kuzu_val(), lifespan(), _load_dotenv_if_not_testing(), set_shared_runtime()

### Community 226 - "Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify"
Cohesion: 0.33
Nodes (6): Acceptance checks, Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify, Ponytail Review (for future phases), Rollback, Stages, Test command

### Community 227 - "Forge Plan — Phase 2: Deterministic Core"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 2: Deterministic Core, Rollback, Stages, Test command

### Community 229 - "Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter, Rollback, Stages, Test command

### Community 230 - "Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh, Rollback, Stages, Test command

### Community 231 - "Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync"
Cohesion: 0.40
Nodes (5): Acceptance criteria (each command-checkable), Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync, Non-goals, Reuse, Steps (commit-sized, each ends with a check)

### Community 235 - "Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)"
Cohesion: 0.50
Nodes (4): Acceptance criteria (command-checkable), Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator), Non-goals, Steps (commit-sized)

### Community 281 - "Scalability — TrustChain AI"
Cohesion: 0.15
Nodes (12): 1. What the system is today, 2. Measured baseline, 3. What shipped in this pass, 4.1 Single writer (first wall), 4.2 Process-local vector index, 4.3 Run list is a full scan of the recent window, 4.4 Chain verification is O(steps) per call, 4.5 Demo-scale graph store (+4 more)

### Community 413 - "1. API-level E2E results (45/45)"
Cohesion: 0.09
Nodes (21): 1. API-level E2E results (45/45), 2. Viewer static verification, 3. M3 firewall demo, 4. Findings during testing (already resolved), 5. Recommended fixes / follow-ups, 6. Manual browser walkthrough (when a browser is available), 7. How to re-run, 8. Final UI verification (3 Dec 2026) (+13 more)

## Knowledge Gaps
- **10 isolated node(s):** `ai`, `@anthropic-ai/sdk`, `@google/genai`, `@modelcontextprotocol/sdk`, `openai` (+5 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1293 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **127 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `v()` connect `a` to `chart.umd.min.js`, `n`, `Graph`?**
  _High betweenness centrality (0.041) - this node is a cross-community bridge._
- **What connects `ai`, `@anthropic-ai/sdk`, `@google/genai` to the rest of the system?**
  _10 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `dagre.min.js` be split into smaller, more focused modules?**
  _Cohesion score 0.025967540574282147 - nodes in this community are weakly interconnected._
- **Why does `dfs()` connect `Graph` to `dagre.min.js`, `.node`, `feasibleTree`, `a`?**
  _High betweenness centrality (0.041) - this node is a cross-community bridge._
- **Should `test_trace_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11260504201680673 - nodes in this community are weakly interconnected._
- **Why does `evaluate_observations()` connect `pack_evals.py` to `app/cli.py`, `agent_trace.py`, `evaluate_observations`, `graph_store.py`, `packs.py`, `TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan`, `Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)`, `Verified baseline (what the agent confirmed on 3 Dec 2026)`, `EvidenceGraph`, `get_conn`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `chart.umd.min.js` be split into smaller, more focused modules?**
  _Cohesion score 0.031138228487271196 - nodes in this community are weakly interconnected._