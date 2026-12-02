# Graph Report - trustchain-agent-context-pack  (2026-12-03)

## Corpus Check
- 120 files · ~128,236 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 6, .example 1, .lock 1)

## Summary
- 1636 nodes · 3333 edges · 87 communities (69 shown, 18 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 229 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a04dccb9`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- suite.py
- bench_scenarios.py
- seed.py
- get_conn
- localEngine.ts
- KuzuGraphStore
- agent_trace.py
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
- demo.sh
- tests/__init__.py
- package.json
- compilerOptions
- TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)
- TrustChain AI — Video Script (SNH SpectoV 2026 Submission)
- peerDependenciesMeta
- peerDependencies
- devDependencies
- providers.py
- test_agent_runs.py
- ollama_client.py
- HmacKeyMissing
- init_db
- test_pipeline_refuses_an_injected_waiver_draft
- trustchain-ai (TypeScript / npm SDK)
- ./adapters
- scripts
- demo.sh
- BaseModel
- trustchain-ai
- test_v2_features.py
- DraftResponse
- packs.py
- test_trace_api.py
- main.py
- routes.py
- trace.py
- test_gate.py
- json
- full_pipeline.py

## God Nodes (most connected - your core abstractions)
1. `RetrievalIndex` - 66 edges
2. `get_conn()` - 63 edges
3. `parse_ist()` - 41 edges
4. `EvidenceGraph` - 33 edges
5. `Api` - 33 edges
6. `apply_mask()` - 31 edges
7. `5. Test Requirements — `tests/test_deterministic.py`` - 30 edges
8. `problem()` - 29 edges
9. `run_full_pipeline()` - 26 edges
10. `detect_conflicts()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `8. Evidence log` --references--> `seed()`  [INFERRED]
  current-update.md → trustchain-ai/scripts/seed.py
- `3.1 Header (sticky, 64 px, `canvas`)` --references--> `Conflict`  [INFERRED]
  docs/frontend-design.md → trustchain-ai/app/domain/conflicts.py
- `9. Demo and video script (5 minutes, 3 beats + proof)` --references--> `verify_chain()`  [INFERRED]
  requirements/01-prd.md → trustchain-ai/app/domain/trace.py
- `The 5-Minute, 3-Beat Live Demo Arc` --references--> `verify_chain()`  [INFERRED]
  requirements/04-deep-research.md → trustchain-ai/app/domain/trace.py
- `6.11 F11 — Demo data` --references--> `seed()`  [INFERRED]
  requirements/01-prd.md → trustchain-ai/scripts/seed.py

## Import Cycles
- None detected.

## Communities (87 total, 18 thin omitted)

### Community 0 - "suite.py"
Cohesion: 0.16
Nodes (4): _benchmark_mode(), run_eval_suite(), run_ragas_eval(), run_retrieval_comparison()

### Community 1 - "bench_scenarios.py"
Cohesion: 0.07
Nodes (17): main(), get_ollama_rss(), main(), measure_once(), p50(), p95(), post(), main() (+9 more)

### Community 2 - "seed.py"
Cohesion: 0.18
Nodes (13): add_case(), add_consent(), add_evidence(), at(), ev_id(), ist(), main(), seed() (+5 more)

### Community 3 - "get_conn"
Cohesion: 0.05
Nodes (69): build_query_text(), get_db(), get_conn(), _ablation_blame(), attribute_miss(), _conflict_blame(), _stale_blame(), completeness() (+61 more)

### Community 4 - "localEngine.ts"
Cohesion: 0.05
Nodes (52): dir, hmacKey, traceStep(), TraceStepOptions, OpenAICompatClientLike, wrapOpenAICompat(), trustchainVercelMiddleware(), createTrustChain() (+44 more)

### Community 5 - "KuzuGraphStore"
Cohesion: 0.12
Nodes (9): _confidence_route(), explain_run(), explain_trace(), KuzuGraphStore, _serialize_kuzu_val(), lifespan(), _load_dotenv_if_not_testing(), _get_graph() (+1 more)

### Community 6 - "agent_trace.py"
Cohesion: 0.20
Nodes (15): _agent_head_seq(), _agent_prev_hash(), attribute_run_miss(), commit_agent_step(), evaluate_step_action(), get_run_trace(), list_runs(), _load_run_observations() (+7 more)

### Community 7 - "TrustChain AI — Database Schema"
Cohesion: 0.05
Nodes (38): Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks, Acceptance checks (+30 more)

### Community 8 - "TrustChain AI — Fresh-Slate Approach (deep dive)"
Cohesion: 0.05
Nodes (36): 10. `GET /`, 11. `GET /api/v1/health`, 12. Cross-cutting behaviour, 13. Gaps and decisions (surface these in `../requirements/design.md`), 1. Conventions, 2. Endpoint map, 3. Pipeline behind `POST /api/v1/decisions/run`, 4. `POST /api/v1/decisions/run` (+28 more)

### Community 9 - "Phase 5 — Viewer UI (Functional Timeline; Run the 11-Check UI Loop to Green)"
Cohesion: 0.06
Nodes (35): Border Radius Scale, Brand & Accent, Breakpoints, Buttons, Cards & Containers, Collapsing Strategy, Colors, Components (+27 more)

### Community 10 - "The prompt"
Cohesion: 0.07
Nodes (29): 10. Final technology decisions, 1. The architecture decision, 2. Recommended V2 stack, 3. Decisions about the major frameworks, 4. LLM configuration for a 16 GB RAM, 10-core laptop, 5. Data and audit architecture, 6. Security and privacy requirements, 7. Development dependencies and quality gates (+21 more)

### Community 11 - "SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)"
Cohesion: 0.07
Nodes (29): 10. Differentiation (why this wins #1), 11. Non-functional requirements, 12. Originality and disclosure, 13. Grading (official SNH rules, verified live 2 Dec 2026), 14. Timeline and milestones, 15. Risks and mitigations, 16. Decisions log, 1. Product overview (+21 more)

### Community 12 - "TrustChain AI — Rubric Coverage & Gap Audit"
Cohesion: 0.07
Nodes (26): 1. What we take, what we leave, 2.1 Colour, 2.2 Contrast (measured, WCAG 2.2), 2.3 Type, 2.4 Shape and space, 2. Tokens (exact), 3.1 Header (sticky, 64 px, `canvas`), 3.2 Decision hero (32 px padding, 24 px radius) (+18 more)

### Community 13 - "TrustChain AI"
Cohesion: 0.08
Nodes (24): 0. Startup Ritual (run before touching anything), 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient (Read These First — in this order), 2. Plan — Task Breakdown (with time estimates), 3. Acceptance Criteria (all must exit 0), 4. Constraints & Non-Negotiables, 5. Test Requirements (this phase) (+16 more)

### Community 14 - "TrustChain AI — Submission Checklist"
Cohesion: 0.08
Nodes (23): 0. Startup Ritual, 10. Graph Update, 11. Update `../current-update.md` §8, 12. Next Phase, 1. Orient, 2. Plan — Build Order with Time Estimates, 3. The 11 UI Checks (inlined from `current-update.md §5`) — exit gate, 4. Acceptance Criteria (checkable) (+15 more)

### Community 15 - "TrustChain AI — Agent Operating Rules"
Cohesion: 0.09
Nodes (22): 10. Final Submission Summary (6 Dec 2026), 1. What this file is, 2. Normative read order, 3. Phase protocol — Forge end to end, 4. Graphify protocol, 5. UI loop — run until every frontend check passes, 6. Current state, 7. Phase map (Phase A: Hackathon 2–6 Dec) (+14 more)

### Community 16 - "3. D19 — Confidence Components (Locked)"
Cohesion: 0.05
Nodes (40): 0. D9 — Insurance domain mapping (locked), 1.1 Severity predicate, 1.2 Routing, 1.3 Trace invariants, 1.4 Meera fixture, 1.5 Acceptance tests, 1. D2 — Conflict severity and routing, 3.1 Completeness (+32 more)

### Community 17 - "TrustChain AI — Updated Technology Stack (V2)"
Cohesion: 0.06
Nodes (29): Data, Honest scope, Provenance and Disclosure, Rules, Third-party components, What was built, and when, 1.1 Operational docs (not normative), 1. Source-of-truth hierarchy (+21 more)

### Community 18 - "TrustChain AI — Agent Context Pack (read in this order)"
Cohesion: 0.10
Nodes (19): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Verification Steps (+11 more)

### Community 19 - "RetrievalIndex"
Cohesion: 0.09
Nodes (13): RetrievalIndex, _rule_point_id(), _sparse_indices_values(), _tokens(), 4. Test Requirements, rag_index(), test_pack_scoped_rag_retrieval(), test_reranker_fallback_to_rrf() (+5 more)

### Community 20 - "SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)"
Cohesion: 0.11
Nodes (17): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 5. Constraints, 6. Verification Steps (+9 more)

### Community 21 - "TrustChain AI — Benchmark Template"
Cohesion: 0.11
Nodes (17): 0. Startup Ritual, 10. Update `../current-update.md` §8, 11. Next Phase, 1. Orient, 2. Plan — Module Specs with Code Contracts, 3. Acceptance Criteria (all must exit 0), 5. Constraints, 6. Verification Steps (+9 more)

### Community 22 - "test_trustchain.py"
Cohesion: 0.06
Nodes (46): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Code Contracts, 3. Acceptance Criteria (all must exit 0), 4. Constraints, 5. Verification Steps, 6. Review Checklist (+38 more)

### Community 23 - "Phase 1 — Repo Skeleton + Health Endpoint"
Cohesion: 0.11
Nodes (18): 0. Startup Ritual, 10. Next Phase, 1. The problem, stated precisely, 2. Tasks, 3. Test Requirements — Acceptance Criteria (all must exit 0), 4. Constraints, 5. Review Checklist, 6. Verification (+10 more)

### Community 24 - "Phase 2 — Deterministic Core (Evidence, Scorer, Conflicts, Confidence, Mask)"
Cohesion: 0.11
Nodes (17): 0. Startup Ritual, 10. Next Phase, 1. Orient, 2. Plan — Deliverables with Time Estimates, 3. Acceptance Criteria, 4. Constraints (honesty guardrails — rubric §9), 5. Verification Steps, 6. Review Checklist (+9 more)

### Community 25 - "Phase 3 — RAG + Citation Gate + Ollama JSON Mode"
Cohesion: 0.11
Nodes (17): 5-Day Execution & Strict Cut-Order Schedule, Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model, Clean Error Attribution in 40 Lines of Python, Exact Scoring & Routing Formula, Key Engineering Baseline, Minimal 7-Key `decision_trace.json` Contract (SQLite + Exportable JSON), Q1. Rule-Based Priors Plus Beta-Binomial Updates Beat Isotonic Regression at n = 20, Q2. A 7-Key Hybrid Schema Combines W3C PROV-O Lineage With OpenTelemetry Span Timing (+9 more)

### Community 26 - "Phase 4 — Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Orient, 2. Plan — Final Steps, 3. Acceptance Criteria, 4. Constraints (non-negotiable), 5. Verification Steps, 6. Review Checklist, 7. Rollback (+8 more)

### Community 27 - "Phase 6 — Seed Replay (20 Outcomes), Benchmarks, Golden Retrieval Eval, 6/6 Tests, Full demo.sh"
Cohesion: 0.12
Nodes (16): 0. Startup Ritual, 1. Drill matrix — each drill has a pass condition, 2. Tasks, 3. Test Requirements — Acceptance Criteria, 4. Constraints, 5. Review Checklist, 6. Rollback, 7. Graph update (+8 more)

### Community 28 - "Phase 7 — README, PPT Outline, Video Script, Submission Package"
Cohesion: 0.12
Nodes (15): 10. Resolved stack decisions (override here if you disagree), 1. The stack in one table, 2. Python dependencies (exact), 3. Retrieval / RAG (Phase A), 4. LLM configuration, 5. Database, 6. Trace / HMAC, 7. Secrets & env (+7 more)

### Community 29 - "Phase 8 — Freeze, Fresh-Clone Final Test, Submit (No Code)"
Cohesion: 0.13
Nodes (14): 1. Invariants, 2. PRAGMAs (every connection), 3. DDL, 4.1 `cases`, 4.2 `evidence_items`, 4.3 `consent_ledger`, 4.4 `traces`, 4.5 `outcomes` (+6 more)

### Community 30 - "TrustChain AI — Phase Execution Guides"
Cohesion: 0.14
Nodes (13): 10. Honest risks (fresh slate), 1. The approach in one paragraph, 2. What changes vs. the research file (read this first), 3. What stays from the research (the parts that win), 4. Tech stack (exact, fresh slate — no substitutions without asking), 5. Exact features (12 — same list, fresh build), 6. The 7-key trace (exact contract — note the corrected rule ID), 7. Differentiation — why this wins #1 (+5 more)

### Community 31 - "trustchain-ai"
Cohesion: 0.15
Nodes (12): Agent Prompt — Build TrustChain AI from a Fresh Slate (SUPERSEDES the RecoverIQ-clone prompt), API endpoints (exact), Day plan (hold to it; cut in this order if behind: attribution → 20-case replay down to 8–10 cases → dashboard polish; never cut the trace JSON, the conflict demo, the tamper check, or the video), Hard rules, Repo layout (create exactly this), Stack (exact — no substitutions without asking), Step 1 — Skeleton first (Wed night, before any TrustChain logic), Step 2 — Build the modules (deterministic-first) (+4 more)

### Community 32 - "Phase 0.8 — Public Repo Hygiene & Provenance (do TODAY, before Phase 1)"
Cohesion: 0.15
Nodes (12): Behaviour decisions already locked (the agent must not re-derive them), Current Status (2 Dec 2026), Emergency Cut Order (If Behind), Forge Flow (Every Phase), Graphify Protocol, Key Documents (Read Order), Non-Negotiables (All Phases), Phase Dependencies (+4 more)

### Community 33 - "server.py"
Cohesion: 0.12
Nodes (17): build_mcp_server(), _ensure_db(), _get_index(), resource_calibration(), resource_packs(), resource_run(), set_shared_runtime(), trustchain_commit_step() (+9 more)

### Community 34 - "Provenance and Disclosure"
Cohesion: 0.17
Nodes (11): AI tools, Deadline, Judging, Originality — resolved 2 Dec 2026 (fresh slate), PPT format (5 sections, in order + AI checklist), SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026), Team / eligibility, Unresolved — needs SpectoV's answer (not stated anywhere) (+3 more)

### Community 35 - "seed.py"
Cohesion: 0.17
Nodes (11): 1. Official rubric, 2. Feature matrix (PRD F1–F12), 3. Problem statement — 11 requirements, 4. AI checklist (PPT section 04 + checklist), 5. Rival differentiation table (Innovation 20 %), 6.1 Behaviour constants and locked routing rules, 6. Architecture decisions — re-verified, 7. Rubric risk register (+3 more)

### Community 36 - "TrustChain AI"
Cohesion: 0.25
Nodes (7): 1. The 11 form fields, 2. PPT (5 sections, in order + checklist), 3. Video (max 5 min, 3 beats + proof — order fixed by PRD §9), 4. Pre-submit verification (do all of these), 5. Submission-day order (6 Dec), 6. Blockers to resolve before 6 Dec, TrustChain AI — Submission Checklist

### Community 37 - "ai/__init__.py"
Cohesion: 0.25
Nodes (7): 1. Read before every phase, 2. Run Forge end to end, 3. Keep Graphify current, 4. UI loop, 5. Non-negotiables, 6. Git protocol (mandatory), TrustChain AI — Agent Operating Rules

### Community 38 - "api/__init__.py"
Cohesion: 0.29
Nodes (6): 1. Runtime scenarios (PRD F12), 2. Retrieval quality (golden set) — Phase A: RRF only, 3. RAGAS metrics (dev-only), 4. Honesty rules, Reproducibility, TrustChain AI — Benchmark Template (Phase A)

### Community 39 - "generic_eval.py"
Cohesion: 0.11
Nodes (21): agreement(), _band(), calculate_confidence(), _clamp(), ConfidenceResult, disagreement_penalty(), final_confidence(), freshness() (+13 more)

### Community 40 - "app/__init__.py"
Cohesion: 0.33
Nodes (5): One-line instruction to give the agent with this folder, Priority — if two files disagree, the earlier one wins, Start here — every phase, TrustChain AI — Agent Context Pack (read in this order), What is NOT in this pack (do not add these)

### Community 41 - "demo.sh"
Cohesion: 0.33
Nodes (5): AI track (his track) — all 5, in plain words, Other tracks (for reference only — not his track), SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026), Submission (due Sun 6 Dec 2026, no time stated — aim morning/afternoon), Why AI-05 is the pick

### Community 42 - "tests/__init__.py"
Cohesion: 0.40
Nodes (4): Before you write, Levels, Ponytail, The smallest complete change

### Community 43 - "package.json"
Cohesion: 0.13
Nodes (14): bin, trustchain-ai, description, engines, node, files, keywords, license (+6 more)

### Community 44 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, declaration, esModuleInterop, forceConsistentCasingInFileNames, module, moduleResolution, outDir, resolveJsonModule (+6 more)

### Community 45 - "TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)"
Cohesion: 0.14
Nodes (13): Slide 10 — Honesty Rules (15s), Slide 11 — Submission Checklist (15s), Slide 12 — Thank You (10s), Slide 1 — Title (10s), Slide 2 — The Problem (20s), Slide 3 — Architecture Overview (20s), Slide 4 — Live Demo (90s), Slide 5 — The Audit Chain (30s) (+5 more)

### Community 46 - "TrustChain AI — Video Script (SNH SpectoV 2026 Submission)"
Cohesion: 0.17
Nodes (11): 0:00–0:10 — Hook (Title Card), 0:10–0:30 — The Problem, 0:30–0:55 — Architecture (Diagram Animation), 0:55–1:30 — Live Demo: The 5 Cases, 1:30–2:00 — Trace Chain & Verification, 2:00–2:20 — Outcomes & Calibration, 2:20–2:40 — Benchmarks & Retrieval, 2:40–2:55 — Honesty & Submission (+3 more)

### Community 47 - "peerDependenciesMeta"
Cohesion: 0.18
Nodes (11): optional, optional, optional, optional, optional, peerDependenciesMeta, ai, @anthropic-ai/sdk (+3 more)

### Community 48 - "peerDependencies"
Cohesion: 0.18
Nodes (11): peerDependencies, ai@>=4.0.0, @anthropic-ai/sdk@>=0.30.0, @google/genai@>=0.1.0, @modelcontextprotocol/sdk@>=1.0.0, openai@>=4.0.0, ai, @anthropic-ai/sdk (+3 more)

### Community 49 - "devDependencies"
Cohesion: 0.20
Nodes (9): devDependencies, tsup@^8.3.0, @types/node@^22.0.0, typescript@^5.7.0, vitest@^2.1.0, tsup, @types/node, typescript (+1 more)

### Community 50 - "providers.py"
Cohesion: 0.23
Nodes (6): _call_cloud(), _call_ollama(), generate_json_with_provider(), post_json(), ProviderUnavailable, strip_json_fences()

### Community 51 - "test_agent_runs.py"
Cohesion: 0.14
Nodes (3): test_model_agnostic_providers_report_online_and_local(), test_multi_step_agent_run_api_tamper_and_attribution(), test_viewer_exposes_agent_runs_workbench()

### Community 52 - "ollama_client.py"
Cohesion: 0.26
Nodes (6): build_prompt(), draft_with_cloud(), draft_with_ollama(), OllamaUnavailable, test_draft_is_deterministic_with_seed(), test_draft_matches_schema_and_measures_tokens()

### Community 53 - "HmacKeyMissing"
Cohesion: 0.22
Nodes (4): HmacKeyMissing, hmac_missing_handler(), unhandled_handler(), validation_handler()

### Community 54 - "init_db"
Cohesion: 0.20
Nodes (5): init_db(), main(), main(), test_db_init_creates_six_tables(), test_seed_counts_and_contract()

### Community 55 - "test_pipeline_refuses_an_injected_waiver_draft"
Cohesion: 0.33
Nodes (6): Acceptance checks, Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter, Rollback, Stages, Test command, test_pipeline_refuses_an_injected_waiver_draft()

### Community 56 - "trustchain-ai (TypeScript / npm SDK)"
Cohesion: 0.33
Nodes (5): CLI, Install, Model-Agnostic Adapters (Online + Local Ollama), Quickstart (Standalone Local Mode — Zero Python Required), trustchain-ai (TypeScript / npm SDK)

### Community 57 - "./adapters"
Cohesion: 0.40
Nodes (5): import, require, types, exports, ./adapters

### Community 58 - "scripts"
Cohesion: 0.40
Nodes (5): scripts, build, test, test:watch, typecheck

### Community 60 - "BaseModel"
Cohesion: 0.13
Nodes (17): AdversarialDraft, AlternativeIn, commit_run_step(), create_outcome(), create_run(), create_run_outcome(), DecisionRunRequest, evaluate_run_step() (+9 more)

### Community 69 - "DraftResponse"
Cohesion: 0.47
Nodes (5): _template_response(), DraftOutput, DraftResponse, _probe_draft(), fake_draft()

### Community 72 - "packs.py"
Cohesion: 0.11
Nodes (12): check_pack_citation_guards(), CitationGuardSpec, DomainPack, load_pack_file(), MaskRuleSpec, NumericDeltaRule, PackRegistry, parse_pack() (+4 more)

### Community 79 - "test_trace_api.py"
Cohesion: 0.11
Nodes (36): 4. Test Requirements — `tests/test_trace_api.py`, api(), Api, _key(), _Prebuilt, _rows(), _run(), test_anchor_row_is_keyed_and_updated() (+28 more)

### Community 97 - "main.py"
Cohesion: 0.14
Nodes (10): _default_draft(), cloud_model_name(), is_cloud_configured(), available_providers(), is_ollama_reachable(), resolve_cloud_provider(), health(), _ist_now_iso() (+2 more)

### Community 107 - "routes.py"
Cohesion: 0.14
Nodes (25): add_run_evidence(), analytics(), calibration(), EvalRunRequest, explain_run_route(), explain_trace_route(), export_trace(), get_case() (+17 more)

### Community 110 - "trace.py"
Cohesion: 0.14
Nodes (16): 5. Hash-chain contract (exact), verify_agent_chain(), anchor_value(), append_trace(), build_payload(), canonical(), _evidence_snapshot(), get_hmac_key() (+8 more)

### Community 116 - "test_gate.py"
Cohesion: 0.36
Nodes (11): check_citation_gate(), _Draft, _graph(), _retrieval(), test_gate_allows_a_waiver_with_a_tier1_token(), test_gate_blocks_adversarial_waiver_phrasings(), test_gate_passes_a_grounded_draft(), test_gate_refuses_an_ungrounded_rule_id() (+3 more)

### Community 122 - "json"
Cohesion: 0.14
Nodes (10): What needs a test / assert (ponytail rule), begin_immediate(), source_reliability_weights(), AlreadyRecorded, _bucket_dict(), NoPrediction, _now_iso(), read_calibration() (+2 more)

### Community 127 - "full_pipeline.py"
Cohesion: 0.14
Nodes (15): One-liner simplifications (completed), Ponytail Review (4 Dec 2026 — applied to Phases 1–4), Risk the user must know, What was skipped / could be deleted, _case_summary(), FullPipelineResult, run_full_pipeline(), _top_rules() (+7 more)

## Knowledge Gaps
- **1 isolated node(s):** `trustchain-ai`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 873 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_conn()` connect `get_conn` to `main.py`, `server.py`, `seed.py`, `test_v2_features.py`, `routes.py`, `test_trace_api.py`, `test_agent_runs.py`, `test_gate.py`, `init_db`, `test_pipeline_refuses_an_injected_waiver_draft`, `test_trustchain.py`, `json`, `full_pipeline.py`?**
  _High betweenness centrality (0.075) - this node is a cross-community bridge._
- **Are the 24 inferred relationships involving `RetrievalIndex` (e.g. with `run_full_pipeline()` and `_top_rules()`) actually correct?**
  _`RetrievalIndex` has 24 INFERRED edges - model-reasoned connections that need verification._
- **What connects `trustchain-ai` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `bench_scenarios.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06620209059233449 - nodes in this community are weakly interconnected._
- **Why does `seed()` connect `seed.py` to `get_conn`, `test_v2_features.py`, `SNH SpectoV 2026 — Exact Rules (read live 1 Dec 2026)`, `TrustChain AI — Agent Operating Rules`, `test_trace_api.py`, `init_db`, `test_pipeline_refuses_an_injected_waiver_draft`, `test_trustchain.py`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `EvidenceGraph` (e.g. with `build_query_text()` and `agreement()`) actually correct?**
  _`EvidenceGraph` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `get_conn` be split into smaller, more focused modules?**
  _Cohesion score 0.0515501968503937 - nodes in this community are weakly interconnected._