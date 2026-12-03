# Graph Report - trustchain-agent-context-pack  (2026-12-03)

## Corpus Check
- 139 files · ~164,628 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 6, .example 1, .lock 1)

## Summary
- 2964 nodes · 6148 edges · 245 communities (121 shown, 124 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 766 edges (avg confidence: 0.83)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `10b4d5fe`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- dagre.min.js
- test_trace_api.py
- parse_ist
- chart.umd.min.js
- trace.py
- va
- pathlib
- providers.py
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
- test_issues_fixes.py
- tests/__init__.py
- package.json
- TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)
- TrustChain AI — Video Script (SNH SpectoV 2026 Submission)
- peerDependenciesMeta
- peerDependencies
- devDependencies
- Zt
- a
- Graph
- bo
- .node
- score_case
- localEngine.ts
- An
- test_milestone1_hardening.py
- n
- calculate_confidence
- applyWithChunking
- sqlite3
- app/cli.py
- problem
- Ns
- TrustRunHandle
- tn
- LocalTrustEngine
- full_pipeline.py
- conflicts.py
- bn
- hi
- RetrievalIndex
- TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan
- .outEdges
- _Prebuilt
- Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync
- positionX
- seed.py
- Fi
- get_conn
- main.py
- server.py
- pack_evals.py
- feasibleTree
- PriorityQueue
- test_trustchain.py
- test_gate.py
- .update
- bt
- Spec M3 — Standout Feature #2: `trustchain-mcp proxy` + Live Firewall Demo
- client.ts
- Cs
- generic_eval.py
- draft_with_ollama
- Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)
- RemoteTrustBridge
- validate_seed.py
- resolveDataElementOptions
- ai
- @anthropic-ai/sdk
- @google/genai
- @modelcontextprotocol/sdk
- openai
- tsup
- @types/node
- typescript
- sdk.test.ts
- routes.py
- s
- networkSimplex
- Spec M2 — Standout Feature #1: Counterfactual Policy Simulator
- rs
- agent_trace.py
- rag.py
- En
- packs.py
- Spec M-FIN — Verification & Final Freeze Checklist (post-M3)
- sn
- buildState
- ws
- u
- Every Feature Explained Simply (Zero Jargon)
- api_client
- _check_admin_token
- _Prebuilt
- Forge Plan — Phase 1: Repo Skeleton + Health Endpoint
- Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify
- .buildOrUpdateControllers
- Forge Plan — Phase 2: Deterministic Core
- record_outcome
- Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter
- post
- trustchain-ai
- Forge Plan — Phase 5: Viewer UI (Hero, Evidence, Conflicts, Confidence, Policy, Trace, Outcome)
- Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh
- Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol
- dfsFAS
- treeDepths
- hmac_missing_handler
- typing
- .constructor
- ca
- Hs
- build_prompt
- .getLabels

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
- `Steps (commit-sized)` --references--> `evaluate_observations()`  [INFERRED]
  .forge/plan.md → trustchain-ai/app/domain/generic_eval.py
- `2. Files to touch (exact paths)` --references--> `evaluate_observations()`  [INFERRED]
  .forge/standout-plan/02-milestone-2-policy-simulator.md → trustchain-ai/app/domain/generic_eval.py
- `3.1 `evaluate_observations` overrides (generic_eval.py L402–539)` --references--> `evaluate_observations()`  [INFERRED]
  .forge/standout-plan/02-milestone-2-policy-simulator.md → trustchain-ai/app/domain/generic_eval.py
- `2.6 Sync TS `LocalTrustEngine` Parity with Python` --references--> `LocalTrustEngine`  [INFERRED]
  issues.md → packages/sdk-ts/src/engine/localEngine.ts

## Import Cycles
- None detected.

## Communities (245 total, 124 thin omitted)

### Community 0 - "dagre.min.js"
Cohesion: 0.03
Nodes (25): compareWithBias(), components(), consumeUnsortable(), doResolveConflicts(), handleIn(), expandSubgraphs(), findCycles(), findOtherInnerSegmentNode() (+17 more)

### Community 1 - "test_trace_api.py"
Cohesion: 0.11
Nodes (27): _key(), _rows(), _run(), test_anchor_row_is_keyed_and_updated(), test_api_responses_are_no_store(), test_append_increments_seq_and_links(), test_case_route_shape(), test_concurrent_appends_keep_the_chain_valid() (+19 more)

### Community 2 - "parse_ist"
Cohesion: 0.15
Nodes (32): detect_conflicts(), parse_ist(), apply_mask(), run_decision_safety_evals(), _case(), _graph(), _item(), _manual_graph() (+24 more)

### Community 3 - "chart.umd.min.js"
Cohesion: 0.03
Nodes (57): addElements(), an(), ao(), at(), beforeDatasetDraw(), beforeDatasetsDraw(), beforeDraw(), beforeLayout() (+49 more)

### Community 4 - "trace.py"
Cohesion: 0.11
Nodes (17): post(), test_canonical_bytes_are_stable(), append_trace(), build_payload(), canonical(), _evidence_snapshot(), get_hmac_key(), get_trace() (+9 more)

### Community 5 - "va"
Cohesion: 0.06
Nodes (11): _a(), Eo, f(), initialize(), Oi(), p(), Si(), start() (+3 more)

### Community 6 - "pathlib"
Cohesion: 0.33
Nodes (5): get_ollama_rss(), main(), measure_once(), p50(), p95()

### Community 7 - "providers.py"
Cohesion: 0.18
Nodes (12): draft_with_cloud(), draft_with_ollama(), OllamaUnavailable, _call_cloud(), _call_ollama(), DraftOutput, DraftResponse, generate_json_with_provider() (+4 more)

### Community 8 - "plan.md"
Cohesion: 0.25
Nodes (7): Acceptance checks, Forge Plan — Phase 0.6: D2 conflict-routing lock, Forge Plan — Phase 0.7: hybrid retrieval stack lock, Forge Plan — Phase 9: V2 Agentic Middleware, MCP Server, Hybrid TS SDK & UI Audit, Stages, Stages, Stages

### Community 9 - "Js"
Cohesion: 0.07
Nodes (8): d(), Di(), Ie(), js(), Js, Xs(), Y(), ze()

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

### Community 41 - "test_issues_fixes.py"
Cohesion: 0.16
Nodes (13): adaptive_act_threshold(), _deterministic_lesson_text(), dismiss_lesson(), extract_and_store_lesson(), get_pack_source_weights(), list_learning_state(), match_lessons_for_step(), _now_iso() (+5 more)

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
Cohesion: 0.07
Nodes (13): ce(), de, he(), It(), kt(), mt(), Qs, qt() (+5 more)

### Community 53 - "a"
Cohesion: 0.09
Nodes (14): a(), aa(), afterDatasetsUpdate(), determineDataLimits(), getValueForPixel(), _i(), j(), ko (+6 more)

### Community 55 - "Graph"
Cohesion: 0.09
Nodes (20): addSubgraphConstraints(), buildBlockGraph(), buildLayerGraph(), buildLayoutGraph(), canonicalize(), dfs(), edgeArgsToObj(), findPath() (+12 more)

### Community 56 - "bo"
Cohesion: 0.10
Nodes (6): bo, configure(), H(), mo(), ne(), numeric()

### Community 57 - ".node"
Cohesion: 0.13
Nodes (36): adjust(), asNonCompoundGraph(), assignBucket(), assignNodeIntersects(), assignRankMinMax(), buildLayerMatrix(), buildState(), cleanup() (+28 more)

### Community 58 - "score_case"
Cohesion: 0.17
Nodes (8): _ablation_blame(), attribute_miss(), _conflict_blame(), _stale_blame(), _band(), score_case(), _score_insurance(), _score_loan()

### Community 59 - "localEngine.ts"
Cohesion: 0.09
Nodes (25): getFlag(), printHelp(), runCli(), DetectedProjectProfile, detectProjectProfile(), KNOWN_NODE_DEPS, KNOWN_PY_TOKENS, LocalStoreData (+17 more)

### Community 61 - "test_milestone1_hardening.py"
Cohesion: 0.13
Nodes (14): _fake_request(), _seed_blocked_git_push(), _start_coding_run(), test_active_approval_leases_helper(), test_approve_explicit_target_emits_destructive_override_and_resumes_once(), test_approve_lease_does_not_unlock_other_destructive_actions(), test_approve_lease_scoped_single_use(), test_approve_run_requires_target_when_no_blocked_step() (+6 more)

### Community 62 - "n"
Cohesion: 0.10
Nodes (27): Ae(), b(), Do(), e(), ei(), fs(), g(), gi() (+19 more)

### Community 63 - "calculate_confidence"
Cohesion: 0.12
Nodes (13): agreement(), _band(), calculate_confidence(), completeness(), disagreement_penalty(), final_confidence(), freshness(), _posterior() (+5 more)

### Community 64 - "applyWithChunking"
Cohesion: 0.29
Nodes (6): applyWithChunking(), longestPath(), dfs(), rank(), splitToChunks(), tightTreeRanker()

### Community 65 - "sqlite3"
Cohesion: 0.15
Nodes (8): active_consent(), Case, ConsentRecord, DomainConfig, EvidenceItem, _load_case(), load_evidence_graph(), _next_day_nine()

### Community 66 - "app/cli.py"
Cohesion: 0.09
Nodes (16): cmd_serve(), _configure_db_path(), ensure_dev_hmac_key(), format_run_markdown(), load_local_pack_if_present(), main(), replay_run_against_pack(), load_pack_file() (+8 more)

### Community 78 - "problem"
Cohesion: 0.15
Nodes (25): run_eval_suite(), add_run_evidence(), commit_run_step(), create_outcome(), create_run(), create_run_outcome(), dismiss_lesson_route(), evaluate_run_step() (+17 more)

### Community 79 - "Ns"
Cohesion: 0.05
Nodes (11): As(), Bn(), _calculateBarValuePixels(), jn, Ls(), Ns, g(), Rs() (+3 more)

### Community 80 - "TrustRunHandle"
Cohesion: 0.21
Nodes (12): 2.5 Harden the Claim Check / Citation Gate & TS Adapters, traceStep(), TraceStepOptions, wrapTool(), WrapToolOptions, OpenAICompatClientLike, wrapOpenAICompat(), trustchainVercelMiddleware() (+4 more)

### Community 82 - "LocalTrustEngine"
Cohesion: 0.21
Nodes (9): 1.5 `LocalTrustEngine` Lacks Write Locking on `store.json`, clamp(), LocalTrustEngine, normalizeValue(), scanAndRedactValue(), weightedMedian(), withStoreLock(), DomainPack (+1 more)

### Community 90 - "full_pipeline.py"
Cohesion: 0.12
Nodes (17): One-liner simplifications (completed), Ponytail Review (4 Dec 2026 — applied to Phases 1–4), Risk the user must know, What needs a test / assert (ponytail rule), What was skipped / could be deleted, template_for(), _case_summary(), FullPipelineResult (+9 more)

### Community 92 - "conflicts.py"
Cohesion: 0.14
Nodes (17): ConfidenceResult, _balance_delta(), Conflict, _distress(), _is_hard(), _make(), _pending_settlement(), _resolution() (+9 more)

### Community 99 - "bn"
Cohesion: 0.15
Nodes (4): bn, dn(), pn(), un()

### Community 101 - "hi"
Cohesion: 0.11
Nodes (23): ai(), dataset(), _e(), hi(), ho(), index(), inRange(), inXRange() (+15 more)

### Community 103 - "RetrievalIndex"
Cohesion: 0.12
Nodes (5): 2.4 Replace Brute-Force Re-Embedding in Non-RBI Pack Retrieval, RetrievalIndex, _rule_point_id(), _sparse_indices_values(), _tokens()

### Community 104 - "TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan"
Cohesion: 0.10
Nodes (19): 2.2 Fix `trace_learning.py` Weighting & Over-Broad Lesson Matching, 2.6 Sync TS `LocalTrustEngine` Parity with Python, 2. P1 — Architecture, Learning, Retrieval & Evaluation Integrity, 3.1 Auth, ReDoS & Cypher Hardening, 3.2 Per-Run Chain Verification & Kùzu Drift Repair, 3.3 Standardize `.trustchain/` Runtime Directory Across CLI & MCP, 3.4 Align `README.md` and `current-update.md` with Reality, 3. P2 — Security, Scaling, CLI, Docs & Runtime Polish (+11 more)

### Community 105 - ".outEdges"
Cohesion: 0.12
Nodes (15): assignOrder(), barycenter(), buildLayerGraphs(), calcCutValue(), crossCount(), dijkstra(), dijkstraAll(), floydWarshall() (+7 more)

### Community 106 - "_Prebuilt"
Cohesion: 0.12
Nodes (8): rag_index(), seeded_db(), main(), Api, _Prebuilt, rag_index(), test_qdrant_persistent_and_rule_ingest(), test_v2_api_explain_analytics_evals_and_graph()

### Community 107 - "Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync"
Cohesion: 0.40
Nodes (5): Acceptance criteria (each command-checkable), Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync, Non-goals, Reuse, Steps (commit-sized, each ends with a check)

### Community 108 - "positionX"
Cohesion: 0.15
Nodes (12): addConflict(), alignCoordinates(), balance(), findSmallestWidthAlignment(), findType1Conflicts(), visitLayer(), findType2Conflicts(), scan() (+4 more)

### Community 115 - "seed.py"
Cohesion: 0.26
Nodes (12): add_case(), add_consent(), add_evidence(), at(), ev_id(), ist(), main(), seed() (+4 more)

### Community 116 - "Fi"
Cohesion: 0.40
Nodes (3): Bi(), Fi(), zi()

### Community 117 - "get_conn"
Cohesion: 0.08
Nodes (10): 3.2 Outcome bucket attribution & learning precision, 3.4 MCP one-time init + async LLM + TS parity, 3.5 Live measured LLM benchmark & doc sync, 3. Contract / implementation deltas, init_db(), test_multi_step_agent_run_api_tamper_and_attribution(), test_viewer_exposes_agent_runs_workbench(), test_list_traces_surfaces_missing_hmac_key() (+2 more)

### Community 133 - "main.py"
Cohesion: 0.10
Nodes (6): cmd_reindex_kuzu(), KuzuGraphStore, _serialize_kuzu_val(), lifespan(), _load_dotenv_if_not_testing(), set_shared_runtime()

### Community 144 - "server.py"
Cohesion: 0.11
Nodes (18): 8. Evidence log, 3.1 `TrustChainMcpProxy` (app/mcp/proxy.py), explain_run(), build_mcp_server(), _ensure_db(), _get_graph(), _get_index(), resource_calibration() (+10 more)

### Community 145 - "pack_evals.py"
Cohesion: 0.12
Nodes (17): Reuse, 6. Constraints, 2.3 Fix Self-Fulfilling & Time-Decaying Replay Benchmark, get_db(), get_conn(), _compute_ece(), _load_eval_cases(), promote_run_to_eval() (+9 more)

### Community 146 - "feasibleTree"
Cohesion: 0.16
Nodes (13): createRootNode(), CycleException, doGreedyFAS(), feasibleTree(), findMinSlackEdge(), greedyFAS(), isAcyclic(), shiftRanks() (+5 more)

### Community 147 - "PriorityQueue"
Cohesion: 0.28
Nodes (3): prim(), PriorityQueue, runDijkstra()

### Community 148 - "test_trustchain.py"
Cohesion: 0.36
Nodes (8): _run(), test_conflict_flagged(), test_night_call_blocked(), test_outcome_moves_confidence(), test_tamper_head_truncated(), test_tamper_turns_ledger_red(), test_trace_exports_and_verifies(), test_waiver_refused()

### Community 149 - "test_gate.py"
Cohesion: 0.30
Nodes (10): _Draft, _graph(), _retrieval(), test_cloud_llm_sends_user_agent_and_parses_groq(), test_gate_allows_a_waiver_with_a_tier1_token(), test_gate_blocks_adversarial_waiver_phrasings(), test_gate_passes_a_grounded_draft(), test_gate_refuses_an_ungrounded_rule_id() (+2 more)

### Community 152 - "Spec M3 — Standout Feature #2: `trustchain-mcp proxy` + Live Firewall Demo"
Cohesion: 0.14
Nodes (13): 1. Context, 2. Files to touch (exact paths), 3.2 4-Stage Firewall Pipeline (handler), 3.3 CLI integration (app/mcp/cli.py), 3.4 Runnable demo & mock upstream (examples/mcp-proxy/), 3.5 Workbench live poll & scoped HITL UX (viewer.html), 3.6 Optional stretch (only if M3 core is done before Sat evening), 3. Contract / implementation deltas (+5 more)

### Community 153 - "client.ts"
Cohesion: 0.21
Nodes (11): 1.2 Outcome Learning Can Weaken Hard Escalation (`strong_signal` Bug), 1.3 `trustchain-ai init` Generates a Broken Quickstart Snippet, 1.4 `RemoteTrustBridge.commitStep()` Silently Drops `observations`, 1.6 `hybrid` Mode Silently Swallows Server Validation Errors & Splits State, 1.7 Hardcoded Fake Telemetry in `viewer.html` Contradicts Honesty Rules, 1. P0 — Critical Correctness, Quickstart & Credibility Bugs, createTrustChain(), TrustChainClient (+3 more)

### Community 162 - "generic_eval.py"
Cohesion: 0.12
Nodes (19): _clamp(), normalize_value(), 8. Gotchas / traps, 1.1 `rbi_loan_recovery` Policy Mask Rules Are Silent No-Ops in V2, 2.1 Unify Split-Brain Phase A vs. V2 Engines, _active_approval_leases(), apply_pack_mask(), _canonical_token() (+11 more)

### Community 163 - "draft_with_ollama"
Cohesion: 0.13
Nodes (11): cloud_model_name(), is_cloud_configured(), available_providers(), is_ollama_reachable(), resolve_cloud_provider(), run_ragas_eval(), _default_draft(), health() (+3 more)

### Community 164 - "Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)"
Cohesion: 0.17
Nodes (12): Acceptance criteria (command-checkable), Assumptions, Assumptions, Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator), Non-goals, Risks / unknowns, Risks / unknowns, Rollback (+4 more)

### Community 166 - "validate_seed.py"
Cohesion: 0.23
Nodes (7): test_seed_counts_and_contract(), _evidence_ts(), _evidence_value(), main(), _rows(), _scalar(), validate()

### Community 167 - "resolveDataElementOptions"
Cohesion: 0.17
Nodes (9): Fn(), getLabelAndValue(), getMaxOverflow(), $n, parseArrayData(), parseObjectData(), parsePrimitiveData(), resolveDataElementOptions() (+1 more)

### Community 176 - "sdk.test.ts"
Cohesion: 0.12
Nodes (10): anchorValue(), canonicalJson(), parseHmacKey(), safeHexEqual(), signBlock(), verifyChain(), ChainVerification, tempDirs (+2 more)

### Community 177 - "routes.py"
Cohesion: 0.11
Nodes (21): load_latest_eval_report(), AdversarialDraft, AlternativeIn, analytics(), DecisionRunRequest, EvalReplayRequest, EvalRunRequest, get_learning_state() (+13 more)

### Community 178 - "s"
Cohesion: 0.11
Nodes (20): _calculateBarIndexPixels(), De(), getPixelForTick(), getPixelForValue(), _getRuler(), _getStackCount(), _getStackIndex(), _getStacks() (+12 more)

### Community 179 - "networkSimplex"
Cohesion: 0.15
Nodes (14): assignCutValue(), decrementOrRemoveEntry(), dfsAssignLowLim(), edgeArgsToId(), edgeObjToId(), enterEdge(), exchangeEdges(), initCutValues() (+6 more)

### Community 183 - "Spec M2 — Standout Feature #1: Counterfactual Policy Simulator"
Cohesion: 0.17
Nodes (11): 1. Context, 2. Files to touch (exact paths), 3.1 `evaluate_observations` overrides (generic_eval.py L402–539), 3.2 `simulate_pack_policy(...)` in `pack_evals.py`, 3.3 API contract (routes.py), 3.4 UI panel inside `#view-analytics` (viewer.html L635), 3. Contract / implementation deltas, 4. Acceptance criteria (each checkable by a command) (+3 more)

### Community 194 - "agent_trace.py"
Cohesion: 0.10
Nodes (32): Global gotchas (anti-hallucination), 1. Context, 3.1 Scoped single-use approval leases, 4. Acceptance criteria (each checkable by a command), 5. Test command (full gate), 6. Constraints, 7. Out of scope, 8. Gotchas / traps (+24 more)

### Community 197 - "packs.py"
Cohesion: 0.14
Nodes (8): CitationGuardSpec, DomainPack, MaskRuleSpec, NumericDeltaRule, PackRegistry, parse_pack(), test_pack_require_citations_and_per_pack_bm25(), test_citation_gate_and_security_guards()

### Community 198 - "Spec M-FIN — Verification & Final Freeze Checklist (post-M3)"
Cohesion: 0.20
Nodes (9): 1. Context, 2. Gate 1 — Automated suites, 3. Gate 2 — Live end-to-end verification, 4. Gate 3 — Graph & repo submission hygiene (AGENTS.md §3 & §6), 5. Gate 4 — Submission artifacts (Sun 6 Dec noon IST), 6. Constraints, 7. Out of scope, 8. Gotchas / traps (+1 more)

### Community 200 - "buildState"
Cohesion: 0.18
Nodes (8): addBorderNode(), addBorderSegments(), dfs(), addDummyNode(), filterOutLinks(), List, uniqueId(), unlink()

### Community 201 - "ws"
Cohesion: 0.14
Nodes (12): be(), ct(), ge(), gs(), ms(), pe(), ps(), _s() (+4 more)

### Community 206 - "Every Feature Explained Simply (Zero Jargon)"
Cohesion: 0.25
Nodes (7): 1. Data Trust & Rule Checks Before Acting, 2. Shadow Mode, Human Approval & Signed Receipts, 3. Outcome Feedback & Regression Replay, 4. The Port `8080` Dashboard (7 Views), Every Feature Explained Simply (Zero Jargon), TrustChain AI — Plain-English Feature Guide & Status, What Is TrustChain AI? (In One Sentence)

### Community 214 - "_check_admin_token"
Cohesion: 0.18
Nodes (12): Global constraints (apply to every milestone), How to use this folder, Scope guardrail (from the source plan, verbatim intent), Standout Hackathon Plan — Executable Specs (M1–M3), Timeline (deadline: Sun 6 Dec noon IST), Verified baseline (what the agent confirmed on 3 Dec 2026), 2. Files to touch (exact paths), 3.3 Auth & loopback hardening (+4 more)

### Community 219 - "Forge Plan — Phase 1: Repo Skeleton + Health Endpoint"
Cohesion: 0.33
Nodes (6): Acceptance checks, Acceptance checks, Forge Plan — Phase 1: Repo Skeleton + Health Endpoint, Rollback, Stages, Test command

### Community 222 - "Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify"
Cohesion: 0.33
Nodes (6): Acceptance checks, Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify, Ponytail Review (for future phases), Rollback, Stages, Test command

### Community 224 - "Forge Plan — Phase 2: Deterministic Core"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 2: Deterministic Core, Rollback, Stages, Test command

### Community 225 - "record_outcome"
Cohesion: 0.20
Nodes (7): AlreadyRecorded, _bucket_dict(), NoPrediction, _now_iso(), read_calibration(), record_outcome(), calibration()

### Community 226 - "Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter, Rollback, Stages, Test command

### Community 227 - "post"
Cohesion: 0.20
Nodes (5): main(), post(), test_mcp_streamable_http_mount(), test_oversized_body_is_413(), test_redteam_adversarial_draft_refused_and_signed()

### Community 229 - "Forge Plan — Phase 5: Viewer UI (Hero, Evidence, Conflicts, Confidence, Policy, Trace, Outcome)"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 5: Viewer UI (Hero, Evidence, Conflicts, Confidence, Policy, Trace, Outcome), Rollback, Stages, Test command

### Community 230 - "Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh"
Cohesion: 0.40
Nodes (5): Acceptance checks, Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh, Rollback, Stages, Test command

### Community 231 - "Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol"
Cohesion: 0.50
Nodes (4): Acceptance checks, Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol, Rollback, Stages

### Community 235 - "hmac_missing_handler"
Cohesion: 0.28
Nodes (4): api_guard(), hmac_missing_handler(), unhandled_handler(), validation_handler()

### Community 236 - "typing"
Cohesion: 0.22
Nodes (3): check_run_circuit_breaker(), _walk(), _scan_text()

### Community 237 - ".constructor"
Cohesion: 0.29
Nodes (6): Ci(), dt(), fe(), ks(), Sn(), wn()

### Community 238 - "ca"
Cohesion: 0.33
Nodes (3): ca(), ha, ra()

### Community 239 - "Hs"
Cohesion: 0.40
Nodes (3): getCenterPoint(), Hs, tooltipPosition()

### Community 240 - "build_prompt"
Cohesion: 0.50
Nodes (3): build_prompt(), test_draft_is_deterministic_with_seed(), test_draft_matches_schema_and_measures_tokens()

### Community 241 - ".getLabels"
Cohesion: 0.40
Nodes (3): buildTicks(), init(), po()

## Knowledge Gaps
- **10 isolated node(s):** `ai`, `@anthropic-ai/sdk`, `@google/genai`, `@modelcontextprotocol/sdk`, `openai` (+5 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1251 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **124 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `dfs()` connect `Graph` to `dagre.min.js`, `.node`, `feasibleTree`, `n`?**
  _High betweenness centrality (0.053) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `evaluate_observations()` (e.g. with `Reuse` and `Risks / unknowns`) actually correct?**
  _`evaluate_observations()` has 11 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ai`, `@anthropic-ai/sdk`, `@google/genai` to the rest of the system?**
  _10 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `dagre.min.js` be split into smaller, more focused modules?**
  _Cohesion score 0.025967540574282147 - nodes in this community are weakly interconnected._
- **Why does `v()` connect `n` to `chart.umd.min.js`, `a`, `Graph`?**
  _High betweenness centrality (0.053) - this node is a cross-community bridge._
- **Should `test_trace_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10695187165775401 - nodes in this community are weakly interconnected._
- **Why does `evaluate_observations()` connect `generic_eval.py` to `agent_trace.py`, `app/cli.py`, `Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)`, `TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan`, `test_issues_fixes.py`, `pack_evals.py`, `get_conn`, `_check_admin_token`, `Spec M2 — Standout Feature #1: Counterfactual Policy Simulator`, `conflicts.py`, `calculate_confidence`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._