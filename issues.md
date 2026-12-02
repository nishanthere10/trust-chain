# TrustChain AI — Detailed Issues, Architecture Cleanup & Upgrade Plan

**Audit Date:** 3 Dec 2026  
**Baseline Checks Observed:** Python `uv run pytest -q` → `97 passed, 3 skipped` (Ollama absent); TS SDK `npm test` → `5 passed`.  
**Why This Doc Exists:** Existing tests pass while hiding critical logic bugs, broken quickstarts, diverging Python/TS engines, AI-jargon bloat, and rough UI visualizations. This document is the single action plan to fix all of them.

---

## Table of Contents
1. [P0 — Critical Correctness, Quickstart & Credibility Bugs](#1-p0--critical-correctness-quickstart--credibility-bugs)
2. [P1 — Architecture, Learning, Retrieval & Evaluation Integrity](#2-p1--architecture-learning-retrieval--evaluation-integrity)
3. [P2 — Security, Scaling, CLI, Docs & Runtime Polish](#3-p2--security-scaling-cli-docs--runtime-polish)
4. [De-Bloat Plan — Cut AI Slop & Over-Engineering](#4-de-bloat-plan--cut-ai-slop--over-engineering)
5. [High-Signal Replacement Features to Build](#5-high-signal-replacement-features-to-build)
6. [De-Buzzwording Rename Map (UI, Docs & Copy)](#6-de-buzzwording-rename-map-ui-docs--copy)
7. [UI Visualization & `viewer.html` Overhaul Plan](#7-ui-visualization--viewerhtml-overhaul-plan)
8. [Verification & Exit Checklist](#8-verification--exit-checklist)

---

## 1. P0 — Critical Correctness, Quickstart & Credibility Bugs

### 1.1 `rbi_loan_recovery` Policy Mask Rules Are Silent No-Ops in V2
- **Where:** `trustchain-ai/packs/rbi_loan_recovery.json` (lines 47–68), `trustchain-ai/app/domain/generic_eval.py` (`apply_pack_mask`, lines 275–329)
- **Root Cause:** All 5 `mask_rules` (`454Y(4)`, `454Y(5)`, `454P`, `454L`, `454AA`) only contain `rule_id` and `description`. None define `actions`, `require_min_tier`, `require_field_equals`, `require_tier1_token`, or `block_if_override_signal`. Running `rbi_loan_recovery` through `/api/v1/runs`, MCP, or the TS SDK silently passes every compliance rule as a no-op (even distress overrides are not masked).
- **Required Change:**
  - Extend `MaskRuleSpec` (`trustchain-ai/app/domain/packs.py`) and `localEngine.ts` with declarative time-window (`time_window_ist`), numeric threshold (`max_field_count` / `max_value`), and consent-override predicates—or explicitly route `rbi_loan_recovery` pack evaluations through a shared unified mask function.
  - Populate real predicates + `block_if_override_signal: true` in `rbi_loan_recovery.json`.
  - Add unit tests proving `rbi_loan_recovery` blocks after-hours, DND, weekly cap, visit notice, grievance, and distress signals in `evaluate_observations()`.

### 1.2 Outcome Learning Can Weaken Hard Escalation (`strong_signal` Bug)
- **Where:** `trustchain-ai/app/domain/generic_eval.py` (lines 376–408), `trustchain-ai/app/domain/confidence.py` (`disagreement_penalty`, lines 161–179), `trustchain-ai/app/domain/trace_learning.py` (`get_pack_source_weights`, lines 22–38)
- **Root Cause:** `strong_signal` checks `max(sigs) >= 0.85 and min(sigs) <= 0.15` where `sigs` is `norm * weight` and `weight = (1 / trust_tier) * mult`.
  - Any Tier-2/3/4 source has `weight <= 0.5`, so `strong_signal` can only trigger when a Tier-1 source is present.
  - If learning downweights a Tier-1 source (`mult < 0.85`), `norm * weight` drops below `0.85`, **disabling the `+20` penalty and `escalate_human` override**—violating monotonic safety tightening.
- **Required Change:** Compute `strong_signal` using unweighted normalized values (`norm`) gated by tier (`max_tier1_norm >= 0.85 and min_norm <= 0.15`), never multiplied by learned `mult`.

### 1.3 `trustchain-ai init` Generates a Broken Quickstart Snippet
- **Where:** `packages/sdk-ts/src/detect.ts` (lines 76–96), `packages/sdk-ts/src/engine/packs.ts` (`resolvePack`, lines 143–151)
- **Root Cause:** `detectProjectProfile()` sets `pack_id` to the sanitized `package.json` name (e.g. `my_app`) and emits `pack: "my_app"` in `.trustchain/trustchain.setup.ts`. `resolvePack()` only accepts `"generic_agent"`, `"coding_agent"`, or a file path, so running the generated snippet crashes immediately with `ENOENT`.
- **Required Change:**
  - Emit `pack: ".trustchain/pack.json"` in `detectProjectProfile()`'s generated snippet (and support auto-loading `.trustchain/pack.json` in `resolvePack()` when a non-built-in ID matches the local `.trustchain/pack.json` `pack_id`).
  - Add a test in `packages/sdk-ts/tests/sdk.test.ts` that runs `detectProjectProfile()` and passes the generated config directly into `createTrustChain()`.

### 1.4 `RemoteTrustBridge.commitStep()` Silently Drops `observations`
- **Where:** `packages/sdk-ts/src/engine/remoteBridge.ts` (lines 80–103), `packages/sdk-ts/src/engine/localEngine.ts` (lines 451–453), `trustchain-ai/app/api/routes.py` (`RunStepRequest`, line 666)
- **Root Cause:** `CommitStepInput` allows passing `observations`, and both `LocalTrustEngine` and FastAPI `RunStepRequest` consume them—but `RemoteTrustBridge.commitStep()` omits `observations` from the JSON POST body.
- **Required Change:** Map and send `observations` in `RemoteTrustBridge.commitStep()`, and add a test verifying remote payload serialization includes `observations`.

### 1.5 `LocalTrustEngine` Lacks Write Locking on `store.json`
- **Where:** `packages/sdk-ts/src/engine/localEngine.ts` (`load`/`save`, lines 110–119; `commitStep`, lines 445–539)
- **Root Cause:** `readFileSync` + `JSON.parse` + `writeFileSync` without locking means concurrent `wrapTool()` calls race, overwrite each other, reuse `seq` / `prev_hash`, and break the HMAC chain.
- **Required Change:** Wrap mutating operations (`startRun`, `recordEvidence`, `commitStep`, `recordOutcome`) in an async queue/mutex + atomic write-temp-and-rename, and add a `Promise.all` concurrency test in `sdk.test.ts`.

### 1.6 `hybrid` Mode Silently Swallows Server Validation Errors & Splits State
- **Where:** `packages/sdk-ts/src/client.ts` (`dispatch`, lines 24–48; `startRun`, lines 142–168)
- **Root Cause:** `dispatch()` catches *all* remote errors (including HTTP 409/422 rejections) and falls back to `localFn()`. Meanwhile `startRun()` writes locally before calling remote, orphaning local state if remote assigns a different `run_id`.
- **Required Change:** Fall back to local **only** on network/transport errors (`TypeError` / `ECONNREFUSED`), never on HTTP 4xx/5xx responses; create the local mirror using the authoritative `runId`.

### 1.7 Hardcoded Fake Telemetry in `viewer.html` Contradicts Honesty Rules
- **Where:** `trustchain-ai/app/static/viewer.html` (`runCodingDemo`, lines 1865–1903), `README.md` (line 71), `current-update.md` (line 375)
- **Root Cause:** `runCodingDemo()` posts hardcoded fake `gemini-2.5-flash` (`140/38` tokens) and `ollama/qwen2.5:7b` (`95/24` tokens) telemetry while project docs promise *"Every number is measured, never modelled."*
- **Required Change:** Replace with `provider: "synthetic_demo"`, `model: "demo_fixture"`, `input_tokens: 0`, `output_tokens: 0` (and clearly label it as a synthetic demo trace in the UI), or invoke a real configured provider when available.

---

## 2. P1 — Architecture, Learning, Retrieval & Evaluation Integrity

### 2.1 Unify Split-Brain Phase A vs. V2 Engines
- **Where:** `trustchain-ai/app/domain/{conflicts,confidence,mask,pipeline,attribution,citation_gate}.py` vs `trustchain-ai/app/domain/{generic_eval,agent_trace,trace_learning}.py`; `trustchain-ai/app/schema.sql`
- **Root Cause:** Two parallel pipelines implement the same concepts with drifting rules (`detect_pack_conflicts` lacks `PENDING_SETTLEMENT` Check 2; `calibration_buckets.persona` is overloaded for borrower personas in Phase A and `pack_id` in V2).
- **Required Change:**
  - Port Check 2 (`PENDING_SETTLEMENT`) into `generic_eval.py`.
  - Refactor Phase A's `run_deterministic_pipeline()` to convert `EvidenceGraph` into `Observation`s and call the unified evaluator (keeping Phase A route contracts intact).
  - Add a proper `pack_id` column (or separate table) instead of overloading `calibration_buckets.persona`.

### 2.2 Fix `trace_learning.py` Weighting & Over-Broad Lesson Matching
- **Where:** `trustchain-ai/app/domain/trace_learning.py` (`get_pack_source_weights`, line 36; `match_lessons_for_step`, line 246)
- **Root Cause:**
  - `1.0 - 0.1 * misses` permanently pins any source with `>= 5` misses at `0.5` forever, ignoring subsequent successes.
  - `match_lessons_for_step()` uses `OR` (`action_name == r["action_name"] or bad_src in src_set`), causing unrelated actions that touch a blamed source to inherit penalties.
- **Required Change:**
  - Replace `1.0 - 0.1 * misses` with pure Beta posterior / exponential recency weighting so recovered sources earn trust back.
  - Scope lessons to `(pack_id, action_name, bad_source)` (matching exact action+source, or action-only when `bad_source is None`), and allow dismissing/resolving stale warnings.

### 2.3 Fix Self-Fulfilling & Time-Decaying Replay Benchmark
- **Where:** `trustchain-ai/app/evals/pack_evals.py` (`promote_run_to_eval`, lines 93–138; `_run_pass`, line 203; `replay_before_after`, lines 261–307)
- **Root Cause:**
  - Promoting failed runs with `expected_route = "verify_and_nudge"` and grading threshold tightening (`75 -> >75`) on those same cases is circular.
  - `_run_pass()` passes `context_time=None` (wall-clock `now`) for `promoted_trace` cases, causing freshness to decay over time and breaking deterministic regression repeatability.
- **Required Change:**
  - Store `evaluated_at` on `promoted_evals` and pass it as `context_time` during replay.
  - Add a curated **held-out test set** of unseen cases to `pack_evals.py` and clearly separate self-promoted regression checks from held-out safety metrics.

### 2.4 Replace Brute-Force Re-Embedding in Non-RBI Pack Retrieval
- **Where:** `trustchain-ai/app/ai/rag.py` (`_retrieve_pack`, lines 465–503; `_policy_bonus`, lines 262–281)
- **Root Cause:** Non-RBI packs bypass Qdrant/`bm25s`/FlashRank and re-embed all pack rule texts from scratch via `self._embedder.embed(texts)` on every single `retrieve()` call. `_policy_bonus()` also hardcodes RBI clause regexes (`454[a-z]{1,2}`, `454F`, `454K`).
- **Required Change:**
  - Pre-compute and cache per-pack `bm25s` indexes + dense vectors at `RetrievalIndex.build()` / `register_pack_rules()` time (or simplify rule lookup to fast cached `bm25s` + exact ID/keyword matching for small packs <100 rules—see §4).
  - Move RBI-specific regex bonuses out of `_policy_bonus()` into pack config or remove them.

### 2.5 Harden the Claim Check / Citation Gate & TS Adapters
- **Where:** `trustchain-ai/app/domain/citation_gate.py` (lines 59–66), `trustchain-ai/app/domain/generic_eval.py` (lines 478–492), `packages/sdk-ts/src/adapters/{openai,vercelAi}.ts`
- **Root Cause:**
  - Empty `cited_rule_ids=[]` passes Check A automatically; packs with `"rules": []` allow fabricated rule IDs (`"FAKE:999"`) to pass.
  - `wrapOpenAICompat` never runs `guard()` or `citation_guards`; `trustchainVercelMiddleware` never validates generated text against `citation_guards`.
- **Required Change:**
  - Reject non-empty `cited_rule_ids` whenever `retrieved_rule_ids` is empty (when pack requires grounded citations), and enforce a pack flag `require_citations` when appropriate.
  - Run `citation_guards` on LLM output text inside both `wrapOpenAICompat` and `trustchainVercelMiddleware` before returning the response.

### 2.6 Sync TS `LocalTrustEngine` Parity with Python
- **Where:** `packages/sdk-ts/src/engine/localEngine.ts` (lines 371–372, 567–589)
- **Root Cause:** Standalone TS mode lacks stale-evidence blame in `recordOutcome()`, lacks real rule matching (`packRules.slice(0, 5)`), and lacks regression replay / threshold tuning.
- **Required Change:** Port stale-evidence TTL blame and token-overlap rule matching to `LocalTrustEngine`.

---

## 3. P2 — Security, Scaling, CLI, Docs & Runtime Polish

### 3.1 Auth, ReDoS & Cypher Hardening
- **Where:** `trustchain-ai/app/api/routes.py` (lines 582–698), `trustchain-ai/app/domain/packs.py` (line 162), `trustchain-ai/app/domain/graph_store.py` (lines 47–50, 387–411)
- **Required Change:**
  - Protect admin/mutation endpoints (`POST /api/v1/packs`, `/rules/ingest`, `/graph/query`) with an optional `TRUSTCHAIN_API_TOKEN` bearer check (required whenever `--host` is non-loopback) and forbid overwriting built-in pack IDs over HTTP.
  - Guard `citation_guards` regexes against catastrophic backtracking (length cap + safe validation).
  - If Kùzu Cypher Explorer is kept, enforce `LIMIT` inside the query and add a timeout, or remove arbitrary Cypher execution altogether (see §4).

### 3.2 Per-Run Chain Verification & Kùzu Drift Repair
- **Where:** `trustchain-ai/app/domain/agent_trace.py` (lines 279–295, 481–547), `trustchain-ai/app/api/routes.py` (lines 171–172, 353, 793–794)
- **Required Change:**
  - Add per-run chain linking or run-indexed verification so checking 1 run doesn't require scanning every row of every run in `agent_steps`.
  - Surface chain verification errors instead of silently returning `chain: None`, and remove/replace Kùzu if simplified per §4.

### 3.3 Standardize `.trustchain/` Runtime Directory Across CLI & MCP
- **Where:** `trustchain-ai/app/cli.py` (lines 58–75), `trustchain-ai/app/main.py` (lines 37–51), `trustchain-ai/app/mcp/server.py` (lines 44–76)
- **Required Change:**
  - Make `trustchain serve` store its SQLite DB at `.trustchain/trustchain.db` when launched in a user project (unless `--db` or `TRUSTCHAIN_DB_PATH` is set), and load `.env` from `Path.cwd()` first.
  - Make standalone `trustchain-mcp` (`stdio`) auto-load `.trustchain/pack.json` and `.trustchain/hmac.key` just like `trustchain serve`.

### 3.4 Align `README.md` and `current-update.md` with Reality
- **Where:** `README.md` (lines 73–81), `current-update.md` (lines 3–6, 149–187, 256–389)
- **Required Change:**
  - Update `README.md` to reflect actual stack, cloud + local providers, MCP server, TS SDK, and current test commands.
  - Clean up future-dated (`4 Dec`–`6 Dec`) entries in `current-update.md` so the status and evidence log match verified reality.

---

## 4. De-Bloat Plan — Cut AI Slop & Over-Engineering

To make the codebase honest, lean, and defensible under technical review:

| Component | Current Problem | Action to Take |
|---|---|---|
| **Embedded Kùzu Graph DB + Cypher Explorer** | Mirrors SQLite rows with silent drift; unnecessary second DB for <1k nodes; adds Cypher injection/DoS surface. | **Remove Kùzu dependency & `/graph/query` Cypher box**, OR mark experimental and compute the run/decision provenance graph directly from SQLite in `explain_trace` / `explain_run`. |
| **"3-Level Monotonic Trace Learning" + "Failure Lessons"** | Template strings (`f"Prior failure..."`) + circular threshold slider (`75 -> 92`) disguised as ML learning. | **Simplify & rename** to **Outcome Feedback & Regression Replay**: store real failure notes, compute source hit/miss rates cleanly, and let users promote runs to pinned regression tests. |
| **Qdrant + FlashRank + FastEmbed for 26 Rules** | Heavy vector DB + cross-encoder + ONNX embeddings for 26 JSON rules, while custom packs re-embed on every call. | **Keep `bm25s` + lightweight cached embeddings** (or simple in-memory hybrid), drop `qdrant-client` local lock headaches if not needed, and apply the exact same cached retriever to *all* packs. |
| **RAGAS & 7-Provider Marketing** | Mostly skipped in practice (Ollama not installed; RAGAS optional); creates buzzword fatigue. | Frame cleanly as **OpenAI-compatible + Ollama + Deterministic Template** without claiming unrun RAGAS/Ollama benchmarks. |

---

## 5. High-Signal Replacement Features to Build

Replace jargon bloat with practical guardrails that every AI agent developer immediately understands:

1. **Shadow / Observe-Only Mode (`mode: "shadow"` / `--shadow`)**
   - Wrap an existing agent without blocking execution, record what *would* have been blocked/escalated, and output a summary diff report.
2. **Human Approval & Resume Flow (`ESCALATE` → Approve → Re-run)**
   - Turn `ESCALATE` / `BLOCK` into an actionable pause: issue an `approval_id`, show **Approve / Reject** buttons in the UI for blocked runs, and write a signed Tier-1 approval observation so the agent can resume cleanly.
3. **Tool-Argument Secret, PII & Destructive-Command Guard**
   - Deterministically scan tool inputs & outputs before execution/commit for API keys/tokens (e.g., `sk-...`, `AIza...`, `ghp_...`, AWS keys), PII, and destructive shell/SQL patterns (`rm -rf`, `--force`, `DROP TABLE`), blocking or redacting before secrets hit the trace log.
4. **Loop, Retry & Budget Circuit Breaker**
   - Enforce per-run limits in `evaluate_step_action()`: `max_steps_per_run`, `max_consecutive_identical_calls` (catches infinite tool loops), and `max_tokens_per_run`.
5. **Deterministic Rule Regression Replay (`trustchain replay <run_id>`)**
   - Replay any recorded run against a modified `.trustchain/pack.json` using its exact frozen observations and `evaluated_at` timestamp, printing `BEFORE: ALLOW -> AFTER: BLOCK (RULE_ID)`.
6. **Signed Audit Receipt Export (`trustchain export <run_id> --md`)**
   - Export any run as a clean Markdown receipt (goal, steps, rules checked, rejected alternatives, verified HMAC signature) ready to paste into a GitHub PR or incident report.

---

## 6. De-Buzzwording Rename Map (UI, Docs & Copy)

Apply these exact renames across `viewer.html`, `README.md`, `simple.md`, and API/UI labels:

| Old Buzzword / Jargon | New Plain-English Name |
|---|---|
| `Self-Auditing AI Decision Engine` | **Policy & Audit Layer for AI Agents** |
| `Trace Workbench` | **Decision Inspector** |
| `Agent Runs (v2)` | **Agent Runs** |
| `Calibration & F8 Matrix` | **Outcomes & Accuracy** |
| `3-Level Monotonic Trace Learning` | **Outcome Feedback** |
| `Failure Lessons` | **Past Failures / Warnings** |
| `F8 Error Attribution` | **Root-Cause Blame** |
| `Before vs. After Learning Replay` | **Rule Regression Replay** |
| `D19 Confidence + Beta` | **Data Trust Score** |
| `2-Stage Hybrid RAG` | **Policy Rule Lookup** |
| `Citation & Waiver Gate` | **Claim Check** |
| `Kùzu Graph DB (Cypher)` | **Provenance Graph** *(if kept; remove Cypher box)* |
| `Red-Team Adversarial Probe` | **Test Unsafe Output** |
| `HMAC Audit Ledger` | **Signed Audit Log** |
| `DomainPack` (in user-facing copy) | **Policy Pack** / **Rule Set** |

---

## 7. UI Visualization & `viewer.html` Overhaul Plan

`viewer.html` is a single-file vanilla HTML/JS app (no Vite/React bundler), so visualizations must work via lightweight vendored `<script>` bundles in `trustchain-ai/app/static/vendor/` (offline-safe, zero CORS/CDN breakage).

### 7.1 Replace `renderRunSvg()` Grid with Real Topological DAG Layout
- **Current Bug:** `renderRunSvg()` (`viewer.html` lines 1728–1756) places nodes on a blind `i % 4` grid with crossing lines and 19-char label truncation.
- **Upgrade Options (pick one):**
  1. **`@dagrejs/dagre` + Custom SVG (Recommended):** Keeps the existing CSS variables (`--teal`, `--coral`, `--ochre`, `--bg`) and dark/light theme seamlessly while computing real layered `(x, y)` DAG coordinates and curved bezier edges (`<path d="M ... C ...">`). Add click-to-select node → open step/evidence detail panel.
  2. **Cytoscape.js + `cytoscape-dagre`:** Best if you want built-in pan/zoom/minimap and node filtering out of the box.

### 7.2 Add a DevTools-Style Step Execution Waterfall
- Render each multi-step run as a clean **CSS Grid Gantt waterfall**:
  - Left column: `#1 plan` → `#2 tool_call` → `#3 respond` with verdict badge (`ALLOW` / `VERIFY` / `BLOCK`).
  - Right column: Horizontal timing bar scaled to `e2e_ms`, inline token count, and triggered rule chips.
  - Expandable row drawer showing `input`, `output`, `conflicts`, `matched warnings`, and `rejected alternatives`.

### 7.3 Replace Hand-Rolled SVG Charts with Chart.js (or Apache ECharts)
- Replace `renderSvgDonut()` and `renderSvgBars()` (`viewer.html` lines 1392–1427) with **Chart.js** (lightweight, ~60 KB vendored) or **Apache ECharts**:
  - Interactive hover tooltips, responsive resizing across `320 / 768 / 1440 px`.
  - Add a real **Calibration Reliability Curve** (predicted confidence vs. observed success rate against the ideal diagonal) in the **Outcomes & Accuracy** view.

### 7.4 Fix `viewer.html` Behavioral & Error-Handling Bugs
- **Stop auto-mutating on load:** In `init()` (line 1983), only call `runTrace(state.caseId)` when `qv === "workbench"`. Opening `?view=runs` or `?view=analytics` must not insert a new `traces` row.
- **Consistent error handling:** Route `pollHealth()`, `loadAnalyticsView()`, `loadCorpusView()`, `loadLedgerView()`, and `runEvals()` through `fetchJson()` (checking `res.ok`) and show inline retry states.
- **Complete live browser verification:** Run the 11-item UI checklist in Chrome at `320`, `768`, and `1440 px` (zero console/network errors, WCAG 2.2 AA contrast, keyboard navigation, 44×44 px touch targets).

---

## 8. Verification & Exit Checklist

Before considering this cleanup complete, all of the following must pass:
- [ ] `rbi_loan_recovery.json` blocks after-hours, DND, cap, visit notice, grievance, and distress in V2 `evaluate_observations()`.
- [ ] `strong_signal` triggers consistently even after repeated source misses in `trace_learning.py`.
- [ ] `trustchain-ai init` output snippet runs cleanly end-to-end without `ENOENT`.
- [ ] `RemoteTrustBridge.commitStep()` persists `observations` to FastAPI, and `hybrid` mode surfaces HTTP 4xx/5xx errors instead of silently falling back.
- [ ] `LocalTrustEngine` passes a `Promise.all` concurrent `wrapTool` test with valid HMAC chain verification.
- [ ] Promoted evals replay deterministically using pinned `evaluated_at` timestamps.
- [ ] All non-RBI packs use cached retrieval without per-call re-embedding.
- [ ] Secret/PII arg guard, loop/budget circuit breaker, and human approve/resume flow have passing unit + API tests.
- [ ] `viewer.html` renders real `dagre` DAG + waterfall + Chart.js charts, uses plain-English labels, has zero fake telemetry, and passes live Chrome checks at `320/768/1440 px`.
- [ ] `uv run pytest -q` (Python) and `npm test` (TS SDK) both pass cleanly after all changes.
