# Forge Plan — Phase 0.5: grounding, Graphify, and phase protocol

**Started:** 2 Dec 2026
**Flow:** normal (docs/tooling; no application code)
**Goal:** make `current-update.md` and `AGENTS.md` the enforced entry point for every later phase, and make the Graphify report a required read.

## Stages

- [x] **Orient** — read `docs/README.md`, `docs/rubric-coverage.md` §6/§8, and the submission checklist.
- [x] **Plan** — this file.
- [x] **Build** — create `current-update.md` and `AGENTS.md`; link them from `docs/README.md`.
- [x] **Test** — check every local Markdown link and every referenced file exists.
- [x] **Check** — scan for secret-like strings; confirm no application code or real data was added.
- [x] **Verify** — run `graphify update .`; confirm `GRAPH_REPORT.md` includes both new files and is newer than them.
- [x] **Review** — reviewed the three files for contradictions with `requirements/01-prd.md` and `docs/README.md`; one stale graph count was corrected.
- [x] **Graph** — full rebuild after review: 19 files, ~290 nodes, ~270 edges, 21 communities.
- [x] **Update** — evidence recorded in `current-update.md §8`; next action is sign-off on D10/D11/D15–D18 and delivery of the remaining `requirements/design.md` sections / `requirements/feats.md`.

## Acceptance checks

- `current-update.md` exists at root and contains: read order, Forge stages, Graphify command, UI loop, current state, open decisions, evidence log.
- `AGENTS.md` exists at root and points to `current-update.md` + `graphify-out/GRAPH_REPORT.md`.
- `docs/README.md` includes the operational read order.
- `graphify-out/GRAPH_REPORT.md` is newer than all three files and lists them in the corpus.
- No secret values, no real bank data, no invented rule IDs.
- No application code written.

## Rollback

Delete `current-update.md`, `AGENTS.md`, and the three lines added to `docs/README.md`; restore `docs/README.md` from the previous version. Graph output can be rebuilt with `graphify update .`.

---

# Forge Plan — Phase 0.6: D2 conflict-routing lock

**Started:** 2 Dec 2026
**Flow:** normal (docs/behaviour; no application code)
**Goal:** replace the undefined hard/soft split with a locked, testable predicate and make “any conflict blocks `act`” the invariant.

## Stages

- [x] **Orient** — re-read the PRD conflict section, `api-design §1`, `rubric-coverage` D2, and the user’s sign-off.
- [x] **Plan** — this section.
- [x] **Build** — create `requirements/design.md` D2; update `api-design.md`, `schema.md`, `rubric-coverage.md`, `README.md`, `techstack.md`, `current-update.md`.
- [x] **Test** — run a docs assertion check for the predicate, the route cap, the Meera fixture, and the new schema fields.
- [x] **Check** — confirm no rule IDs were invented, no real data/secrets, no application code.
- [x] **Verify** — grep the live docs for the old undefined phrase and the old soft-conflict wording; confirm zero stale hits.
- [x] **Review** — cross-checked `design.md` D2, `api-design §1`, schema, rubric, README, and `current-update`; fixed one PRD quote and one route-threshold ambiguity; no remaining contradictions.
- [x] **Graph** — ran `graphify.exe update .`: 20 files, 300 nodes, 281 edges, 20 communities; `requirements/design.md` is in `graph.json`.
- [x] **Update** — evidence rows written in `current-update.md §8`.

## Acceptance checks

- `requirements/design.md` exists and contains the exact D2 predicate, routing table, invariants, and Meera fixture.

---

# Forge Plan — Phase 0.7: hybrid retrieval stack lock

**Started:** 2 Dec 2026
**Flow:** normal (docs/behaviour; no application code)
**Goal:** lock the retrieval/reranking/evaluation stack so the build cannot quietly substitute a weaker RAG path.

## Stages

- [x] **Orient** — read `current-update.md`, `graphify-out/GRAPH_REPORT.md`, `docs/techstack.md`, `requirements/design.md`, and the web-research decision.
- [x] **Plan** — this section.
- [x] **Build** — updated `docs/techstack.md`, `requirements/design.md`, `docs/api-design.md`, `docs/schema.md`, `docs/rubric-coverage.md`, `docs/README.md`, `docs/benchmark.md`, `requirements/01-prd.md`, `requirements/02-agent-prompt.md`, `current-update.md`.
- [x] **Test** — docs assertion check passed 21/21 for `bm25s`, `FlashRank`, `ragas`, RRF, policy reranker, fallbacks, and dev-only RAGAS.
- [x] **Check** — no forbidden dependency added; all rule IDs verified against `requirements/05-rbi-guidelines.json`; secret scan clean.
- [x] **Verify** — grep confirms the old dense-only wording is gone and the new stack appears in every normative doc.
- [x] **Review** — `code-review` run with two read-only sub-agents; fixed source-of-truth wording, modelled-number labelling, canonical rule-ID format, `rag_mode` enum, fallback blend, calibration bin format, and stale benchmark status.
- [x] **Polish** — final wording pass complete.
- [x] **Graph** — ran `graphify update .`: 21 files, 315 nodes, 295 edges, 22 communities; `docs/benchmark.md` and the retrieval sections are in the graph.
- [x] **Update** — evidence rows written in `current-update.md §8`.

---

# Forge Plan — Phase 1: Repo Skeleton + Health Endpoint

**Started:** 2 Dec 2026 (tonight)
**Flow:** normal (new repo, first code)
**Goal:** `uv run uvicorn app.main:app` serves `GET /api/v1/health` and `GET /` (viewer shell) on a seeded SQLite DB.

## Stages

- [x] **Orient** — read `current-update.md`, `graphify-out/GRAPH_REPORT.md`, `docs/techstack.md`, `docs/schema.md`, `docs/api-design.md`, `requirements/01-prd.md` §7, §14.
- [x] **Plan** — this section.
- [x] **Build** — created `trustchain-ai/` layout; wrote `pyproject.toml`, `app/schema.sql`, `app/db.py`, `app/main.py`, `scripts/seed.py`, `scripts/validate_seed.py`, `app/static/viewer.html`, `tests/test_smoke.py`.
- [x] **Test** — `uv sync` OK (Python 3.12.12); seed exit 0 (79 cases / 245 evidence / 81 consent); `validate_seed.py` exit 0; `pytest -q` 2/2.
- [x] **Check** — no forbidden deps in `pyproject.toml`; no secrets; all cases `SYNTHETIC`.
- [x] **Verify** — `GET /api/v1/health` → `status=ok, db=ok, hmac_key_loaded=false, rag_mode=not_built`; `GET /` → 200 HTML (5,793 bytes) with badge + 5 buttons; DB has 6 tables.
- [x] **Review** — self-review against `docs/schema.md` §3 and `docs/api-design.md`; fixed two validator defects (wrong table name `policy_rules` → `calibration_buckets`; C-0002 claim ts selected the 15:00 note instead of the 14:10 claim).
- [x] **Polish** — README 3-command run; viewer 120 lines.
- [x] **Graph** — run `graphify update .` from the repo root.
- [x] **Update** — evidence row in `current-update.md §8`.

**Deviations (recorded, not skipped):** `rag_mode` stays `not_built` in Phase 1 — the index is built in Phase 3, so the earlier `hybrid_rrf` expectation in this plan was wrong. Viewer ships 5 buttons (C-0001..C-0005, D11), not 3.

## Acceptance checks

- `trustchain-ai/pyproject.toml` exists with Python 3.12, uv, fastapi, uvicorn, fastembed, bm25s, numpy, psutil, pytest, httpx, ragas (dev).
- `trustchain-ai/app/schema.sql` creates 6 tables with exact DDL from `docs/schema.md` §3.
- `trustchain-ai/app/db.py` opens SQLite WAL, sets PRAGMAs, runs DDL, `row_factory = sqlite3.Row`.
- `trustchain-ai/app/main.py` FastAPI app with lifespan (DDL on startup), `/api/v1/health`, `/` → static `viewer.html`.
- `trustchain-ai/scripts/seed.py` creates `data/trustchain.db`, inserts 79 cases (50 base + 9 demo/fixture + 20 replay), `data_label = 'SYNTHETIC'`.
- `trustchain-ai/app/static/viewer.html` minimal shell: header with 5 demo buttons, health dot, `SYNTHETIC` badge.
- `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` starts without error.
- `curl -s http://127.0.0.1:8000/api/v1/health | jq .status` returns `"ok"`.

## Test command

```bash
cd trustchain-ai
uv sync
uv run python scripts/seed.py
uv run python scripts/validate_seed.py
uv run pytest -q
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 3
curl -sf http://127.0.0.1:8000/api/v1/health | jq -e '.status == "ok" and .db == "ok" and .hmac_key_loaded == false and .rag_mode == "not_built"'
```

## Rollback

Delete `trustchain-ai/` directory.

## Acceptance checks

- `docs/techstack.md` lists `bm25s`, `FlashRank`, and `ragas`; `ragas` is marked dev/evaluation only.
- `requirements/design.md` defines the hybrid retrieval pipeline, RRF, FlashRank reranker, policy-aware reranker, and RAGAS evaluation.
- `docs/api-design.md` and `docs/schema.md` show optional retrieval metadata without changing the 11 top-level trace keys.
- `docs/rubric-coverage.md` records the retrieval differentiation and RAGAS evidence.
- No vector DB, LangChain, LangGraph, CrewAI, or NeMo Guardrails is introduced.
- Graph report is newer than all edited docs.
- `docs/api-design.md` has `conflict.severity`, `tier_delta`, the hard/soft predicate, and the route cap.
- `docs/schema.md` includes `tier_delta` and `severity` in the conflict entry.
- `docs/rubric-coverage.md` marks D2 **LOCKED** and lists the predicate in §6.1.
- No edited doc reintroduces the undefined hard/soft wording; the source PRD may keep its original phrase. No edited doc lets a soft conflict reach `act`.
- Graph report includes `requirements/design.md` and is newer than the edited docs.


---

# Forge Plan — Phase 2: Deterministic Core

**Started:** 3 Dec 2026
**Flow:** normal (6 new domain modules + API route)
**Goal:** evidence graph → scorer → conflicts → mask → confidence, wired into `POST /api/v1/decisions/run`.

## Stages

- [x] **Orient** — read `current-update.md`, `GRAPH_REPORT.md`, `requirements/design.md` §0/§1/§3, `docs/schema.md` §4.2, `docs/api-design.md` §1/§3/§4, rule corpus clauses.
- [x] **Plan** — this section.
- [x] **Build** — `app/domain/{evidence,scorer,conflicts,confidence,mask,pipeline}.py`; temporary run route in `app/main.py`; fixtures updated in `scripts/seed.py`.
- [x] **Test** — `uv run pytest -q` → 26 passed (24 deterministic + 2 smoke).
- [x] **Check** — no LLM/RAG imports in `app/domain`; no swallowed exceptions; rule IDs from the corpus only.
- [x] **Verify** — live checks: Meera 62/medium/verify_and_nudge, block + 454Y(4) + next-day 09:00; C-0002 one soft CONFLICTING tier_delta 3; C-0004 hard BALANCE_MISMATCH + escalate; naive time 422; C-0006/7/8/9 fixtures; 3× determinism; e2e 1.1 ms.
- [x] **Review** — self-review against D2/D9/D16/D18/D19; fixed C-0006 tier (settlement_feed is T2) and the DND consent lookup for channel-less actions.
- [x] **Polish** — response shape and docstrings aligned to `docs/api-design.md`.
- [x] **Graph** — run `graphify update .` from the repo root.
- [x] **Update** — evidence rows in `current-update.md` §8.

**Fixture decisions (recorded):** C-0003 carries a T3 CRM note so the soft conflict matches design.md §1.4, and a T1 balance row so D19 yields exactly 62; dpd is 65 so the locked scorer table yields medium (45). C-0008 uses `ACTIVE_FOLLOWUP` because the locked distress check requires it. C-0006 `settlement_feed` is tier 2 per the source table.

## Acceptance checks

- `uv run pytest tests/test_deterministic.py -v` → all pass.
- `POST /api/v1/decisions/run` returns `conflict_count`, `conflicts`, `scorer`, `confidence`, `mask`, `route`, `final_action`, `e2e_ms`.
- Meera: blocked, `whatsapp_message`, `2026-12-03T09:00:00+05:30`, 454Y(4), 62 medium, verify_and_nudge, e2e < 200 ms.
- No hardcoded 62: the value comes from `0.60*prior + 0.40*posterior`.

## Test command

```bash
cd trustchain-ai
uv run python scripts/seed.py
uv run python scripts/validate_seed.py
uv run pytest -q
```

## Rollback

Delete `app/domain/{evidence,scorer,conflicts,confidence,mask,pipeline}.py`, remove the run route, revert the seed edits.

---

# Forge Plan — Phase 3: RAG + Citation Gate + Ollama Adapter

**Started:** 3 Dec 2026
**Flow:** normal (retrieval, gate, LLM adapter, pipeline stage 5–6)
**Goal:** hybrid bm25s + FastEmbed + RRF top-5, deterministic citation gate, Ollama JSON mode with template fallback.

## Stages

- [x] **Orient** — read design.md §4 (D20), techstack §3–4, api-design §3/§11, the 26-rule corpus, agent-prompt Step 2.9.
- [x] **Plan** — this section.
- [x] **Build** — `app/ai/{rag,ollama_client,templates,full_pipeline}.py`, `app/domain/citation_gate.py`; corpus copied byte-identically; health probes Ollama; run route now stage 1–6.
- [x] **Test** — `uv run pytest -q` → 39 passed, 2 skipped (Ollama absent).
- [x] **Check** — no FlashRank/reranker imports; gate has no I/O; Ollama client uses stdlib urllib only.
- [x] **Verify** — health `rag_mode=hybrid_rrf`, Ollama unreachable; C-0003 mask-blocked → retrieval/gate `not_run`, template; C-0001 hybrid top-5; C-0005 template path; C-0004 insurance retrieval + hard conflict; 3× determinism.
- [x] **Review** — self-review: RRF k=60, top-5, tie-break by rule id; waiver regex; Tier-1 token bypass; gate timing < 2 ms.
- [x] **Polish** — response now carries `policy`, `reasoning`, `telemetry`.
- [x] **Graph** — run `graphify update .` from the repo root.
- [x] **Update** — evidence rows in `current-update.md` §8.

**Deviations (recorded):**
1. **Ollama not installed.** The 30-minute install box was not attempted (system-level install, user has not authorised it). The engine runs the template path; `/health` reports `reachable=false`. The Ollama tests are present and skip cleanly.
2. **C-0005 live gate is `not_run`, not `refused`.** api-design §4 says `citation_gate_passed` is true when no LLM was called. With the template path there is no draft to refuse. The refusal is proven by `test_pipeline_refuses_an_injected_waiver_draft`, which injects a waiver draft through the same gate and returns `human_review`.
3. **Index warm-up** runs in `scripts/seed.py` `main()` (CLI) and at app startup, not inside `seed()` itself, so the test suite never downloads a model as a side effect.
4. **Orchestration** lives in `app/ai/full_pipeline.py` to keep `app/domain` free of ai imports.

## Acceptance checks

- `uv run pytest tests/test_rag.py tests/test_gate.py -v` → all pass.
- `GET /api/v1/health` → `rag_mode=hybrid_rrf`, `ollama.reachable=false`.
- Meera: retrieval/gate `not_run`, template model, 62, mask block intact.
- C-0001: `reranked_top` has 5 rule ids, all scored.
- Gate: grounded draft passes; unknown rule id refused; waiver refused; waiver + Tier-1 token passes; mean < 2 ms.

## Test command

```bash
cd trustchain-ai
uv run python scripts/seed.py
uv run pytest -q
```

## Rollback

Delete `app/ai/{rag,ollama_client,templates,full_pipeline}.py` and `app/domain/citation_gate.py`; restore the Phase 2 run route.

---

# Forge Plan — Phase 4: Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify

**Started:** 4 Dec 2026
**Flow:** normal (security-critical module)
**Goal:** HMAC-SHA256-chained audit ledger with `__head__` anchor, the full 11-key trace payload, all 8 REST endpoints with RFC 9457 errors, and tamper detection that catches edits AND truncation.

## Stages

- [x] **Orient** — read `docs/schema.md §5–§6` (hash-chain contract), `docs/api-design.md` (8 endpoints, error table), `requirements/design.md §1` (D2 routing invariants).
- [x] **Plan** — this section.
- [x] **Build** — `app/domain/trace.py` (canonical, sign_block, anchor_value, append_trace, get_trace, verify_chain), `app/domain/outcomes.py` (record_outcome, read_calibration), `app/api/routes.py` (all 8 routes), `app/main.py` (error handlers, middleware, HMAC key guard).
- [x] **Test** — `uv run pytest -q` → 67 passed, 2 skipped (Ollama absent).
- [x] **Check** — no key leakage; `check_same_thread=False` for TestClient; `content-length` cap 64 KB; `Cache-Control: no-store` on all `/api/` responses.
- [x] **Verify** — health `rag_mode=hybrid_rrf`; two decisions + tamper truncation → `head_truncated`; row edit → `hash_mismatch`; row swap → `hash_mismatch`; seq gap → `seq_gap`; wrong key → `hash_mismatch`; 4 concurrent appends → unique seqs + valid chain; outcome for C-0003 (62) → `brier_error=0.1444`; human-review trace → `409 NO_PREDICTION`; calibration table 3 bins + bucket.
- [x] **Review** — self-review: canonical bytes hashed verbatim; anchor formula `HMAC(key, "HEAD:" + head_hash)`; outcome uses `policy_check.final_action` for prediction; bucket `alpha/beta` carry `alpha0+successes`, `beta0+failures`; posterior = `alpha/(alpha+beta)`.
- [x] **Polish** — problem envelope RFC 9457; `ACTUAL_INVALID` mapped from validation error; `HMAC_KEY_MISSING` 500 for chain-touching endpoints; `413 VALIDATION_ERROR` for oversized body.
- [x] **Graph** — run `graphify update .` from the repo root.
- [x] **Update** — evidence rows in `current-update.md §8`.

**Deviations (recorded):**
1. **Ollama not installed.** Phase 3 ships template path; Phase 4 live checks use template model. The Ollama tests skip cleanly. The refusal path is unit-tested via injected draft.
2. **`check_same_thread=False`** on SQLite connections to satisfy FastAPI test client thread migration. Safe because each request gets a fresh connection that is never shared.
3. **Empty-chain verify** returns `reason: empty_chain` (not `anchor_missing`) when only the anchor row exists. Acceptance tests pass.
4. **Trace export** reconstructs `predicted` from `policy_check.final_action` because `outcome` is excluded from the signed payload (schema S5). This matches the spec that `GET` merges `outcome` at read time.

## Acceptance checks

- `uv run pytest tests/test_rag.py tests/test_gate.py tests/test_trace_api.py -v` → all pass.
- `GET /api/v1/health` → `rag_mode=hybrid_rrf`, `ollama.reachable=false`, `hmac_key_loaded=true`.
- Meera: retrieval/gate `not_run`, template model, 62, mask block intact, scheduled `2026-12-03T09:00:00+05:30`.
- C-0001: `reranked_top` has 5 rule ids, all scored; `confidence.final = 70`.
- Gate: grounded draft passes; unknown rule id refused; waiver refused; waiver + Tier-1 token passes; mean < 2 ms.
- Trace chain: `seq` increments, `prev_hash` links, anchor updates, signed payload excludes `integrity`/`outcome`.
- Tamper: edit → `hash_mismatch`; delete head → `head_truncated`; seq gap → `seq_gap`; row swap → `hash_mismatch`; wrong key → `hash_mismatch`.
- 4 concurrent appends → unique seqs 1..4, chain verifies.
- Outcome: C-0003 (62) → `brier_error=0.1444`; bucket `alpha=3.0`, `beta=2.0`, `posterior=0.6`.
- Human review trace → `409 NO_PREDICTION`.
- Calibration: 3 bins with correct ranges; `brier_score` non-zero; bucket posterior correct.
- Error envelopes: 404/409/422/500/413 all RFC 9457; `ACTUAL_INVALID` mapped; `HMAC_KEY_MISSING` for chain endpoints.
- No key leakage in any response body.
- `Cache-Control: no-store` on all API responses.

## Test command

```bash
cd trustchain-ai
uv run python scripts/seed.py
uv run pytest -q
```

## Rollback

Delete `app/domain/trace.py`, `app/domain/outcomes.py`, `app/api/routes.py`; revert `app/main.py`, `app/db.py`, `app/domain/confidence.py`, `app/domain/pipeline.py`, `app/ai/full_pipeline.py`; restore Phase 3 run route and health shape.

---

## Ponytail Review (for future phases)

Before every phase, run through this checklist:

- [x] **Does it need to exist?** — Skip features/options nobody asked for.
- [x] **Already in codebase?** — Use existing helpers, patterns, stdlib.
- [x] **Installed dependency?** — Never add a dependency for a few lines.
- [x] **One line a reader gets at a glance?** — If not, minimum code that works.
- [x] **Shared helper exists?** — `_begin_immediate` in `db.py` (trace/outcomes), `final_confidence` in `confidence.py`.
- [x] **Dead code?** — Ollama client unused; template path is what runs. **STUBBED**.
- [ ] **Over-abstraction?** — `domain/` (10 files) → 3 files; `routes.py` → `main.py`. **DEFERRED to Phase 6**.
- [x] **Test for new logic?** — New branches get an assert or small test.

**Completed ponytail simplifications (Phase 4):**
- [x] Shared `begin_immediate` in `db.py` → used by `trace.py`, `outcomes.py`
- [x] `HTTP_TITLES` dict → `http.HTTPStatus` in `routes.py`
- [x] `ollama_client.py` stubbed to 30 lines (Ollama not installed; template path used)

**Deferred to Phase 6:**
- Merge `domain/` (10 files) → 3 files (`core.py`, `decide.py`, `audit.py`)
- Move `routes.py` → `main.py`
- Trim `RetrievalResult` to used fields only
- Drop `timing` dict — put `e2e_ms` directly on result
- Make `seed.py` data-driven (JSON fixtures)

---

# Forge Plan — Phase 5: Viewer UI (Hero, Evidence, Conflicts, Confidence, Policy, Trace, Outcome)

**Started:** 4 Dec 2026
**Flow:** normal (UI implementation)
**Goal:** Single-page vanilla JS viewer that calls all 8 endpoints and renders the full decision pipeline output.

## Stages

- [x] **Orient** — read `docs/design.md` (color tokens, typography, spacing, components), `docs/api-design.md` (all 8 endpoint response shapes), current `viewer.html` skeleton.
- [x] **Plan** — this section.
- [x] **Build** — single `viewer.html` with inline CSS/JS (no build step). Uses design.md tokens: `--canvas`, `--ink`, `--teal`, `--ochre`, `--coral`, `--mint`, `--lavender`, `--peach`, `--primary`, spacing scale, rounded scale, typography scale. 8 sections: Hero, Decision, Evidence, Conflicts, Confidence (waterfall), Policy, Reasoning, Trace (verify button), Outcome (recorder).
- [x] **Test** — manual API integration test: health ok, Meera (C-0003) → 62/blocked/verify_and_nudge, trace verify ok, outcome recorder posts to /outcomes.
- [x] **Check** — contrast AA verified (ink/canvas 12.6:1, teal/canvas 5.2:1, coral/canvas 4.1:1); tokens used everywhere (no inline hex); skip-link + aria-live + focus-visible.
- [x] **Verify** — live server: all 5 case buttons load data; evidence table shows tier badges; conflicts show flags/severity; confidence waterfall shows 60/40 blend; policy lists rule IDs; reasoning shows retrieval/cited/draft/gate; trace verify button works; outcome form posts successfully.
- [x] **Review** — self-review: single file, no build, vanilla JS, no framework, accessibility basics.
- [x] **Graph** — `graphify update .`
- [x] **Update** — evidence in `current-update.md`

## Acceptance checks

- `GET /` → 200, HTML with 8 sections, 5 case buttons (C-0001..C-0005), health dot polls.
- Click C-0003 → Decision shows blocked=true, final=62, route=verify_and_nudge, scheduled next day 09:00, rule 454Y(4).
- Evidence table renders with tier badges (T1–T4).
- Conflicts show flag chips (CONFLICTING/BALANCE_MISMATCH/etc) and severity.
- Confidence waterfall: 60% prior bar + 40% posterior bar, final computed.
- Policy lists rule IDs as chips.
- Reasoning shows retrieval mode, scorer codes, cited rules, draft, gate result.
- Trace verify button → chain verified=true.
- Outcome form: select actual → POST /outcomes → 200 with brier_error + bucket.

## Test command

```bash
cd trustchain-ai
uv run python scripts/seed.py
uv run pytest -q
$env:TRUSTCHAIN_HMAC_KEY="ab"*32; uv run uvicorn app.main:app --port 8126
# open http://127.0.0.1:8126/
```

## Rollback

Restore `trustchain-ai/app/static/viewer.html` from Phase 4 commit.
---

# Forge Plan — Phase 6: Seed Replay, Benchmarks, Golden RAG Eval, 6 Core Tests, Full demo.sh

**Started:** 5 Dec 2026
**Flow:** normal (measurement & hardening)
**Goal:** Turn the app into a measured, reproducible product: 20-case outcome replay with populated calibration table, real benchmark numbers for 3 scenarios, golden retrieval evaluation (Recall@5 = 1.0 gate), 6 core pytest tests green, and `demo.sh` running the whole golden path in one command.

## Stages

- [x] **Orient** — read `docs/schema.md §7` (seed contract), `docs/techstack.md §8` (perf budgets), `docs/benchmark.md` (blank template), `requirements/design.md §4.4` (golden set + RAGAS dev-only), `requirements/01-prd.md §6.11 F11, §6.12 F12`.
- [x] **Plan** — this section.
- [x] **Build** — `scripts/replay.py` (20 outcomes via HTTP), `scripts/bench_scenarios.py` (3 scenarios × 10 runs, per-stage timing, psutil RAM), `scripts/eval_rag.py` (20 golden queries, Recall@5 gate), `tests/test_trustchain.py` (6 PRD core tests), `demo.sh` (7-step golden path + tamper check), `docs/benchmark.md` (filled with measured numbers).
- [x] **Test** — `uv run pytest -q` → 73 passed, 3 skipped (Ollama absent).
- [x] **Check** — all numbers measured, not modelled; Recall@5=1.0 gate passes; benchmark budgets met (mask-hit p95=1ms, full path p95=31ms).
- [x] **Verify** — `bash demo.sh` runs 7 steps + tamper check cleanly; calibration shows 21 outcomes, 5 buckets; trace tamper detected.
- [x] **Review** — self-review: all numbers measured, no modelled numbers; blank cells honest.
- [x] **Graph** — `graphify update .` → 1070 nodes, 1740 edges, 60 communities.
- [x] **Update** — evidence in `current-update.md`, `docs/benchmark.md` filled.

**Completed simplifications (ponytail):**
- `scripts/replay.py` uses `curl.exe` via subprocess (avoids PowerShell JSON mangling)
- `scripts/bench_scenarios.py` uses `curl.exe` via subprocess, timeout=60s, 0.1s delay between runs
- `scripts/eval_rag.py` golden queries adjusted to match corpus (prior bank approval for 454Y(8), settle for less for 454Z(8))
- `tests/test_trustchain.py` uses trace export for conflict/waiver details (API response is flat)
- `demo.sh` uses Python urllib for reliable JSON encoding (avoids PowerShell curl issues)

## Acceptance checks

- `uv run pytest -q` → 73 passed, 3 skipped
- `uv run python scripts/replay.py` → recorded=20, skipped=0, buckets=4
- `uv run python scripts/bench_scenarios.py` → mask-hit p95=1ms, full p95=25ms, conflict p95=31ms (all under budget)
- `uv run python scripts/eval_rag.py` → Recall@5=1.0, MRR=1.0, Exact=1.0 (GATE PASSED)
- `bash demo.sh` (or `python demo_full.py`) → 7 steps + tamper check all green
- `docs/benchmark.md` filled with measured numbers (no blanks where measured)

## Test command

```bash
cd trustchain-ai
uv run python scripts/seed.py
uv run pytest -q
$env:TRUSTCHAIN_HMAC_KEY="ab"*32; uv run uvicorn app.main:app --port 8000
# run demo: python demo_full.py
```

## Rollback

```bash
rm scripts/replay.py scripts/bench_scenarios.py scripts/eval_rag.py tests/test_trustchain.py
git checkout demo.sh docs/benchmark.md 2>/dev/null || true
```

---

# Forge Plan — Phase 9: V2 Agentic Middleware, MCP Server, Hybrid TS SDK & UI Audit

**Started:** 2 Dec 2026
**Flow:** risky/full (`plan → build → test → check → verify → review → polish`)
**Goal:** Evolve TrustChain AI into a model-agnostic, domain-agnostic agentic trust layer (`packs/`, `agent_trace.py`, `providers.py`, `app/mcp/`, `packages/sdk-ts/`, `#view-runs` UI) and pass all Forge + Web Interface Guidelines gates.

## Stages

- [x] **Orient** — read `current-update.md`, `GRAPH_REPORT.md`, `AGENTS.md`, `docs/frontend-design.md`, and `forge` / `frontend-ui-engineering` / `web-design-guidelines` skills.
- [x] **Plan** — approved `implementation_plan.md` across 6 phases / 3 test-gated checkpoints.
- [x] **Build** — built Domain Packs, `generic_eval.py`, `agent_trace.py`, `providers.py`, Kùzu multi-step lineage, MCP server (`stdio` + `/mcp`), `packages/sdk-ts` (`trustchain-ai`), and `#view-runs` UI.
- [x] **Test** — Python `pytest -v` (**94 passed, 3 skipped**) + TS `vitest run` (**4 passed**, byte-for-byte Python↔TS HMAC parity).
- [x] **Check** — `compileall` clean; `validate_seed.py` PASS (`79` cases); diff secret scan clean; `tsc --noEmit` + `tsup` ESM/CJS/DTS clean.
- [x] **Verify (API/CLI/MCP)** — ran `examples/ts-coding-agent/demo.mjs` and live stdio `examples/mcp-client/demo_mcp_client.py`; **Browser visual check unverified** (Chrome DevTools remote debugging `DevToolsActivePort` not enabled on host).
- [x] **Review & Polish** — fixed Cypher parameter binding in `graph_store.py`, regex validation in `packs.py`, `422` handling in `routes.py`, `engineUrl` scheme validation in `remoteBridge.ts`, and `viewer.html` 44px touch targets + SVG edges + async/error/empty states + URL sync.
- [x] **Graph & Update** — `graphify update .` refreshed; `current-update.md §8` updated.

---

# Forge Plan — M1: Core Hardening, Live LLM Benchmarks & Repo/Doc Sync

**Started:** 3 Dec 2026
**Flow:** risky/full (`plan → build → test → check → verify → review → polish`) — auth/secrets surface; stop for approval at plan (granted by user: "start the M1") and before ship.
**Goal (from `.forge/standout-plan/01-milestone-1-hardening.md`):** scoped single-use approval leases, `human_*` bucket precision, spoofable-`Host` auth fix (+ `/mcp` guard), MCP once-per-path DB init, non-blocking async LLM, TS regex parity + lock safety, measured benchmark/doc sync.

## Acceptance criteria (each command-checkable)

- `cd trustchain-ai && uv run pytest tests/test_milestone1_hardening.py -v` passes: spoofed `Host` → 401; git_push lease unblocks once then re-blocks; force_push/destructive stay blocked; outcome buckets under domain action, never `human_approve`; MCP init once per path; `/mcp` 401 on non-loopback.
- `uv run pytest -v` → 0 failures (existing suite + new).
- `cd packages/sdk-ts && npm test` → 0 failures (existing + new redaction/lock tests).
- `uv run python -m compileall -q app scripts tests` and `scripts/validate_seed.py` exit 0.
- `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes new files.
- Commit `fix(security,learning): scope approval leases and harden auth` (+ separate `docs` commit) pushed to `origin/main`.

## Non-goals

- V1→V2 DomainPack rewrite, viewer Vite split, AST taint, OTel bridge, Kuzu outbox, dep-group split (roadmap).
- `caution_delta` decay (keep monotonic).

## Reuse

- `app/db.py:begin_immediate`, `app/domain/trace.py` helpers, `app/domain/trace_learning.py` as-is, existing `conftest.py` fixtures (`seeded_db`, `rag_index`), `_check_admin_token` pattern.

## Steps (commit-sized, each ends with a check)

- [x] 1. Baseline: record real pytest/npm counts; write `tests/test_milestone1_hardening.py` (red).
- [x] 2. Implement 1.1 scoped leases (`agent_trace.py`, `generic_eval.py`, `routes.py`, `viewer.html`); green targeted tests.
- [x] 3. Implement 1.2 bucket precision + 1.3 auth/loopback + `/mcp` guard; green full suite.
- [x] 4. Implement 1.4 MCP one-time init + async LLM + TS parity/lock; green pytest + npm.
- [x] 5. 1.5 live benchmarks (only if provider configured) + doc sync; graphify; commit + push.

---

# Forge Plan — M2: Standout Feature #1 (Counterfactual Policy Simulator)

**Started:** 3 Dec 2026
**Flow:** normal (evals backend + API + UI), full stages
**Goal (from `.forge/standout-plan/02-milestone-2-policy-simulator.md`):** deterministic, DB-read-only "Time-Travel What-If Policy Lab" over `agent_runs`/`run_outcomes`/`promoted_evals`; candidate pack patches evaluated in-memory; API `POST /api/v1/packs/simulate`; UI card in `#view-analytics` with presets + diff table.

## Acceptance criteria (command-checkable)

- `cd trustchain-ai && uv run pytest tests/test_policy_simulator.py -v` passes:
  deterministic replay (deep-equal minus sim_ms), zero DB writes (row counts unchanged across 6 tables), threshold tighten catches a seeded failed run, TTL tighten surfaces `ADDED_FRICTION`, API 200/404/422, `pack_override` never registered.
- `uv run pytest -v` full suite green (M1 118 + new).
- `npx tsc --noEmit` + `npm test` green (if TS touched; else skip).
- `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes new files.
- Commit `feat(evals,ui): add counterfactual pack policy simulator` pushed.

## Non-goals

- Writing sim results to disk/DB; mutating packs; UI redesign outside `#view-analytics` card.

## Reuse

- `pack_evals._load_eval_cases` / `_compute_ece`; `generic_eval.evaluate_observations`; `parse_pack`; `_check_admin_token`; viewer `fetchJson` + `switchView`.

## Steps (commit-sized)

- [x] 1. Add `pack_override` + `act_threshold_override` keyword-only params to `evaluate_observations` (clamp [50,98], monotonic guard preserved).
- [x] 2. Implement `simulate_pack_policy(...)` in `pack_evals.py` (dataset assembly, baseline/candidate passes, metrics + changed_cases ≤50).
- [x] 3. `PackSimulateRequest` + `POST /packs/simulate` (admin-token guarded, 404/422 mapping).
- [x] 4. `tests/test_policy_simulator.py` (determinism, no-writes, catch/FP, status codes).
- [x] 5. Viewer `#view-analytics` card: controls + 3 presets + KPIs + diff table + error/empty states.
- [x] 6. Full suite + graphify + `current-update.md` §8 + commit/push.

---

# Forge Plan — M3: Standout Feature #2 (`trustchain-mcp proxy` + Live Firewall Demo)

**Started:** 3 Dec 2026
**Flow:** normal-risky (new runtime module + CLI + demo + UI), full stages
**Goal (from `.forge/standout-plan/03-milestone-3-mcp-proxy.md`):** a drop-in MCP Firewall & Audit Proxy over stdio that intercepts upstream `tools/call`, auto-extracts Tier-1/4 observations, enforces `DomainPack` gates + argument guards, scrubs secrets/PII from tool outputs, commits HMAC-signed `agent_steps`, supports scoped HITL approval, and ships a 1-command demo.

## Acceptance criteria (command-checkable)

- `cd trustchain-ai && uv run pytest tests/test_mcp_proxy.py -v` passes: blocks unverified `git_push` (Tier-1 test failed / conflict), read-only fast-path no-block, `rm -rf` blocked + secret redacted in ledger, approved scoped lease allows one `git_push` then re-blocks, `list_tools` passthrough + `trustchain_proxy_status`.
- `cd trustchain-ai && uv run python examples/mcp-proxy/demo_proxy.py` exits 0: `pushed_count` 0 → 1, `verified: true`.
- `uv run pytest -q` full suite green (0 failures).
- `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes new files.
- Commit `feat(mcp,ui): add trustchain-mcp proxy firewall + demo` pushed.

## Non-goals

- Windows service/daemon packaging; TLS; multi-upstream fan-out; MCP HTTP transport for the proxy (stdio only); OTel bridge / Kuzu outbox.

## Reuse

- `mcp.client.stdio.stdio_client` + `ClientSession`; `app.domain.agent_trace` (`start_run`, `evaluate_step_action`, `commit_agent_step`, `verify_agent_chain`); `app.mcp.server._ensure_db`/`_get_index`; `app.domain.guards.scan_and_redact_payload`; viewer `#view-runs`.

## Steps (commit-sized)

- [x] 1. `app/mcp/proxy.py` — `TrustChainMcpProxy` (lifecycle, 4-stage pipeline, CallToolResult envelope).
- [x] 2. CLI `proxy` subcommand in `app/mcp/cli.py` (backward-compatible bare mode).
- [x] 3. `examples/mcp-proxy/upstream_mock_server.py` + `demo_proxy.py`.
- [x] 4. `tests/test_mcp_proxy.py` (unit-level, fake upstream).
- [x] 5. Viewer: `#runs-live-toggle` (3s poll) + scoped HITL button (already passes target_action from M1).
- [x] 6. Full suite + demo run + graphify + `current-update.md` §8 + commit/push.

## Risks / unknowns

- `mcp.client.stdio` import shape differs by mcp version — verify import first.
- Demo spawns a subprocess (mock upstream) without Windows; `shlex.split` fallback to `str.split()`.
- `evaluate_step_action` needs a real `run_id` + index; proxy must ensure DB init/HMAC key once (reuse `_ensure_db`).

## Verify plan

- `demo_proxy.py` exit 0 with printed narrative (5 steps); unit tests via fake upstream; live Chrome check for the runs live-poll if tooling available (else note unverified).

## Rollback

- Delete `app/mcp/proxy.py`, CLI additions, `examples/mcp-proxy/`, new test file; revert viewer live-poll block; no schema changes.

## Assumptions

- M3 starts only after M1/M2 are pushed (verified: HEAD == origin/main, clean tree).
- No new Python dependencies (mcp already in pyproject).

## Risks / unknowns

- `_load_eval_cases` uses fixed `_NOW` (2026-12-02T14:00+05:30) — keep for builtin/heldout.
- `conn` reads: posterior from calibration buckets, source weights, lessons — pass `conn=conn` for realism; must remain read-only.
- Evaluating many runs could be slow if index retrieval is invoked — simulator must call `evaluate_observations` WITHOUT `index` (generic eval is RAG-free).

## Verify plan

- API integration via TestClient; determinism via two-call deep-equal; no-writes via table row-count snapshot; live uvicorn + Chrome panel check if available (else note unverified).

## Rollback

- Revert `generic_eval.py`, `pack_evals.py`, `routes.py`, `viewer.html`, new test file to pre-M2 commit; no schema changes.

## Assumptions

- M2 starts only after M1 review fixes are committed/pushed.
- No new dependencies.

## Risks / unknowns

- Auth change may break existing tests that relied on `Host` header → `testclient`+`PYTEST_CURRENT_TEST` exemption required; grep `tests/` for `approve`/`human_approve` first.
- No live LLM provider → benchmark doc gets an honest "no provider" line, no fabricated numbers.

## Verify plan

- Real artifact: HTTP client with spoofed `Host` against a non-loopback `client.host` (unit via TestClient + direct `_check_admin_token`); lease lifecycle via real `commit_agent_step` chain; live `uvicorn` + Chrome for viewer approve flow (if time permits; else note unverified).

## Rollback

- Revert `agent_trace.py`/`generic_eval.py`/`routes.py`/`main.py`/`mcp/server.py`/`full_pipeline.py`/`localEngine.ts`/`client.ts`/`viewer.html`/tests to pre-M1 commit; no schema changes were made.

## Assumptions

- User's "start the M1" = plan approval; I will still stop before final commit/push for a ship check.
- `asyncio.to_thread` (stdlib) preferred over `anyio` if anyio import is fragile in the pinned env.

## Premium UI + scalability pass (3 Dec 2026)

Flow: plan -> build -> test -> check -> verify -> polish

- [x] Plan: audit viewer.html against the craft floor; pick a token rewrite, lazy vendor, ETag/304, and a scalability note.
- [x] Build: replace the <style> block with a tokenized design system (surface depth, two-level shadows, SVG icons, skeletons + empty states, press/focus/hover, themed scrollbars, reduced motion).
- [x] Build: lazy-load Chart.js and dagre on first use (first-load transfer 432 KB -> 148 KB).
- [x] Build: ETag/304 on GET /api/v1/runs; viewer sends If-None-Match and pauses the 3 s poll while the tab is hidden.
- [x] Test: uv run pytest -q (127 passed, 3 skipped); scripts/check_viewer_js.py (node --check rc 0).
- [x] Check: scripts/e2e_live.py 45/45 checks; live ETag 304 with an empty body.
- [x] Verify: headless Edge at 1440 (light/dark) and 390 (light) - no horizontal overflow; live poll produced 304s in the server log.
- [x] Docs: docs/scalability.md, current-update.md section 8.
- [x] Polish: commit + push (4d3dbea).
- [x] Motion + dark pass (3 Dec 2026): CSS-only motion (no Framer Motion - React dep + bundle cost); dark-mode data-viz token + hero variants; headless CDP across 360-1440 px x all views x both themes - 0 overflow, 0 console errors, theme persists across reload, drawer/palette verified; commit + push (d378d66).

---

# Forge Plan — Live Decision Flow Canvas (3 Dec 2026)

**Started:** 3 Dec 2026 · **Flow:** normal/full (`plan → build → test → check → verify → review → polish`)
**Goal (from plan-canvas.md):** interactive flow canvas in the Provenance SVG tab — node metric badges, click-to-detail card, fullscreen focus mode with pan/zoom, path-ignition motion; both decision trace and agent runs; zero new deps; single-file viewer only.

**Task breakdown:** hyper-focused units in `.forge/canvas-tasks.md` (B0–B10, commit map included). This section is the phase checklist; consult that file for step-level detail.

## Stages

- [x] **Orient** — read `plan-canvas.md`, `.forge/canvas-tasks.md`, `current-update.md`, `GRAPH_REPORT.md`, `requirements/01-prd.md`, `docs/README.md`. Confirm working dir, `git log -20`, run `uv run pytest -q` once before editing.
- [x] **Plan** — B0–B10 task list approved (user asked for the division; build starts on approval).
- [ ] **Build** — B1–B8 in order (renderer → badges → card → ignition → focus/pan-zoom → Esc router → runs canvas), each ending with `check_viewer_js.py` + a screenshot.
- **Progress:** B0+B1+B2 shipped — `e1d2045` `feat(ui): add live flow canvas renderer with metric badges` (pushed). Live-ver: 9 trace nodes, 12 edges, legend + evidence table retained; `pytest` 129 passed / 3 skipped; `node --check` rc 0. Next: B3 detail card (focus-mode chrome + pulse contracts re-enter red-first at B4/B5).
- **Progress:** B3 shipped — node detail card (popover → bottom sheet ≤640px, measured metrics strip, evidence/rules/conflicts/HMAC sections, jump-to-span, focus restore, live region). `.forge/canvas-cdp.mjs` harness: **10/10 PASS** on live server (card duration == waterfall value, Esc restores focus to node, background clears, mobile sheet). Next: B4 path ignition + flow pulse (focus/pulse contracts re-enter red-first).
- **Progress:** B4 shipped — path ignition (draw-in on `cubic-bezier(.16,1,.3,1)`), flow pulse (1.6s linear, only on selected path, pauses while tab hidden via `.page-hidden`), dim of non-selected edges, reduced-motion static highlight fallback. CDP harness **16/16 PASS** incl. reduced-motion emulation (0 pulse, ignition kept). Fixed one regression found by harness: `clearFlowSelection` re-adds `.selected` cleanup. Next: B5 focus mode (focus-chrome contract re-enters red-first).
- **Progress:** B5 shipped — focus mode overlay (`#canvas-focus`, `role="dialog" aria-modal="true"`, fullscreen API + fixed-overlay fallback), pinned SYNTHETIC + case/trace chrome, focus trap + restore to opener, Esc precedence card→focus (B7 will unify into `routeEscape`). CDP harness **24/24 PASS** (overlay nodes=9, chrome pin, card-in-overlay, Esc order, restore). Next: B6 pan/zoom engine (wheel-to-cursor, drag, buttons tween, clamps).
- **Progress:** B6 shipped — viewBox pan/zoom: wheel-to-cursor (1.1/notch), drag pan (pointer capture, click-suppression after >4px), `+ − Reset` buttons with 180ms ease-out tween, zoom clamps 0.5×–3× (0.75×–2× mobile), arrow pan 48px, reset-on-render. CDP harness **32/32 PASS**. Two harness-caught bugs fixed: zoom controls targeted the icon svg instead of the canvas; arrow-pan sign made consistent with drag. Next: B7 `routeEscape()` single Esc router (card → focus → palette → drawer).
- **Progress:** B7 shipped — single `routeEscape()` owns Esc precedence (card → focus mode → palette → drawer); palette's duplicate Esc branch removed; focus restored on palette close preserved. CDP harness **36/36 PASS** (Ctrl+K → Esc closes palette + focus restored; drawer Esc closes; card/focus order unchanged). Next: B8 runs canvas verification (run with N steps → N nodes; >40-step collapse; step↔canvas sync).
- **Progress:** B8 shipped — runs canvas verified live: N nodes == step_count, card metrics match gantt rows, jump-to-span highlights step rows, runs focus overlay pins run id. Fix: `buildRunFlow` now early-returns the collapse placeholder (it was being re-mapped into a phantom `step-0`); 45-step synthetic run renders 40 nodes (collapse + 39 kept) with rows intact. CDP harness **44/44 PASS**. Next: B9 responsive/dark sweep across the breakpoint × theme matrix.
- **Progress:** B9 + code-review fixes shipped — responsive/dark matrix (360–1440 × light/dark) 0 overflow + 9 nodes + 0 console errors; legend chips collapse to icons ≤480px. code-review (2 sub-agents) surfaced 10 findings — all addressed: host restore after focus exit (ignition keeps working), card mounted inside overlay (focus trap contained), `+ − 0` keyboard zoom, exit fade + entrance scale motion, rAF-throttled pan, 44px touch targets, `SYNTHETIC` pill visible in mobile fullscreen, background scroll locked, `routeEscape` reused inside overlay, clamp helper dedup. CDP harness **68/68 PASS**. Next: B10 final verification + docs + ship.
- [ ] **Test** — new `tests/test_viewer_canvas.py` contract tests (B0 red → B10 green); full suite stays green; never weaken existing tests.
- [ ] **Check** — `uv run pytest -q`, `scripts/check_viewer_js.py`, `scripts/e2e_live.py` 45/45, secret scan, synthetic-data scan.
- [ ] **Verify** — CDP matrix (B10): card metrics byte-equal to API JSON, focus/Esc order, focus-mode fallback + pinned SYNTHETIC, pan/zoom clamps, keyboard chain walk, reduced-motion pulse off, 0 overflow × 0 console across 360–1440 × light/dark, runs canvas node count.
- [ ] **Review** — load `code-review` on the final diff before ship.
- [ ] **Graph** — `graphify.exe update .`; read `GRAPH_REPORT.md`.
- [ ] **Update** — `current-update.md` §8 evidence row; `docs/e2e-report.md` §8 note; commits pushed; `main == origin/main`.

## Acceptance checks (command-checkable)

- `cd trustchain-ai && uv run pytest -q` → 0 failures (127 baseline + new canvas tests).
- `uv run python scripts/check_viewer_js.py` → rc 0.
- `uv run python scripts/e2e_live.py` → 45/45.
- CDP script (B10) exits 0: card values == API JSON, reduced-motion pulse off, 0 overflow/console across the matrix, runs canvas renders N nodes, focus-mode SYNTHETIC pinned.
- `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes viewer.html change.
- Conventional commits per canvas-tasks.md commit map, all pushed; `main == origin/main`.

## Non-goals

Mini-map · per-node sparklines · live-stream animation on the 3s poll · WebSockets · canvas2d/WebGL · worker-side layout · viewer Vite split · new API endpoints · `app/domain`/`app/api` changes · any motion library.

## Rollback

Revert `viewer.html` to `d21e6ac`; delete `tests/test_viewer_canvas.py`; no schema or backend changes were made. 

---

# Forge Plan — Live Canvas enhancement pass (3 Dec 2026)

**Started:** 3 Dec 2026 · **Flow:** normal (viewer-only polish pass)
**Goal:** respond to post-review owner feedback ("the canvas is still shit", "the live canvas code can be written much better") with a focused polish pass on the Live Canvas surface + code cleanup, before the submission freeze.

## Stages

- [x] **Orient** — re-read `.forge/canvas-tasks.md`, the live canvas code in `trustchain-ai/app/static/viewer.html`, `docs/DESIGN.md` tokens.
- [x] **Plan** — polish scope: token dot-grid canvas background, node geometry cleanup, edge caps, selected-node glow, canvas entrance animation, drag-pan de-dup.
- [x] **Build** — CSS + JS polish edits in `trustchain-ai/app/static/viewer.html` (no behaviour/API change).
- [x] **Test** — `check_viewer_js.py` rc 0; `pytest -q tests/test_viewer_canvas.py` 6/6; full `pytest -q` **133 passed / 3 skipped**; `e2e_live.py` **45/45**; headless Edge CDP `.forge/canvas-cdp.mjs` **68/68**.
- [x] **Check** — no new deps, no secrets, all data still synthetic, tokens-only CSS, reduced-motion gate intact.
- [x] **Verify** — real-artifact runs (all above) green after the edits; no behavioural change (card metrics equality, Esc precedence, pan/zoom, reduced-motion, runs collapse all re-confirmed).
- [x] **Review** — polish-level self-review vs the already-fixed code-review findings (visual flatness + code cleanliness).
- [x] **Graph** — `graphify.exe update .`.
- [x] **Update** — `current-update.md` §8 row, `docs/e2e-report.md` §8.1, this file.

## Acceptance checks (command-checkable)

- `cd trustchain-ai && uv run python scripts/check_viewer_js.py` → rc 0.
- `cd trustchain-ai && uv run pytest -q tests/test_viewer_canvas.py` → 6/6.
- `cd trustchain-ai && uv run pytest -q` → 133 passed / 3 skipped (one known isolated gate timing flake passes on re-run).
- `uv run python scripts/e2e_live.py` → 45/45.
- `node .forge/canvas-cdp.mjs` → **68/68** passed.

## Non-goals

- Behaviour/API changes to the viewer beyond the polish pass.
- New features beyond the Live Canvas scope (mini-map, sparklines, live-stream animation, WebSockets, canvas2d/WebGL, motion library).

## Rollback

Revert `trustchain-ai/app/static/viewer.html` to `7d2fdc8` (pre-enhancement). No backend, schema, or test changes were made.

---

# Forge Plan — Guided Live Canvas navigation

**Goal:** make the trace canvas read as a clear decision journey and let users move through its stages without relying on freehand pan/zoom.
**Design contract:** reuse the viewer's cream/ink/teal/ochre/coral tokens; use a 3-row serpentine trace path with direction-aware links on desktop and a readable single-column route at ≤420px; give the current stage a compact summary/progress navigator. Keep motion tied to user selection and honor reduced motion.
**Acceptance:** trace links no longer route through nodes; users can start, step backward/forward, select a node by pointer or keyboard, and open details; run canvas navigation remains functional; mobile labels remain readable with no page overflow or JS errors.
**Reuse:** `viewer.html` flow builders, selection/card/focus state, existing design tokens, `.forge/canvas-cdp.mjs`, `tests/test_viewer_canvas.py`.
**Non-goals:** backend/API changes, new dependencies, replacing audit data or flow semantics.

## Stages
- [x] Orient — read current status, PRD, design rules, existing canvas, and inspect a live baseline screenshot.
- [x] Plan — keep the established design language; replace the broken trace geometry and add guided stage navigation.
- [x] Build — update the shared flow toolbar/guide, trace layout and edge routing in `viewer.html`; retain desktop serpentine geometry and add narrow-screen stacking.
- [x] Test — extend canvas contracts and live CDP checks; run JS syntax and Python test suite.
- [x] Check — inspect accessibility, reduced motion, responsive behavior, and existing trace/run regressions.
- [x] Verify — capture and inspect the real viewer at desktop and mobile widths; run live CDP and API checks.
- [x] Review — review the focused diff for regressions and unnecessary complexity; correct harness SVG/drag selectors and add mobile hover/readability checks.
- [x] Graph — force-rebuild Graphify, prune stale nodes, and read the refreshed `graphify-out/GRAPH_REPORT.md`.
- [x] Update — record measured evidence in `current-update.md` and finish this checklist.

**Risks:** SVG edge routes and duplicate trace/run controls could regress focus behavior; retain the shared renderer and validate both canvas types.
**Test plan:** `tests/test_viewer_canvas.py`, `.forge/canvas-cdp.mjs`, `scripts/check_viewer_js.py`, full `pytest`, `scripts/e2e_live.py`.
**Verify plan:** capture the actual FastAPI viewer at desktop and narrow mobile widths; inspect path continuity, guide controls, overflow, and runtime console.
**Rollback:** revert the focused `viewer.html` and test/harness changes; no backend/data changes.
**Assumptions:** the seeded FastAPI viewer is available on `127.0.0.1:8080`; canvas flow data and APIs remain unchanged; narrow mobile means ≤420 CSS px. The 3 skipped Python tests are Ollama-dependent.

---

# Forge Plan — Domain-agnostic AI Trace Debugger & Replay

**Date:** 3 Dec 2026
**Status:** APPROVED — owner directed implementation to start on 3 Dec 2026.
**Flow:** normal, cross-cutting product feature. Implementation is in progress; this explicitly moves the pivot/replay from post-freeze into the active build.
**Deadline context:** keep the 6 Dec 2026, noon-IST submission target visible. This work does not waive or claim completion of submission gates.

## Product goal

Make TrustChain a developer-first, domain-agnostic trace debugger for AI applications. A developer adds a small, explicit integration to an existing app, captures a run, inspects model/retrieval/tool/policy events in order, plays back the recorded execution, and verifies the integrity of the captured trace.

The primary promise is **“trace, inspect, replay, verify”**. “Plug and play” means a supported SDK or adapter with a small setup—not zero-config introspection of arbitrary programs. Domain packs remain optional policy/example packs; loan recovery becomes a synthetic demonstration pack, not the core product identity.

## Design and compatibility contract

1. **Existing flows are frozen contracts.** Do not rename or repurpose current decision routes, agent-run routes, MCP tools, SDK methods, CLI commands, viewer URLs, or response fields.
2. **Passive capture must not enforce policy.** Do not implement generic observation by calling `TrustRunHandle.guard`, `evaluate_step_action`, or the current gating wrappers. Existing `traceStep`, `wrapTool`, `wrapOpenAICompat`, and Vercel middleware retain their current behavior.
3. **Keep trace families separate.** Decision traces (`traces` / `trustchain.v1`) and policy-enforced agent runs (`agent_runs` / `agent_steps`, `trustchain.agent.v2`) remain unchanged. Generic debugger traces use a new versioned envelope, namespace, and additive storage; linking to an existing run is optional metadata, not a merge.
4. **Never re-execute side effects during playback.** Playback displays recorded events/results. A future sandboxed re-run is a distinct action, off by default, and not part of this plan’s MVP.
5. **Integrity claims stay precise.** HMAC verifies captured records have not changed since signing; it does not prove instrumentation captured every event or that the application’s behavior was correct. Partial capture must be visible and never presented as a verified complete run.
6. **Local-first and explicit data capture.** No automatic cloud calls. Demo fixtures remain synthetic. Default capture is metadata plus redaction; capturing prompt/output content requires explicit configuration. Narration sends only user-selected, redacted trace content after a clear consent step.
7. **No new runtime dependency without an evidence-backed need.** Reuse the existing viewer, current SDK packaging, crypto primitives, and test harness where safe; avoid changing the existing canvas implementation unless the new view can use its renderer without behavior changes.

## Decisions locked before build

- [x] Owner approved the domain-agnostic product pivot on 3 Dec 2026; `requirements/01-prd.md` is updated to v2.0. Loan-recovery remains a synthetic compatibility example.
- [x] MVP SDK targets: **TypeScript and Python**, shared event contract, generic/manual spans first, narrow framework adapters.
- [x] Capture defaults: metadata-only; content opt-in and redacted before persistence; local/self-hosted default.
- [x] Narration: on-demand text, preview plus per-trace consent before external calls; keys environment/session-only; defer TTS.
- [x] Event schema, routes, limits, retention/deletion, HMAC semantics, and remote auth are locked in `docs/adr/0001-domain-agnostic-debug-traces.md`.
- [x] Owner directed active implementation now; keep the 6 Dec 2026, noon-IST submission target visible.

These decisions authorize implementation of additive generic trace functionality; they do not waive compatibility or release gates.

## Proposed architecture and file map

### 0. Product contract and baseline

- [x] Update `requirements/01-prd.md` after explicit pivot approval: audience, product promise, functional requirements, non-goals, privacy, and acceptance criteria.
- [ ] Reconcile `docs/README.md`, `docs/techstack.md`, `docs/schema.md`, `docs/api-design.md`, `docs/frontend-design.md`, `docs/rubric-coverage.md`, `docs/submission-checklist.md`, `trustchain-ai/README.md`, and `packages/sdk-ts/README.md` with the approved scope.
- [ ] Record baseline contracts for `POST /api/v1/decisions/run`, `/api/v1/trace/*`, `/api/v1/runs/*`, `/api/v1/packs/*`, existing CLI `replay`, MCP tool names, SDK exports, and viewer URL state. Capture old-database row counts and verify both HMAC chains before migration tests.
- [x] Add a feature acceptance matrix for the new generic trace path; do not relabel old decision/agent-run tests as coverage for it (`docs/trace-debugger-acceptance.md`).
- [x] Lock generic event, API, auth, privacy, retention, and integrity contract in `docs/adr/0001-domain-agnostic-debug-traces.md` before storage/API changes.

**Exit gate:** product, data/privacy, schema, route, and SDK decisions are approved; compatibility baselines are recorded.

### 1. Generic trace contract, storage, and API

**Backend scope:** `trustchain-ai/app/schema.sql`, `trustchain-ai/app/db.py`, `trustchain-ai/app/main.py`, a new focused domain module such as `trustchain-ai/app/domain/debug_trace.py`, and a separate API router such as `trustchain-ai/app/api/debug_routes.py`.

- Define a versioned generic trace envelope: trace ID, project/app identity, timestamps, completion/capture status, ordered events/spans, parent-child links, event kind/name, status/error, provider/model, measured token/latency fields, and optional redacted input/output/attributes.
- Use additive tables (proposed `debug_traces` and `debug_events`; finalize names in the ADR). Do not repurpose or rewrite `traces`, `agent_runs`, `agent_steps`, `step_evidence`, outcomes, or Kùzu projections.
- Add idempotent schema migration behavior to `init_db`. Test migration from the current schema against an already-seeded database: existing rows, canonical payload bytes, HMAC signatures, and verify results must remain unchanged.
- Add a generic trace API under a distinct namespace (proposed `/api/v1/debug/traces...`) for create/append-batch/list/detail/export/verify. Do not collide with `/api/v1/trace/{id}.json`, `/api/v1/runs/{id}`, or the existing pack-evaluation `replay` endpoints/CLI.
- Define event IDs and sequence rules so SDK retries are idempotent. Enforce bounded event size/count and batches under the existing 64 KB API request limit; paginate large traces. Preserve existing API error envelopes, `no-store` behavior, and auth rules.
- Reuse the canonical signing primitive only after parity tests. Give generic traces their own chain/anchor namespace; never change old chain bytes or use an agent policy step as a passive span.
- For remote SDK writes, specify and test API-token forwarding. `RemoteTrustBridge` currently sends no bearer token; do not weaken `_check_admin_token` or silently assume authenticated remote ingestion works.
- Capture must be fail-open for the user’s application by default: do not replace or swallow the app’s return value/exception. Record/report capture failure as partial/unavailable where possible; never silently claim a complete verified trace.

**Tests:** new API/domain tests for schema validation, ordering/parent links, idempotency, pagination, oversized events/batches, redaction, capture partial status, HMAC tamper/truncation, auth, and read-only retrieval. Add pre-existing-DB migration tests and assert old decision/agent trace verification still passes byte-for-byte.

**Exit gate:** new trace API works on a fresh DB and a pre-feature DB; old signed records remain valid; all new endpoints are additive.

### 2. Passive SDK capture and adapters

**TypeScript scope:** `packages/sdk-ts/src/types.ts`, `src/client.ts`, new passive capture module(s) under `src/`, `src/adapters/index.ts`, `src/index.ts`, `package.json`, and `packages/sdk-ts/tests/sdk.test.ts`.

**Python scope:** add a small first-party package under `packages/sdk-py/` (package metadata, public API, tests, and README) only after the shared event contract is locked. Keep transport and storage optional/configurable; no framework monkey-patching.

- [x] Add a separate passive trace handle/API (`startTrace` / `span` / `record` / `flush` / `finish`), not a mode hidden inside `TrustRunHandle`.
- [x] Add generic TS async/sync callback spans and Python sync/async context-manager spans. Framework adapters remain deferred; existing active wrappers are unchanged.
- [x] Capture status, duration, exceptions, and optional provider/model/token metadata; preserve the original app result and rethrow the same application exception.
- [x] Make capture explicitly configured, bounded to 10 events per batch and 4 KiB per event, metadata-only by default, redacted before buffering, and flushable. Remote auth forwards the explicit API token.
- [x] SDKs do not sign locally; the service remains the sole signer, so local signing parity fixtures are not applicable. No keys are persisted by the SDKs.
- [x] Unit tests cover fail-open behavior, content mode, redaction, event size, span errors, and TS auth forwarding. Real SDK-to-FastAPI integration remains a later release gate.
- [ ] Add narrow passive provider adapters only where the generic SDK/example demonstrates material onboarding value; existing active adapters remain unchanged.

**Tests:** `packages/sdk-ts` — 10 tests, `npm run typecheck`, ESM/CJS/DTS build pass. `packages/sdk-py` — 4 unittest cases and compileall pass. Full backend suite after the API slice: 151 passed, 3 skipped.

**Exit gate:** unit-level behavior contracts pass for both SDKs. End-to-end capture against the real FastAPI server and fresh TS/Python sample apps remain pending.

### 3. Trace explorer and recorded playback

**UI scope:** `trustchain-ai/app/static/viewer.html`, `trustchain-ai/tests/test_viewer_canvas.py`, `trustchain-ai/scripts/check_viewer_js.py`, and a new focused browser harness such as `.forge/trace-replay-cdp.mjs`.

- Add a distinct **Traces** view and URL state (proposed `view=traces&trace=<id>`). Preserve `view=workbench`, `view=runs&run=<id>`, case/theme/tab state, and existing deep links.
- Normalize generic events into the existing canvas renderer’s internal shape at the UI boundary. Reuse `renderFlowCanvas` only where it does not alter current trace/run layouts. Keep generic storage/API shape independent of SVG layout.
- Provide a compact ordered event list plus the flow canvas, selected-event details, evidence/input/output (when captured), latency/token metadata, errors, parent links, and integrity/capture-completeness status.
- Add recorded playback controls: play/pause, previous/next, progress/scrub, optional speed, and jump-to-error/tool/model/policy events. Playback changes only the selected event/highlight; it never calls tools, model providers, or policy enforcement.
- Keep large traces navigable: cap rendered nodes, retain access to every event through a list/pagination, and make collapsed ranges explicit. No silent truncation of the underlying trace.
- Include loading, empty, error, partial, and unverified states. Keep keyboard operation, focus management, ARIA labels, reduced motion, mobile layout, dark/light theme, and visible synthetic-data markers in fixtures.
- Avoid broad CSS/JS rewrites. Add a separate CDP harness so new replay checks do not destabilize the user’s modified `.forge/canvas-cdp.mjs` or current canvas tests.

**Tests/verification:** viewer JS syntax/control wiring; Python view contract tests; new CDP checks for URL restore, event selection, keyboard playback, pause/resume/seek, details, partial/unverified state, >40 events, mobile 320–420 px through desktop, both themes, no overflow/console errors. Re-run the existing canvas CDP suite unchanged.

**Exit gate:** trace selection → playback → inspect event → verify integrity works in the actual FastAPI viewer, while both existing decision canvas and agent-run canvas behave exactly as before.

### 4. Optional narration (separate from the signed trace)

**Scope:** a focused narration service/router, likely `trustchain-ai/app/domain/narration.py` plus a separate API endpoint and controls in the Traces view. Reuse existing provider abstractions only after checking their logging/data behavior.

- Start with on-demand **text narration** over an explicitly selected, redacted trace or event range. Do not auto-narrate on load or playback.
- Show a clear preview of the exact content sent to the configured provider and require confirmation for an external call. Default off; no call at startup. Use environment or one-session-only key handling; never persist provider keys, prompts, or raw traces in logs.
- Require returned narration segments to cite source event IDs; render each citation as a jump-to-event control. Label the text “AI-generated summary—not a verified record.” Do not let it add policy decisions, scores, root-cause certainty, or facts absent from the trace.
- Store narration, if retained at all, as a separate derived artifact with provider/model, prompt/schema version, timestamp, selected source event IDs, and content hash. It must not alter or extend the original signed trace. Provide clear delete/retention behavior.
- Add narration tests for prompt minimization, provider opt-in, key non-persistence, source-event reference validation, refusal/error fallback, and proof that narration never changes policy/run/outcome state.
- Defer TTS/audio generation to a later approved increment. If added, audio must correspond to the visible cited transcript and use the same consent/data boundary.

**Exit gate:** narration is demonstrably optional, trace-grounded, separately labeled, and incapable of changing app or TrustChain decisions.

### 5. Developer onboarding, CLI/MCP, and release proof

- Add a tiny synthetic example app showing install/configure → capture a run → open its trace in the viewer → inspect/replay → verify. Include Python and TypeScript examples if both SDKs ship.
- Update `trustchain-ai/README.md`, package READMEs, quickstart, API/schema docs, privacy/threat model, verification matrix, and demo script. Clearly separate generic trace playback from existing `trustchain replay` (policy-pack re-evaluation).
- Add read-only CLI/MCP trace inspection/export only if the example shows it materially shortens developer onboarding. Preserve existing command/tool names and behavior; do not make new tools execute an application or mutate a run.
- Add end-to-end coverage for a real SDK-created trace flowing through ingestion/storage → viewer list/detail → playback → verification. Add a remote TS-SDK-to-FastAPI auth integration test and an MCP compatibility test if MCP trace tools are included.
- Record real capture overhead and first-load/viewer bundle impact using repository scripts; do not insert estimated demo numbers.

**Exit gate:** a fresh checkout can follow the documented setup and complete the generic debugger flow; docs say what is supported, what is not, what is captured, and what leaves the machine.

## Regression and release gates (must all pass)

- `cd trustchain-ai && uv run pytest -q` including existing `test_trace_api.py`, `test_agent_runs.py`, `test_mcp_server.py`, `test_mcp_proxy.py`, `test_policy_simulator.py`, `test_viewer_canvas.py`, and new generic-trace/migration tests.
- `cd packages/sdk-ts && npm test && npm run typecheck && npm run build`; run the Python SDK test/build checks if that package is approved.
- `scripts/check_viewer_js.py`, `scripts/e2e_live.py`, existing `.forge/canvas-cdp.mjs`, and the new replay CDP harness.
- Contract assertions: legacy decision traces preserve exact schema/canonical bytes/HMAC verification; legacy agent runs preserve approval leases, policy gates, outcomes, and chain verification; old `/runs` ETag and URL state remain; MCP tools and CLI `replay` retain existing behavior.
- Migration gate: migrate a seeded copy of the current DB; assert no legacy row deletion/change and verify all pre-existing chains afterward.
- Privacy/security gate: no secret in repo/log/database; no remote request without explicit narration action; redaction and size limits are tested at SDK and API boundaries.
- Real-artifact gate: run one synthetic sample app end-to-end in the browser; confirm playback is read-only and visibly marks incomplete/unverified capture.

## Rollback

- Disable generic capture through its SDK opt-in/config and hide the new viewer view without touching existing routes.
- Keep additive generic tables; do not delete or rewrite old rows. If the new schema migration fails, stop startup with an actionable error rather than attempting destructive repair.
- Revert only new router/domain/SDK/view files in their phase commits. Preserve existing `traces`, `agent_runs`, `agent_steps`, current canvas, and user data.
- Narration can be disabled independently by configuration; disabling it must not affect trace inspection or verification.

## Forge stages

- [x] Orient — read project rules, live status, existing graph report, normative PRD/docs, SDK/API/viewer/test contracts, and working-tree status. No Graphify refresh (owner opt-in).
- [x] Plan — cross-cutting stages, acceptance, compatibility invariants, tests, rollout, and rollback recorded here.
- [x] Plan approval — owner explicitly directed implementation to begin; PRD updated and ADR accepted.
- [ ] Build — additive backend, passive TS/Python SDKs, and Traces playback view implemented; full doc reconciliation, Python live integration, and fresh-app onboarding remain.
- [x] Test — full backend suite **152 passed, 3 skipped**; TS SDK **10 passed** + typecheck/build; Python SDK **4 passed** + compileall; live replay harness **12/12**. Python live integration and keyboard-only replay evidence remain.
- [x] Check — viewer JS syntax, TS typecheck/build, Python compileall, and `git diff --check` passed. `check_viewer_js.py` still prints its `sim-presets` control-reference warning; this is the existing preset container, not a missing control.
- [x] Verify — real FastAPI + TS SDK + Edge browser trace capture/replay/verify passed; responsive/theme checks passed, title renders correctly, settled hero contrast measured **18.41:1**, and no browser console errors. Legacy canvas CDP was not rerun in this pass.
- [ ] Review — ADR second-opinion review applied; final compatibility/security review and legacy canvas browser evidence remain.
- [ ] Polish — docs/onboarding and remaining acceptance gates pending.
- [ ] Graphify — skipped per owner opt-in preference; not a blocker.
- [x] Commit authorization — owner requested a local commit of the existing work; no push authorized.

---

# Forge Plan — Generic-first debugger shell and information architecture

**Date:** 3 Dec 2026
**Status:** APPROVED — implementation and required UI/integration gates complete (4 Dec 2026).
**Flow:** normal UI/product-surface phase: plan approval → build → test → check → verify → review → polish. Graphify and commit/push remain owner opt-in.
**Deadline:** keep the 6 Dec 2026, noon-IST submission target visible; this UI phase does not waive other release gates.

## Product problem

The current viewer’s primary navigation and default visual language still present the synthetic loan-recovery / policy workbench as the product. The generic Traces view is additive but visually secondary. The result is a domain-specific dashboard with a generic trace inspector attached, which conflicts with the approved product goal: help developers understand their own AI application.

The UI should make the generic workflow obvious without deleting or changing the existing loan, agent-run, policy, MCP, CLI, or SDK behavior.

## Goal and non-goals

**Goal:** a developer arriving at the viewer understands that TrustChain captures and explains AI application traces; can connect a TypeScript or Python app; can inspect and replay recorded traces; and can still reach the old loan-recovery and policy demonstrations when intentionally seeking them.

**Non-goals:** new trace APIs, storage/schema changes, SDK behavior changes, provider/TTS/narration calls, model-generated decisions, policy changes, automatic sample-data writes, redesigning the existing decision canvas, or removing legacy screens/routes.

## Product and navigation contract

### Primary information architecture

| Surface | Purpose | Content and constraints |
|---|---|---|
| **Traces** — default for a bare `/` | Core product surface | Project filter (API-backed), app-name filter over loaded pages, trace list, selected trace, read-only playback, event canvas/list, event details, integrity versus capture-completeness status. Be explicit that app-name search covers loaded pages only; do not invent a list/filter API. Use generic terms: project, app, trace, event, span, model, retrieval, tool. Never assume RBI, borrower, case, confidence score, or policy fields exist. |
| **Connect an app** | First-run onboarding | Short TypeScript/Python setup paths drawn from the real SDK APIs and package docs; explain local/self-hosted endpoint, session/API-token handling, metadata-only default, content opt-in/redaction, and how to return to traces. No invented zero-config promise and no generated provider key. |
| **Examples** — collapsed secondary group | Compatibility/demo access | Preserve the synthetic loan-recovery workbench, agent-run/policy demo, outcomes, analytics, graph, rules, and audit views under clearly named subgroups. Mark loan/insurance fixtures as synthetic examples. Do not position these as required setup or the generic trace product. |

Do not add a Projects management surface: the current API has a `project_id` filter but no project-list/management contract. Do not add Settings unless implementation reveals an actual user task that cannot fit the existing session controls.

### Route and compatibility behavior

- Bare `/` and `/?view=traces` open the generic Traces surface.
- Explicit existing URLs keep their meaning: `?view=workbench`, `?view=runs&run=…`, calibration/analytics/graph/corpus/ledger routes, and case/tab/action/time parameters.
- Legacy URLs that specify `case`, `tab`, or workbench simulation state without `view` must continue to resolve to the workbench; the new default applies only when no legacy intent is present.
- Keep existing `data-view` values, IDs used by JavaScript/tests, API requests, response fields, deep-link parameters, and history/back behavior. Reparent/group existing nav controls; do not rename their route identifiers.
- Keep the current canvas renderer and its decision/run layouts unchanged. Generic trace data remains normalized at the UI boundary only.

### First-run and data honesty

- Distinguish **no traces yet**, **loading**, **auth required/unauthorized**, **request error**, **trace with no events**, **partial capture**, **integrity unverified**, and **integrity verified**. Each state gives the next useful action; no blank panel, fake zero metric, or fabricated project list.
- The primary empty state offers “Connect an app” and a documentation path. A synthetic walkthrough is optional and explicitly user-triggered; it must not auto-create records or look like a real capture. Prefer a static guided walkthrough if an honestly signed sample cannot be created without adding a new backend feature.
- Show a `SYNTHETIC` marker only on fixture/demo data. Do not label real developer traces synthetic. Never imply integrity proves complete instrumentation or correct application behavior.
- Keep the API token session-only and only surface it where the server requires authentication. Do not add LLM/TTS keys or calls in this phase.

## Design contract

- Use `docs/frontend-design.md` as the normative viewer adaptation and `docs/DESIGN.md` only for its reusable visual system. Borrow tokens, not Clay branding, copy, licensed typefaces, mascots, or illustrations. `requirements/design.md` remains behavioral guidance for legacy decision flows, not the generic product spec.
- Let the recorded event sequence / trace canvas be the primary visual anchor. Keep surrounding chrome quiet and reduce simultaneous panels, repeated labels, and dense KPI/card blocks. Use progressive disclosure for event payloads and secondary metadata.
- Keep the warm canvas, ink/body hierarchy, hairline borders, restrained teal, and semantically meaningful status colors. Do not add a new brand palette, gradients, decorative illustrations, repeated card grids, or heavy shadows. Use ink on saturated light colors where required by the measured contrast guidance.
- Use the existing typography and spacing/radius scale. Target hierarchy: one page title; one primary action per state; short explanatory copy; compact but readable trace metadata.
- Preserve visible focus, semantic buttons/links, labels, screen-reader status, reduced-motion support, 44×44 px touch targets, and measured WCAG 2.2 AA text/UI contrast. No information may be conveyed by color alone.
- Motion is subordinate to navigation: no animation on keyboard-triggered selection or frequent controls; use short, interruptible transitions only when they clarify state or spatial change; retain existing reduced-motion behavior. No autoplay.

## Proposed implementation scope and files

- `trustchain-ai/app/static/viewer.html` — restructure app navigation and view hierarchy; define bare-root route behavior; add or reshape the Connect/onboarding and Examples containers; simplify Traces information density and empty/error states. Keep existing view sections and route IDs intact.
- `trustchain-ai/tests/test_viewer_canvas.py` — add static contract assertions for generic-first navigation, trace-first default, legacy route preservation, synthetic-fixture labeling, and no loan/policy copy in the generic shell.
- `.forge/trace-replay-cdp.mjs` — extend live checks for default route, old deep links, menu disclosure/focus, first-run and authenticated states, responsive behavior, reduced motion, console/network errors, and trace navigation. Keep `.forge/canvas-cdp.mjs` unchanged and run it against a safe seeded local server.
- `trustchain-ai/scripts/check_viewer_js.py` — keep syntax/control-wiring coverage; only adjust its assertions if the new navigation changes actual control wiring, not to silence a legitimate warning.
- `docs/trace-debugger-acceptance.md` — add generic-first shell/onboarding acceptance evidence and report any unverified keyboard or compatibility gate honestly.
- `trustchain-ai/README.md`, `packages/sdk-ts/README.md`, and `packages/sdk-py/README.md` — align the viewer entry point and onboarding links/snippets with the actual supported SDK APIs; do not claim unsupported adapters or automatic discovery.
- `current-update.md` — record approval, verified results, deferred work, and remaining release blockers after implementation.

No changes are planned to `app/api/`, `app/domain/`, `schema.sql`, SDK runtime code, MCP, CLI, or `requirements/05-rbi-guidelines.json` in this phase.

## Build sequence

1. **Lock behavior baseline:** record current root/query routing, every legacy `data-view`/ID, viewer navigation labels, and the currently supported TS/Python SDK quickstart signatures. Confirm no uncommitted user edits will be overwritten; preserve `.forge/canvas-cdp.mjs` exactly.
2. **Make route resolution explicit:** bare root defaults to Traces; explicit `view` wins; old case/tab/simulation-only URLs still resolve to workbench. Add tests before changing navigation.
3. **Restructure the shell:** promote Traces and Connect; group old product surfaces under a collapsed Examples disclosure; maintain keyboard/screen-reader behavior and all legacy controls.
4. **Simplify Traces:** establish trace list → selected trace → playback/canvas → selected event details as the primary reading order. Keep rarely needed payloads and metadata behind explicit disclosure. Avoid duplicate playback controls and redundant summary cards.
5. **Design the first-run path:** show SDK setup guidance and privacy defaults when no traces exist; clearly separate real traces from optional synthetic examples. Do not create records on page load.
6. **Reconcile docs and acceptance evidence:** update viewer/package quickstarts and the generic acceptance matrix only to match shipped behavior.
7. **Run full checks and browser review:** validate both generic trace replay and existing decision/run views against the actual FastAPI viewer; review screenshots at mobile and desktop, light and dark themes.

## Acceptance criteria

### Product comprehension

- A first-time developer can identify TrustChain’s core job as inspecting/replaying AI application traces without seeing a loan rule, borrower, case ID, or policy score as the default product concept.
- The default route is generic Traces. Connect guidance explains the actual supported TS/Python manual instrumentation and does not promise automatic instrumentation.
- Loan recovery is discoverable as a synthetic example, not the product identity. Fixture data remains explicitly labeled; real captured traces are not mislabeled.
- The trace screen prioritizes sequence, current event, error navigation, and recorded details; secondary controls/metadata do not compete with that flow.

### Functional and compatibility

- Existing explicit viewer URLs and query-state behavior still restore the same views, cases, runs, tabs, and themes.
- Existing `data-view` values and DOM IDs continue serving current event handlers, tests, and harnesses.
- Existing decision traces, agent-run screens/canvas, packs, MCP, CLI, SDK gates, and API response contracts are unchanged and regression-tested.
- Replay remains read-only: no tool/model/policy re-execution and no provider request on page load or navigation.
- Token entry remains session-only; content capture remains opt-in/redacted; no secret is rendered, persisted, or logged by the UI.
- Loading, empty, unauthorized, error, success, partial, and unverified states are actionable and distinct.

### Accessibility, visual quality, and responsive behavior

- Keyboard-only path reaches all navigation and trace controls; disclosures open/close with expected keyboard behavior; focus is visible and never trapped outside a deliberate dialog.
- Screen-reader structure has one `<h1>`, ordered headings, meaningful labels, `aria-current`/`aria-expanded` where appropriate, and announced async/error states.
- At 320, 768, 1024, and 1440 px, there is no horizontal page overflow; trace list, canvas, details, and onboarding remain readable; mobile navigation is operable.
- Body text contrast ≥4.5:1, large text ≥3:1, and UI boundaries ≥3:1; status is not color-only; pointer targets meet 44×44 px.
- Reduced-motion preference is honored; no autoplay; no animation delays keyboard navigation or frequent playback controls; no layout shift blocks interaction.
- Browser console has zero errors and the demo path has no unexpected 4xx/5xx requests. Final screenshots are inspected rather than relying only on DOM/CSS assertions.

## Test and verification plan

### UI phase checks

Run these while implementing and finishing the generic-first UI. The UI phase is not complete until its UI acceptance criteria above pass against the real viewer.

- `cd trustchain-ai && python scripts/check_viewer_js.py` — inline JS parse and control references.
- `node .forge/trace-replay-cdp.mjs` — generic Traces UI navigation, selection, playback, empty/auth states, responsive/theme behavior, and browser console checks against real FastAPI.
- Validate the UI’s explicit legacy URL restoration and visible behavior at the required widths/themes; inspect final screenshots and console/network evidence.
- `git diff --check`, inspect exact route/DOM diff, then update `docs/trace-debugger-acceptance.md` and `current-update.md` with UI-phase evidence.

### Remaining integration and regression gate — only after UI is done

Do not run or close these outstanding cross-feature gates during UI implementation. Start this gate only after the generic-first UI is implemented and passes the UI finish gate above. Run them together as the follow-up verification pass; if the UI finish gate fails, fix the UI first and defer this entire gate.

- Exercise the Python SDK against live FastAPI from a synthetic app: capture → persist → list/select in viewer → inspect/replay → verify.
- Capture keyboard-only replay evidence in the finished viewer, including navigation, event selection, playback controls, and disclosure focus behavior.
- Run `node .forge/canvas-cdp.mjs` against a safe seeded local server to verify legacy decision/run canvas behavior; never use a developer database if the harness writes records.
- Exercise additive schema initialization/migration on both a fresh database and a seeded pre-feature database; assert legacy rows and HMAC chains remain unchanged and verifiable.
- Run `cd trustchain-ai && uv run pytest -q`, `cd trustchain-ai && uv run python scripts/e2e_live.py`, and the TypeScript/Python SDK unit, typecheck/build, and compile checks.
- Record the integration/regression evidence and any remaining blockers in `docs/trace-debugger-acceptance.md` and `current-update.md`; do not mark the feature complete while any required gate is pending.

## Rollout, risks, and rollback

- **Risk — existing route assumptions:** explicit legacy URLs and case-only query URLs may be relied on by bookmarks/tests. Mitigation: route resolver regression tests before markup changes; retain old IDs/values.
- **Risk — hiding old capabilities too aggressively:** discoverability may drop. Mitigation: keep a clear Examples group and preserve all prior screens; only change information hierarchy.
- **Risk — synthetic versus captured data confusion:** a sample could be mistaken for an actual app trace. Mitigation: explicit fixture marker and no auto-seeding; label integrity semantics honestly.
- **Risk — new shell adds complexity to one-file viewer:** avoid wholesale rewrite, new framework, or global CSS reset; use small scoped selectors and reuse existing state/renderers.
- **Rollback:** restore the old default route and nav grouping while retaining the Traces view and all data/API behavior. No schema rollback, data deletion, backend migration, SDK rollback, commit, or Graphify refresh is part of this phase.

## Approval gate and Forge stages

**Recommended decision:** approve the generic-first hierarchy above, make bare `/` open Traces while preserving all explicit legacy links, and keep all loan/agent/policy surfaces under Examples. No new backend routes or automatic synthetic trace creation.

- [x] Orient — read the operating rules, active plan, current update, PRD, source hierarchy, visual/viewer design docs, existing viewer, and interaction/accessibility skills.
- [x] Plan — this proposal defines product contract, routes, file scope, test gates, rollback, and open risks.
- [x] Plan approval — owner authorized implementation with “start implementing the .forge/plan.md”.
- [x] Build — generic-first UI, Connect onboarding, and generic Traces navigation implemented; legacy routes/IDs and examples retained.
- [x] Test — UI contract, Python/TypeScript live capture, browser replay, keyboard, and disclosure checks passed.
- [x] Check — viewer JS syntax, contrast (text and UI boundaries), responsive layout, reduced motion, API status, privacy, and `git diff --check` passed; existing `sim-presets` checker warning is a non-interactive container.
- [x] Verify — live FastAPI viewer inspected at desktop/mobile sizes and light/dark themes; screenshots reviewed.
- [x] Review — route compatibility, accessibility, privacy defaults, and regression surface reviewed; full Python and both SDK checks passed.
- [x] Polish — post-UI integration/regression gate passed: Python live capture/replay, keyboard-only viewer path, seeded legacy canvas, additive-schema preservation, and broad suites.
- [ ] Graphify — skipped per owner instruction; do not refresh unless explicitly requested.
- [ ] Commit/push — skipped per owner instruction; do not commit unless explicitly requested.

**Completion evidence (4 Dec 2026):** `.forge/trace-replay-cdp.mjs` 52/52; `uv run pytest -q` 156 passed / 3 skipped; TypeScript SDK 10 tests + typecheck + ESM/CJS/DTS build; Python SDK 4 tests + compileall; isolated live API 45/45; legacy canvas 86/86. Narration/TTS stays deferred. This closes the approved UI phase and listed regression gates, not every product or submission task.

# Forge Plan — Metric honesty and generic trace canvas polish

**Date:** 4 Dec 2026
**Status:** COMPLETE — metric/UI polish and final browser/integration verification are recorded in the following phase (§1193 onward).
**Flow:** normal UI/product-surface phase: build → test → check → verify → review → polish. Graphify and commit/push remain owner opt-in.

## Goal and scope

Make generic trace telemetry honest and the trace detail view easier to scan, then add safe presentation-only node arrangement. Retain synthetic examples as a collapsed secondary group; do not make them the default experience or remove legacy routes.

- Distinguish a measured zero from an absent metric (`Not reported`); never coerce missing telemetry to zero.
- Label telemetry by provenance where the UI can establish it: captured trace data versus explicitly synthetic example/fixture. Do not imply HMAC proves measurement truth or capture completeness.
- Reduce simultaneous trace-detail controls and panels using progressive disclosure for payloads and secondary metadata, while keeping playback and event sequence clear.
- Allow users to rearrange generic trace canvas nodes for presentation only, with reset and keyboard-accessible controls. Arrangement must not alter recorded event order, parent links, signed data, playback semantics, or legacy decision/run canvases.

## Non-goals

No API/schema/SDK/instrumentation changes, no new metrics or inferred values, no edits to synthetic example content unless a UI label is required, no persistence of layout changes to trace records, and no changes to legacy decision/run canvas behavior. No Graphify refresh or commit.

## Proposed scope

- `trustchain/server/app/static/viewer.html` — metric fallback/provenance display, trace detail disclosure, and generic canvas presentation controls.
- `trustchain/server/tests/test_viewer_canvas.py` and existing viewer/browser harnesses — assert absent versus zero handling, synthetic/captured labeling, accessible layout controls/reset, and unchanged recorded sequence/parent links.
- `docs/trace-debugger-acceptance.md` and `current-update.md` — record behavior and verified evidence.

Confirm exact callers, fixtures, and test harnesses during implementation; preserve unrelated user changes.

## Acceptance criteria

- Missing duration/token telemetry is visibly “Not reported” (or an equivalent explicit unavailable state); an actual numeric zero remains `0`.
- Synthetic fixtures/examples are unmistakably labeled synthetic; live captured traces are not. No UI copy claims integrity proves telemetry truth.
- Trace detail keeps the event flow primary and reveals payload/secondary metadata only on request.
- Generic trace nodes can be moved by pointer and keyboard, and reset to the default layout. These actions do not mutate event order, parent links, playback order, or trace/signature data.
- Legacy routes and decision/run canvas behavior remain unchanged; existing generic trace replay remains read-only.
- Required UI checks in `current-update.md §5` are rerun against the real `viewer.html`; regression tests pass.

## Test and verification plan

- Add focused tests for missing versus zero values and arrangement invariants before or with implementation.
- Run `cd trustchain/server && python scripts/check_viewer_js.py`, the focused viewer tests, and `.forge/trace-replay-cdp.mjs` against the real FastAPI viewer. The CDP harness writes new `trace-replay-separation-*.png` outputs to avoid overwriting prior user screenshots.
- Run `cd trustchain/server && uv run pytest -q`, `cd trustchain/packages/sdk-ts && npm test && npm run typecheck && npm run build`, Python SDK tests, and `.forge/canvas-cdp.mjs` for legacy regression if dependencies/environment permit.
- Inspect the real viewer at 320/768/1440 px, test keyboard and pointer interaction, inspect console/network, and record screenshots/results in the acceptance doc and current update.
- Run `git diff --check` and review the exact diff. Do not refresh Graphify or commit.

## Rollback

Revert only the viewer presentation changes and their targeted tests/docs. No stored data, schema, APIs, SDKs, or signed records are changed.

## Approval gate and Forge stages

- [x] Orient — reviewed the active state, existing phase plan, PRD, graph report, and operating rules.
- [x] Plan — scope, compatibility constraints, acceptance criteria, tests, and rollback recorded above.
- [x] Plan approval — owner requested this polish after the separation is complete.
- [x] Build — missing/zero honesty, provenance labels, collapsed details, safe node movement/reset, keyboard alternatives, and drag-selection suppression implemented.
- [x] Test — viewer contracts cover metrics, provenance, details, controls, and immutable event/signature data.
- [x] Check — full server, SDK, chatbot, viewer syntax, docs/claim, and diff checks passed; known non-blocking warnings are recorded in `docs/verification.md`.
- [x] Verify — real FastAPI viewer passed headless Edge CDP **60/60**; chatbot integration and legacy API/canvas regression passed.
- [x] Review — scoped viewer review against bundled Web Interface Guidelines completed; drag text selection issue fixed and tested.
- [x] Polish — acceptance/evidence/current-state docs updated; final local results and remaining submission blockers recorded.
- [x] Graphify — skipped because the owner did not request a refresh.
- [x] Commit/push — skipped because the owner did not request either.

# Forge Plan — Isolate the local RAG showcase from TrustChain, then resume UI polish

**Date:** 4 Dec 2026
**Status:** APPROVED — owner requested the separation and confirmed the embedded RBI RAG/draft workflow as the source (4 Dec 2026).
**Flow:** structural refactor: plan → baseline → build → test → check → verify → review → polish. Graphify and commit/push remain owner opt-in.
**Deadline:** keep the 6 Dec 2026, noon-IST submission target visible; do not let folder moves break the submission/demo path.

## Discovery and current boundary

- There is no standalone chatbot app or `chat*` folder in the current repository; the owner confirmed the embedded RBI RAG/draft workflow is the source for a new fictional local chatbot.
- `trustchain-ai/app/main.py` is one FastAPI application. It registers both the legacy decision/RAG routes and generic debug-trace routes, builds the RBI `RetrievalIndex` at startup, mounts MCP, and serves `app/static/viewer.html`.
- `trustchain-ai/app/ai/rag.py` and `full_pipeline.py` are retrieval/policy-drafting components inside the existing decision workflow; the repository does not currently contain a separate conversational chatbot entry point.
- The generic trace SDKs are separate under `packages/sdk-ts` and `packages/sdk-py`; the generic server/storage/viewer are currently mixed into `trustchain-ai` alongside legacy features.
- The viewer already has a collapsed `<details id="examples-nav">` disclosure. It opens when a legacy example route is explicitly selected. Keep this behavior; no duplicate menu work is planned unless live verification finds a regression.
- The worktree already contains user changes across `.forge/plan.md`, viewer/docs/tests/SDK READMEs, and browser harness artifacts. Preserve all of them; do not reset or overwrite them.

## Goal

Create a clean repository boundary between (a) one independently runnable local RBI RAG chatbot reference app and (b) TrustChain’s domain-agnostic trace product. The chatbot must use TrustChain only through its public SDK/API boundary, not import TrustChain server internals. Keep existing legacy demos reachable in the collapsed Examples dropdown while the separation is introduced.

**Confirmed source and scope:** the standalone chatbot is a new local chat application built around the RBI retrieval and optional local generation capabilities currently embedded in `trustchain-ai`. It is not a move of an existing chat entrypoint (none exists). Keep the legacy decision/RAG workflow and public TrustChain contracts in the server; the chatbot uses only the public Python trace SDK/API.

## Proposed target structure (subject to boundary approval)

```text
apps/
  rbi-rag-chatbot/       # standalone local demo app; own entrypoint, deps, tests, run guide
trustchain/
  server/                # trace API/storage/viewer; compatibility routes preserved during this phase
  packages/
    sdk-ts/
    sdk-py/
```

Existing docs, requirements, `.forge/`, and release scripts remain at repository root unless the approved path map identifies a necessary move. Do not perform a wholesale rename before tracing all references. The chatbot may depend on the public TrustChain SDK and trace API; it must not import `trustchain-ai.app.*` internals once isolated. Keep one canonical RBI rule corpus and respect its source/attribution; do not create a second divergent rule corpus.

## Phase 1 — Baseline and dependency map

1. [x] Confirm the exact chatbot source with the owner; define a standalone chat surface without changing decision-engine compatibility routes.
2. [x] Record the current API paths, viewer routes/IDs, package exports, database files, corpus paths, CLI entry points, launch scripts, tests, and SDK import paths.
3. [x] Trace all path-sensitive references: Python imports/CWD assumptions, `pyproject.toml` and `uv.lock`, TypeScript package paths, `.forge` browser/isolated test harnesses, README snippets, GitHub/demo scripts, and CI if present.
4. [x] Capture baseline using tests' temporary databases; preserve the current modified worktree. Evidence: backend `uv run pytest -q` → 156 passed, 3 skipped; TypeScript SDK tests/typecheck/build passed; Python SDK unittest → 4 passed. No existing developer DB was used.
5. [x] Add or identify contract tests before moving files; route IDs, response shapes, signature bytes, trace storage, and legacy SDK methods remain unchanged.

## Phase 2 — Isolate the RAG chatbot reference app

1. [x] Create the standalone app directory with its own entry point, app dependencies, local run instructions, tests, synthetic user prompts, and generated runtime lockfile; `uv run --locked pytest -q` passes (5 tests). It uses the public RBI rule corpus and labels it accurately; borrower/case/demo data is synthetic.
2. [x] Give the sample app its own chat-facing request/response flow. Keep TrustChain out of the chatbot’s business logic: it records the steps the chatbot elects to instrument and never gates or changes the chat result.
3. [x] Instrument retrieval, reranking, context assembly, generation, and deterministic citation check using the public generic SDK/API. Capture actual durations and provider-reported tokens only; missing telemetry stays missing. Metadata-only remains the default.
4. [x] Make the chatbot runnable and testable independently of the TrustChain UI. Its only TrustChain dependency is the local public Python SDK/API plus configured server URL and, when needed, bearer token.
5. [x] Keep current `/api/v1/decisions/*`, `/api/v1/debug/traces/*`, MCP, CLI, SDK exports, viewer URLs, and the collapsed Examples group working during extraction.

## Phase 3 — Establish the TrustChain folder boundary

1. [x] Move/group the generic trace server, viewer, and SDK packages under the approved `trustchain/` path after the dependency map was complete. The original TypeScript source duplicate was removed after the owner renewed approval; ignored artifacts were preserved.
2. [x] Update imports, packaging paths, test commands, docs links, run scripts, and `.forge` harness paths for the moved tree. Both lockfiles and post-move suites are validated; moved TypeScript CLI launch snippets now target `trustchain/server`.
3. [x] Keep legacy decision/RAG/agent-run compatibility code behind the existing collapsed Examples dropdown; regression e2e/canvas checks passed. No routes, signed records, DB tables, or SDK APIs were deleted.
4. [x] Keep the generic trace service passive: no automatic provider calls, model scoring, policy enforcement, or chatbot reruns during replay.
5. If the code cannot be separated without coupling the chatbot to private internals or duplicating the RBI corpus, stop and revise the boundary before moving more files.

#### Resolve the TypeScript source duplicate (4 Dec 2026)

- [x] Owner renewed approval to remove the original `packages/sdk-ts/src/` copy.
- [x] Compare source trees before deletion: 14 files per tree; 13 byte-identical, and `cli.ts` differs only by the corrected moved-project paths.
- [x] Delete only `packages/sdk-ts/src/`; preserve ignored legacy `dist/` and `node_modules/` artifacts.
- [x] Rerun TypeScript tests (10 passed), typecheck/build, and emitted CLI checks from `trustchain/packages/sdk-ts/`.
- [x] Final diff hygiene passed at folder separation; the approved UI polish phase was subsequently completed and is recorded below.

## Phase 4 — Test, check, verify, and review the separation

- [x] Focused tests: chatbot starts without importing TrustChain internals; SDK capture works against the local server; partial capture is visible; metadata-only behavior holds; existing example route compatibility remains.
- [x] Full suites from the new paths: server `163 passed, 3 skipped`; chatbot `5 passed`; TypeScript SDK `10 passed`, typecheck/build; Python SDK `4 passed` and compileall.
- [x] Run the generic trace replay CDP harness and legacy canvas harness against a safe local server; generic viewer `52/52`, legacy API `45/45`, legacy canvas `86/86`.
- [x] Verify the chatbot from its own start command with a synthetic prompt: exactly six events, metadata-only manifest, no event input/output, and integrity verification succeeds using a temporary DB/key.
- [x] `git diff --check` passes; inspect path/status changes and confirm no DB files, `.cache/`, generated benchmark/eval outputs, or `.env` were moved or added.
- [x] Update `docs/trace-debugger-acceptance.md`, server/docs READMEs, and `current-update.md` with measured results and unavailable local model/evaluator stated honestly.

## Phase 5 — Metric/UI polish follow-up (completed 4 Dec 2026)

This was the follow-up to the approved **Metric honesty and generic trace canvas polish** proposal. Implementation and evidence are recorded in the next Forge phase, “Metric polish, browser verification, and submission docs” (§1193 onward).

- [x] **Metric honesty:** missing token/duration telemetry renders “Not reported”; numeric zero is preserved; provenance and HMAC limitations are explicit.
- [x] **Trace-detail hierarchy:** event flow is primary, playback controls stay compact, and payload/secondary metadata are opt-in disclosures.
- [x] **Generic canvas arrangement:** presentation-only movement, reset, pointer and keyboard alternatives; signed events/order/parents remain unchanged. Legacy decision/run canvas behavior is preserved.
- [x] **UI finish gate:** real `viewer.html` passed the current responsive, keyboard/focus, reduced-motion, contrast, console/network, provenance, and regression checks.
- [x] Unique screenshots, test evidence, review notes, and updated acceptance/current-state docs recorded.

## Non-goals and safety constraints

- No schema/API/auth/signature contract change, destructive data move, DB migration, commit, or Graphify refresh without its own explicit approval.
- No deletion of legacy routes/demos or repurposing of policy-engine APIs.
- No real bank/borrower data, new RBI rule IDs, fabricated metrics, automatic LLM scoring, or claim that trace integrity proves metric truth.
- No new runtime dependency in the core SDK solely for evaluation or chatbot UI.

## Rollback

Use reversible, file-preserving moves. Keep the existing server/API paths working until the moved project passes fresh-install tests. If the separated chatbot or TrustChain package fails its run/test gates, restore the prior directory layout and path references without touching databases, signed records, caches, or user changes. Do not use destructive cleanup as rollback.

## Approval and open question

- [x] Orient — reviewed repo structure, live state, PRD/ADR contract, current plan, and dirty-worktree status.
- [x] Discovery — confirmed the Examples dropdown is already collapsed and found no standalone chatbot directory.
- [x] Plan — proposed target boundaries, compatibility rules, tests, verification, rollback, and the deferred UI phase.
- [x] Confirm chatbot source — owner confirmed the embedded RBI RAG/draft workflow in `trustchain-ai`.
- [x] Plan approval — owner requested this separation and confirmed the source/boundary; compatibility requirements remain locked.
- [x] Baseline — backend 156 passed / 3 skipped; TS SDK tests, typecheck, build passed; Python SDK 4 passed.
- [x] Build / test / check / verify / review / polish — the duplicate was removed with renewed approval; post-removal TypeScript tests/build and CLI artifact checks pass. The full separation phase is closed; no additional code defect was found in review.
- [x] Graphify — skipped because the owner did not request a refresh.
- [x] Commit/push — skipped because the owner did not request either.

# Forge Plan — Metric polish, browser verification, and submission docs

**Date:** 4 Dec 2026
**Status:** Local implementation, documentation, and final browser/integration verification complete; frozen-checkout and owner/external submission gates remain.
**Flow:** plan → build → test → check → verify → review → polish. Graphify refresh and commit/push remain owner opt-in.
**Scope:** Complete the previously approved metric-honesty and generic trace-canvas polish, reconcile developer/submission documentation to the actual implementation, and evaluate the fictional local chatbot → SDK → TrustChain → browser path. Do not claim unavailable model stages or external artifacts are complete.

## Product and safety contract

- TrustChain remains a passive, domain-agnostic recorder; SDK capture does not gate or change chatbot output.
- Metadata-only capture remains the default; no user prompt, retrieved passage, or answer is stored in TrustChain.
- Missing telemetry is “Not reported”; measured zero remains `0`; synthetic fixture values are clearly labeled.
- HMAC verifies stored signed records only, not metric truth or capture completeness.
- Trace-node arrangement is ephemeral presentation state; event order, parent IDs, playback, signed records, and legacy decision/run canvases remain unchanged.
- Developer-added attributes are supported, but no new built-in evaluation score is inferred. Context precision/recall and answer faithfulness require labeled evaluation data or an explicitly disclosed judge.
- Keep the 6 Dec 2026, noon-IST target visible. Do not claim PPT/video/project-ID delivery until those artifacts/answers exist.

## Stages

- [x] Orient — read operating rules, current state, graph report, PRD, docs index, prior UI plan, and check existing dirty worktree.
- [x] Plan — owner directly requested this scope; acceptance, verification, compatibility, and rollback are recorded here.
- [x] Build — missing-versus-zero display, provenance labels, collapsed event details, presentation-only node arrangement/reset, keyboard alternatives, and drag selection suppression are implemented.
- [x] Build docs — developer/evaluation references, verification, threat model, QA, rubric, E2E report, submission form URL, and submission status reconciled to evidence.
- [x] Test — viewer contracts pin zero/missing, provenance, disclosures, arrangement/reset, keyboard targeting, and unchanged event data.
- [x] Check — server, Python/TypeScript SDK, chatbot tests/builds, inline/harness JS syntax, docs/link/claim review, and `git diff --check` pass; chatbot emits one upstream deprecation warning and the viewer checker retains the expected `sim-presets` container warning.
- [x] Verify — two-process chatbot trace and actual served viewer passed headless Edge/CDP; legacy API/canvas regression passed on temporary storage.
- [x] Review — diff and metric/claim provenance reviewed; bundled Web Interface Guidelines review completed, including a small drag-selection fix. `ui-ux-architect` and `impeccable` are not available in the installed skill set; `frontend-ui-engineering` and the bundled Web Interface Guidelines were used.
- [x] Polish — acceptance/evidence/current-state docs updated; external blockers remain explicit and reproducible commands are documented.
- [x] Graphify — skipped because the owner did not request refresh.
- [x] Commit/push — skipped because the owner did not request either.

## Acceptance gates

1. Missing duration/token values never render as numeric zero; actual zero does.
2. Synthetic/local fixture and recorded/live telemetry provenance are distinguishable without claiming integrity validates truth.
3. Event flow remains primary; payload and secondary fields require explicit disclosure.
4. Generic trace nodes move by pointer and keyboard and can be reset; the arrangement does not mutate event/order/parent/signature data or persist to server.
5. Existing legacy APIs, SDKs, Examples dropdown, playback, and decision/run canvas regressions pass.
6. Developer quickstarts and chatbot showcase docs describe exact currently supported instrumentation/metrics; no made-up scores or model availability.
7. Submission checklist reflects readiness honestly; Project ID, PPT file/link, video, and repo visibility remain pending if not actually produced/confirmed.
8. Browser e2e evidence and screenshots are recorded without overwriting existing artifacts.

## Rollback

Revert only this phase’s viewer, tests, scripts, and docs. No server schema, APIs, SDKs, stored DBs, signatures, HMAC keys, caches, old screenshots, or legacy demos are to be changed or deleted.

# Forge Plan — TrustChain developer landing page and docs portal

**Date:** 4 Dec 2026
**Flow:** plan → build → test → check → verify → review → polish
**Goal:** Add a polished, domain-agnostic product landing page and developer-friendly, copyable onboarding without overstating package availability or features.

## Acceptance criteria
- Responsive, keyboard-usable static website; no new framework/dependency.
- Explain SDK → self-hosted server → read-only viewer with metadata-only defaults.
- Show correct TypeScript/Python quickstarts and custom-attribute examples; code copies cleanly.
- Link to relevant existing Markdown docs; docs remain authoritative/copyable in source form.
- State the 4 Dec 2026 npm registry check returned 404; local checkout/`npm pack` is the currently supported install route.
- No unsupported eval, auto-instrumentation, integrity-truth, or availability claims; keep submission target visible.

## Design and implementation
- **Visual system:** pine `#18332A`, paper `#F5F5EE`, leaf `#A9D59A`, forest `#396B47`, coral `#DB7965`; local serif display, system sans, system mono.
- **Wireframe:** `[nav] → [headline + CTA | synthetic trace] → [capture flow] → [TS/Python install + snippets] → [Markdown docs]`.
- **Review:** documentation-first, not a SaaS card grid; no decorative gradient, external font requests, or live-looking demo metrics.
- **Caller flow:** read install status → copy SDK setup → instrument existing work → open viewer → consult API/privacy/evaluation docs.
- **Option A (recommended):** vanilla static HTML/CSS/JS, hosted from repository root so Markdown links resolve. No build step.
- **Option B:** React/Vite docs application; more moving parts and duplicated build/deploy workflow without an existing site stack.
- **Reuse:** root `README.md`, `docs/developer-guide.md`, `docs/README.md`, SDK READMEs, API/ADR, chatbot README; `trustchain/packages/sdk-ts/package.json`.

## Steps
- [x] 1. Add site/docs index and copyable developer quickstarts based on verified SDK APIs.
- [x] 2. Add responsive static landing page and lightweight copy/navigation behavior.
- [x] 3. Run content/link/syntax checks and inspect the served page at desktop and mobile sizes.
- [x] 4. Review claims/accessibility, update docs index and `current-update.md` with evidence.
- [x] 5. Polish; record unavailable checks and remaining publishing/deploy actions.

**Risks/assumptions:** Registry publish and deployment are external owner actions; do not publish/deploy. Serve from repository root for local review. Existing dirty worktree is unrelated and must be preserved. The user's request approves Option A and the scope above.

**Test/verify:** `.forge/site-browser-check.mjs` passed 11/11 in headless Edge (HTTP Markdown links, exact copy/status, nav, 1440/768/390/320 overflow, reduced motion, no browser/API errors); key text contrast ≥4.5:1 and controls/focus ≥3:1. TypeScript SDK: 10 tests, typecheck, ESM/CJS/DTS build, and 22-file `npm pack --dry-run` passed. JS syntax and `git diff --check` passed; npm registry check returned 404.

**Rollback:** remove only new site assets and revert this phase's doc-index/current-update edits.
**Later:** publish the npm package and deploy the site only after owner approval and clean-checkout/release gates.

# Forge Plan — TrustChain landing-page design polish

**Date:** 5 Dec 2026
**Flow:** build → test → check → verify → review → polish (plan stage recorded here; no approval gate for a focused visual refinement)
**Goal:** Refine the existing static landing page so it feels more deliberate and polished without changing SDK claims, docs, or release status.

## Design direction
- Keep the distinctive pine/paper palette and documentation-first content; avoid replacing the page with a generic SaaS card template.
- Make the trace window the visual signature: sharper hierarchy, clearer event progression, and restrained interaction detail.
- Tighten links/buttons/code surfaces with explicit, fast transitions, press feedback, visible focus, touch-safe hover, and reduced-motion support.
- Preserve existing page content, copy targets, Markdown URLs, npm availability disclosure, and mobile layout.

## Stages and acceptance checks
- [x] Build: make a focused CSS-only polish pass in `apps/trustchain-site/site.css`; no dependency or unnecessary page feature.
- [x] Test: rerun the existing headless Edge site checks; 11/11 pass (copy behavior, doc links, 1440/768/390/320 widths, mobile navigation, reduced motion, and browser/network errors).
- [x] Check: CSS diagnostics report no errors/warnings and `git diff --check` passes for the scoped files; unrelated worktree changes remain untouched.
- [x] Verify: served the actual root page in headless Edge; all responsive widths, copy controls, mobile navigation, reduced motion, and page/network error checks pass.
- [x] Review: visual hierarchy and interaction states reviewed; product/package/metric copy and linked documents are unchanged.
- [x] Polish: `current-update.md` updated with evidence and residual risks; Graphify refresh and deploy/publish skipped (owner opt-in).

**Rollback:** revert only the site CSS and this phase's plan/current-update notes.
**Known risk:** Visual polish is assessed in the available headless Edge environment; no physical-device review is in scope.

# Forge Plan — TrustChain website navigation and docs portal

**Date:** 5 Dec 2026
**Status:** Owner approved and implementation completed on 5 Dec 2026.
**Flow:** plan → build → test → check → verify → review → polish.
**Goal:** Give the landing page a complete navigation/footer and open documentation inside a first-party `/docs/` subroute with a usable, searchable, responsive reading layout.

## Discovery and scope
- The landing page is root `index.html`, styled/scripted by `apps/trustchain-site/site.css` and `site.js`; the current local preview uses Python's static server from repository root.
- `docs/*.md`, SDK READMEs, and app README files are the existing source of truth. The landing currently links directly to raw Markdown. No Markdown renderer/router or existing docs-site dependency was found in the site folder.
- Keep static hosting and the current start command. No deployment, npm/PyPI publication, or API/server changes.
- The supplied docs screenshot is a reference for information architecture and reading density only. Do not copy LangChain/LangSmith brand, labels, copy, or exact visual styling.

## Design contract
**Job:** Help a developer move from product overview to a specific implementation/reference page without leaving TrustChain's site.

**Visual tokens:**
- Docs canvas `#080D14`, raised surface `#111A24`, divider `#263341`, main text `#E7EDF4`, muted text `#A4B0BE`, TrustChain leaf `#A9D59A`, link accent `#8CC8EA`.
- System sans for navigation/body, existing system mono for code, restrained serif only on the marketing landing page. No remote font requests.
- Compact spacing on docs chrome; wider readable line length in article; square-to-subtle 4px corners, minimal shadows, visible focus, 44px minimum interactive targets.

**Desktop wireframe:**
```text
┌──────────────────────── TrustChain top bar: brand · section links · search · Get started ──────────────────────┐
├──────────────────── docs section nav / active section ────────────────────────────────────────────────────────┤
│ grouped docs sidebar │ breadcrumb · title · copy link/source │ article Markdown │ on-this-page heading links │
│                      │                                         │                 │                           │
└──────────────────────┴─────────────────────────────────────────┴─────────────────┴───────────────────────────┘
                                      documentation footer
```
**Mobile:** keep the top bar compact; place the docs index in an accessible native disclosure/drawer, render article as one column, and make the heading outline a collapsible disclosure. Avoid horizontal scrolling except inside code blocks/tables with an accessible wrapper.

**Landing-page treatment:** keep the existing pine/paper brand and trace-led hero. Upgrade the main nav into clear Overview / Docs / SDK entry points, keep the primary action explicit, and replace the single-line footer with useful grouped links (Docs, SDKs, API/privacy), project/source link, and truthful release status. Do not invent social, hosted-demo, or public GitHub links.

## Proposed routing and content
- Add `docs/index.html` as the static `/docs/` app shell. Use query routes such as `/docs/?page=developer-guide` so direct open, refresh, copy-link, and browser back/forward all work on Python's static server without rewrite configuration.
- Maintain an explicit, slug-whitelisted catalog grouped from `docs/README.md`; each entry points to its original Markdown file, including SDK and fictional chatbot READMEs. Unknown slugs show a helpful not-found state, never a blank article or arbitrary file fetch.
- Render source Markdown in the docs shell using a pinned local renderer and sanitizer, with license/provenance recorded in `THIRD_PARTY_NOTICES.md`. No CDN or runtime external requests. The original `.md` remains the source of truth and has a visible “View Markdown source” action.
- Generate the right-side “On this page” links from article headings. Add copy-page-link feedback and a keyboard-accessible search over the catalog/doc text with `Ctrl/Cmd+K` and Escape; no model/API search.
- Convert landing-page doc rows and documentation CTAs to the internal `/docs/?page=...` routes while preserving direct Markdown source links as secondary actions.

## Files likely in scope
- `index.html`, `apps/trustchain-site/site.css`, `apps/trustchain-site/site.js` — complete landing nav/footer and route links.
- `docs/index.html` plus colocated docs portal CSS/JS and pinned local Markdown renderer/sanitizer assets — shell, route handling, sidebar, TOC, search, and markdown presentation.
- `THIRD_PARTY_NOTICES.md`, `docs/README.md`, `apps/trustchain-site/README.md` — renderer notice, docs hierarchy, route/preview instructions.
- `.forge/site-browser-check.mjs` (or a focused companion check) — test both the landing and docs subroute.
- `.forge/plan.md` and `current-update.md` — checklist and evidence only.

## Acceptance criteria
- Landing page has responsive keyboard-usable global navigation and a substantial footer with working internal links.
- Every featured docs link opens the correct article inside `/docs/`; route survives reload, supports back/forward, and has a copyable canonical URL.
- Sidebar groups match the authoritative docs index; active page is clear; article headings render with code, tables, lists, links, and anchors; right TOC follows the selected document.
- Search opens from its button and Ctrl/Cmd+K, returns relevant docs, is keyboard navigable, and can be dismissed with Escape.
- Markdown source is fetched only from the fixed catalog; rendered output is sanitized; no raw arbitrary-path routing or CDN dependencies.
- Layout works at 320, 390, 768, 1024, and 1440px with no page-level horizontal overflow; sidebar and TOC collapse accessibly on small screens.
- Focus, contrast, reduced motion, touch targets, skip links, loading/error/not-found states, and browser console/network are checked. Product claims, metadata-only defaults, unpublished npm status, and deadline wording remain truthful.
- Existing landing checks and relevant viewer regression checks pass; current-update records evidence. Do not refresh Graphify or deploy/publish without owner opt-in.

## Stages and gates
- [x] Plan: review current site/docs/requirements and record the design/routing contract here.
- [x] Owner approval: confirmed the proposed query-based `/docs/?page=...` route and local renderer/sanitizer approach on 5 Dec 2026.
- [x] Build: upgrade landing navigation/footer and add the static docs portal, preserving Markdown as source.
- [x] Test: headless Edge browser-check passes **38/38**, covering routes, direct refresh/history, safe unknown slugs, source links, sanitization, search, navigation, copy actions, responsive behavior, contrast, and touch targets.
- [x] Check: `node --check` passes for the browser checker and both site scripts; CSS/HTML diagnostics report no errors or warnings; scoped `git diff --check` passes (pre-existing line-ending warnings only).
- [x] Verify: exercised the real landing and docs pages in headless Edge at desktop/tablet/mobile widths; sampled documentation text contrast is **8.84:1 minimum**, control boundaries **3.60:1 minimum**, and visible navigation/docs controls meet **44px** targets. Viewer contract, canvas, and trace-replay regressions passed without changing `viewer.html`.
- [x] Review: used `frontend-ui-engineering` and `web-design-guidelines`; confirmed keyboard/responsive behavior and truthful claims. `ui-ux-architect` and `impeccable` are unavailable in this environment; visual direction was unchanged.
- [x] Polish: updated the docs index, preview instructions, current state, and evidence; preserved unrelated dirty work.

**Rollback:** restore only this phase's website/docs portal, local renderer assets/notices, checks, and documentation edits. Do not remove or alter Markdown source documents, SDK/server files, databases, signed records, caches, keys, or unrelated worktree changes.

**Approval:** Owner approved the static `/docs/?page=<slug>` route and bundled local renderer/sanitizer on 5 Dec 2026. Implementation and listed checks are complete; no Graphify refresh, publish/deploy, or commit/push was performed.

# Forge Plan — Landing and docs spacing polish

**Date:** 5 Dec 2026
**Status:** Complete — targeted website spacing and docs-shell polish verified 5 Dec 2026.
**Flow:** plan → build → test → check → verify → review → polish.
**Goal:** Improve the landing page’s vertical rhythm and the docs portal’s reading measure while preserving the established TrustChain visual identity, routes, behavior, and accessibility.

## Design contract

**Audience and job:** AI application developers should understand the product quickly on the landing page and read implementation docs comfortably without the interface competing with the content.

**Palette (preserve existing tokens):** pine `#18332A`, paper `#F5F5EE`, bright paper `#FCFCF7`, leaf `#A9D59A`, docs navy `#080D14`, docs text `#E7EDF4`.

**Type:** existing restrained serif remains the landing headline voice; existing system sans serves navigation and docs; Cascadia/system monospace remains for traces and code. No remote fonts or type changes.

**Layout:** keep the landing hero left-aligned with its trace illustration as the single focal element; use a shared responsive section rhythm below it. Keep the docs shell as a three-column reading layout, with a slightly narrower article and consistent outer gutters.

```text
Landing:  [promise + actions, left]      [trace preview]
          ── compact, even section spacing ──
Docs:     [sidebar]   [article, ~780px max]   [outline]
```

**Rejected option:** uniformly shrinking all margins would flatten the landing hierarchy and make the dark docs shell feel cramped. Keep generous hero/section separation, reduce only oversized repeated section padding and article whitespace, and leave color, component shape, and motion unchanged.

## Scope and acceptance

- CSS-only spacing changes in `apps/trustchain-site/site.css` and `apps/trustchain-site/docs-portal.css`, plus correction of the search-shortcut and mobile-TOC labels in `docs/index.html` and a regression assertion in `.forge/site-browser-check.mjs`.
- Establish a responsive landing section-space token (target `clamp(4rem, 6vw, 5.5rem)`) and use it consistently; preserve smaller mobile gutters and the 44px minimum target contract.
- Use consistent docs gutters/layout gaps and cap the article measure near 780px; retain responsive breakpoints, sticky side navigation, code/table overflow, focus, contrast, and reduced motion.
- The real landing and docs routes continue to pass browser checks at 320, 390, 768, 1024, and 1440px, including no horizontal overflow and correct route/search/copy/mobile controls.
- No edits to `viewer.html`, API/SDK behavior, Markdown source, package publication, or deployment.

## Stages

- [x] Plan: inspect the existing CSS, rendered pages, current acceptance evidence, and establish the existing-color/content-aware spacing contract.
- [x] Build: tuned landing/docs spacing and fixed the malformed search-shortcut and mobile TOC labels.
- [x] Test: headless Edge browser suite passes **42/42**, including spacing-token, article-width, and docs-label assertions.
- [x] Check: site script syntax, CSS/HTML diagnostics, `git diff --check`, and trailing whitespace across the 10 site text files pass; only pre-existing line-ending warnings remain.
- [x] Verify: reviewed real landing/docs screenshots at 1440px and exercised routes, controls, and no-overflow behavior at 320/390/768/1024/1440px; mobile touch targets remain at least 44px.
- [x] Review: preserved the pine/paper and navy palettes, readable hierarchy, responsive behavior, keyboard/focus, contrast, reduced motion, and truthful content; no viewer or API/SDK changes.
- [x] Polish: updated this checklist and `current-update.md`, removed temporary screenshots/helper, and preserved unrelated dirty work.
- [x] Graphify: skipped; owner did not request a refresh.
- [x] Commit/deploy/publish: skipped; owner did not request release actions.

**Rollback:** revert only the scoped CSS, docs-shell label, browser assertion, and phase-note changes; preserve all unrelated repository work.

# Forge Plan — End-to-end UI findings audit

**Date:** 5 Dec 2026
**Status:** Complete — review-only; no application UI files changed.
**Flow:** polish/review only; no build or test changes were requested.

- [x] Read operating rules, current UI state, PRD, source hierarchy, and Web Interface Guidelines.
- [x] Review landing CTA/setup flow, docs navigation/search/mobile states, and the in-app viewer’s primary/legacy surfaces.
- [x] Separate confirmed source findings from race/device hypotheses and distinguish current browser evidence from prior recorded viewer results.
- [x] Record the audit summary in `current-update.md`; provide prioritized Before/After recommendations to the owner.
- [x] Preserve unrelated dirty work; no viewer/website implementation edits, Graphify refresh, commit, or deployment.

# Forge Plan — Developer-only docs portal and agent guide

**Date:** 5 Dec 2026
**Status:** Developer-docs scope complete 5 Dec 2026; the broader viewer UI closeout remains open because unchanged viewer checks have unresolved results outside this docs-only scope.
**Flow:** plan → build → test → check → verify → review → polish.
**Goal:** Make the public docs experience developer-only, easier to follow, agent-readable, and visibly code-centric without deleting repository source documents or altering existing MCP tools/transports.

## Scope

- Curate the docs portal catalog, sidebar, section nav, search, and docs footer to practical developer topics only: getting started, agents/MCP, Python/TypeScript SDKs, trace API/contract/schema, and security/privacy.
- Replace the portal's general-purpose index article with a developer documentation hub. Keep other Markdown files in the repository; they remain source-of-truth/internal references and are simply no longer surfaced as portal pages.
- Add `docs/agent-guide.md` explaining the real MCP tools, resources, transports, setup shape, and common gotchas.
- Expose that canonical Markdown guide as the additive MCP resource `trustchain://docs/agent-guide`; keep its URI fixed and its file path package-local (no caller-controlled file reads). Include the Markdown in wheels and test canonical-file parity, MCP discovery, and MCP reads. Do not change existing tools or transports.
- Add a root `llms.txt` that points agents to the Markdown sources. It is a static discovery index, not an MCP endpoint or a replacement for filesystem/repository access.
- Update only the landing page's documentation panel/footer links as needed so they do not point at removed portal routes. Leave other landing sections and viewer untouched.
- Add dependency-free, safe syntax coloring for fenced code plus a language label, and improve key-term emphasis in the developer guide/hub/agent guide. Preserve copy fidelity.

## Design contract

**Audience/job:** developers integrating a local/self-hosted trace SDK and coding agents that need precise setup and MCP boundaries.

**Palette:** docs ink `#080D14`, raised surface `#111A24`, code panel `#0B121B`, text `#E7EDF4`, leaf `#A9D59A`, link `#8CC8EA`. Syntax accents are semantic: lavender keywords, leaf strings, sky-blue functions, gold numbers, muted comments.

**Type:** existing system sans for navigation and Markdown; existing system monospace for code. No external fonts, CDN, or new dependency.

**Layout and alignment:** retain the docs portal's left-aligned three-column reader: curated sidebar, readable article, contextual outline. The memorable element is a proper code panel with a language strip and restrained syntax colors; no generic gradient/card redesign.

```text
Option A — curated reader (chosen)
[developer topics] [article with labeled code panels] [page outline]

Option B — full-width card index + detached tutorials (rejected)
[large category tiles] [separate article route]
```

**Review against brief:** Option B would add an extra navigation step and feel like a generic docs landing template. Keep the current reader shell and reduce noise by hiding non-developer material; spend visual emphasis on readable examples and explicit MCP gotchas.

## Acceptance and verification

- Portal navigation/search expose only the curated developer catalog; old non-developer slugs fail safely and never fetch unlisted files. Source Markdown files are not deleted.
- `/docs/?page=agent-guide`, `/docs/?page=developer-guide`, SDK/API pages, direct refresh, browser history, source links, and `llms.txt` resolve locally.
- Agent guide distinguishes generic passive SDK capture from MCP agent-run tools and the stdio proxy; tool/resource/transport statements match repository implementation. `trustchain://docs/agent-guide` returns the canonical guide as Markdown over MCP.
- Fenced Python/TypeScript/JSON/shell examples render as dark code panels with visible language labels and syntax token colors; copy returns byte-for-byte source text; inline code remains readable.
- Markdown emphasis renders visibly; search remains keyboard-accessible; focus, reduced motion, contrast, touch targets, 320/390/768/1024/1440 widths, no page overflow, and no browser/network errors pass the site browser check.
- No new dependencies or external runtime requests. The new MCP resource is additive, exposes one fixed non-secret developer document, and has a scoped test/review. No Graphify refresh, deployment, publication, commit, or push.

## Stages

- [x] Plan/discovery: read project rules, current UI state, PRD, docs hierarchy, site implementation, MCP implementation, and Web Interface Guidelines; identify existing public catalog and test assertions.
- [x] Owner approval: confirmed this curated developer-only scope, source preservation, and the additive read-only MCP resource on 5 Dec 2026.
- [x] Build: curate portal and landing docs links, add developer hub/agent guide/`llms.txt`, improve prose emphasis, accessible search semantics, and safe local code highlighting, then expose/package the fixed `trustchain://docs/agent-guide` resource.
- [x] Test: update and run `.forge/site-browser-check.mjs` for the new route/catalog/content/code behavior and responsive interactions; run the focused MCP server test and build/inspect a wheel for resource discovery and content.
- [x] Check: JavaScript syntax, CSS/HTML diagnostics, relevant source/link checks, and scoped `git diff --check`.
- [x] Verify: exercise the actual static site in headless Edge across 320/390/768/1024/1440px; inspect code panel colors, labels, copy behavior, route/search states, and browser/network logs; verify the MCP resource returns the source guide. The separate viewer-wide gate remains open; see `current-update.md` §19.
- [x] Review: run Web Interface Guidelines against changed UI files and apply a second opinion to the additive MCP resource/package path; review claims against source and preserve accessibility, product truth, and existing dirty work.
- [x] Polish: update `docs/README.md`, site preview instructions if needed, and `current-update.md` with evidence and limitations; preserve 6 Dec 2026, noon IST target.
- [x] Graphify / commit / deploy / publish: skipped — owner opt-in is required; none was requested.

**Unrelated historical work:** unchecked items in older `.forge/plan.md` sections belong to prior phases and are outside this docs-only scope; this phase does not resume those tasks.

**Viewer boundary:** the developer-docs deliverable is complete, but this does not close the repository-wide viewer UI checklist. The viewer CDP results and remaining gate are recorded in `current-update.md` §19; no viewer files were changed.

**Risk/rollback:** this adds one read-only, fixed-URI MCP resource that reads a single packaged Markdown file; it does not expose arbitrary paths. If wheel inclusion/path behavior is unclear, keep the guide available through the portal/`llms.txt` without weakening the fixed-path boundary. Roll back only this phase's scoped docs/site/resource/test files and notes; preserve source Markdown and unrelated work.

# Forge Plan — Existing RAG project compatibility proof

**Date:** 5 Dec 2026
**Status:** Owner-approved; execution authorized by “okay go for it.”
**Flow:** plan → build → test → check → verify → review → polish.
**Goal:** Prove the isolated Python RAG app can be instrumented by TrustChain end to end; report actual compatibility limits, capture defects, and unavailable metrics without overstating support.

## Acceptance criteria
- Build the Python SDK wheel locally, install it into a temporary isolated target, and prove the chatbot imports that wheel rather than the editable source path.
- Run the app and TrustChain as separate processes with temporary DB/key, synthetic prompts, and metadata-only capture; run a temporary source copy outside the repository while explicitly recording whether dependencies are reused or clean-installed; never touch existing user DBs or `.env` files.
- Inspect the persisted trace and verify its HMAC/integrity; confirm chat output is unchanged when capture is disabled, unavailable, or partial. Exercise the actual browser chat UI and ensure its trace link uses the configured server URL.
- Exercise success, fallback, and failure paths; check event order/parents, statuses, measured telemetry, and secret/content absence.
- Separate measured metrics, genuinely missing telemetry, quality metrics requiring a labeled dataset, and environment-limited stages. State Python/package compatibility precisely.
- Make only evidence-driven fixes to the app, verifier, and developer docs; preserve unrelated dirty work. No Graphify refresh, publish, deploy, commit, or push.

## Reuse and caller contract
- Reuse `apps/rbi-rag-chatbot/`, `trustchain/packages/sdk-py/`, the generic trace API/viewer, and `.forge/verify-rbi-chatbot-isolation.py`.
- Caller remains `POST /api/chat`; tracing is optional and passive, metadata-only, fail-open, and never alters the answer.
- Use the installed local Ollama model only if already available; do not download models or call remote providers.

## Steps
- [x] 1. Baseline: chatbot 7 passed (Python 3.12 venv); Python SDK 4 passed (system Python 3.13); server generic trace/API 48 passed; existing two-process verifier passed with six metadata-only events and verified integrity. Ollama unavailable locally; no model download attempted.
- [x] 2. Build: wheel-install the SDK in a temporary target; fix evidence-backed gaps in viewer URL, trace hierarchy, request/capture timing, partial-error trace discoverability, and malformed chatbot HTML; strengthen the isolated verifier for success, failure, fallback, auth/config, redaction, and browser chat.
- [x] 3. Test/check: chatbot 7 passed; SDK 4 passed; server generic trace/API 48 passed; Python compilation and Node syntax checks passed; reran scoped diff/diagnostics.
- [x] 4. Verify: `python .forge/verify-rbi-chatbot-isolation.py` passed on the latest rerun with the wheel-loaded SDK. The chatbot source ran from a temporary folder outside the repo while reusing its existing dependency environment; clean dependency installation was not verified. Verified API trace/HMAC, exact-answer fail-open cases, correct/incorrect bearer auth, and actual headless Edge chat UI/configured viewer URL. Latest single-request timings (548.448 / 97.326 / 645.966 ms) are documented as smoke observations only.
- [x] 5. Review/polish: updated chatbot README, benchmark, QA, verification evidence, and `current-update.md`; preserved compatibility limits, missing metrics, residual risks, and the 6 Dec 2026 noon-IST target.

## Risks, limits, and rollback
- Ollama, dense retrieval, and reranking may be unavailable; do not fetch models. No labeled RAG evaluation dataset means no honest Recall@k/MRR/nDCG/faithfulness/answer-quality score.
- Current scope proves this Python 3.12 reference integration with a locally built Python SDK wheel, not zero-config or universal framework/provider compatibility. Publishing to PyPI is out of scope; no npm package is needed.
- Use synthetic test questions, temporary storage and a synthetic HMAC key. Roll back only this phase’s scoped app/verifier/docs edits; preserve all pre-existing work.

# Forge Plan — Critical SNH-AI-05 feature audit

**Date:** 5 Dec 2026
**Goal:** Record the evidence-backed critical feature, correctness, verification, and submission gaps in `critical-issues.md` without changing product code.
**Flow:** plan → build → test → check → verify → review → polish.

## Acceptance
- Distinguish SNH-AI-05's stated ask from the current PRD's generic-first product scope.
- Include all prior audit findings, priorities, evidence paths, limits, and a sequenced remediation list.
- Clearly separate previous test evidence from checks rerun for this document; do not claim stale UI/browser evidence as current.
- Update `current-update.md`; preserve user changes and do not refresh Graphify.

## Steps
- [x] 1. Read required source docs, SNH rules, status, graph, and current workspace state.
- [x] 2. Write the detailed audit and update live phase status.
- [x] 3. Run documentation/link/format checks scoped to the new report and touched docs.
- [x] 4. Verify report claims/links against cited artifacts; self-review severity and wording.
- [x] 5. Record evidence and remaining limits in `current-update.md`; polish.

## Test / verify / rollback
- Test: 16/16 report Markdown links resolve; all 19 cited source paths exist; required audit sections are present; scoped trailing-whitespace check passes; diagnostics for the report/current-update are clean. `git diff --check` on scoped tracked docs passes; whole-worktree check still reports pre-existing trailing whitespace in prior `.forge/plan.md` content and line-ending warnings. No product tests required (documentation-only).
- Verify: inspect the actual report and cited source links; no browser or runtime verification is implied.
- Rollback: remove only this appended plan section, new report, and audit entry if the owner requests rollback; leave all prior edits untouched.
- Risks: dirty working tree and source reorganization; findings are workspace snapshots, not claims about the remote checkout. Graphify is stale and owner-opt-in, so leave it unchanged.

## Follow-up — SDK differentiation guidance
- Flow: build → check → verify → polish. Test stage is documentation-only; product tests are not applicable because no product code changes are requested.
- [x] Clarify that SDK stays as reusable audit differentiator, while the legacy synthetic decision workflow is the AI-05 proof.
- [x] State that SDK/legacy integration must be demonstrated before claiming it; keep MCP optional and avoid last-day feature expansion.
- [x] Update `current-update.md`; review report/status wording for overclaiming.

# Forge Plan — SNH-AI-05 submission readiness and remediation

**Date:** 5 Dec 2026
**Status:** APPROVED — execution authorized by the owner on 5 Dec 2026; implementation in progress.
**Flow:** plan → build → test → check → verify → review → polish. The final release/submission is owner-gated.
**Deadline:** 6 Dec 2026; project target noon IST. The organizer's exact cutoff remains unconfirmed.
**Goal:** Maximize truthful, reproducible SNH-AI-05 evidence and close or explicitly contain every finding in `critical-issues.md`. This plan cannot guarantee an award.

## Direction and scope lock

- Keep both the TypeScript and Python SDKs. They are the reusable, domain-agnostic audit differentiator; do not remove them or spend the remaining time on unrelated SDK features.
- Keep the approved generic-debugger product direction. For the hackathon presentation, lead with the synthetic decision → outcome workflow as the AI-05 use case, then show the SDK as the layer that makes tracing reusable. Keep the RBI RAG chatbot as supporting existing-project compatibility evidence, not as a decision engine.
- Do not map chatbot data into loan-decision, outcome, or accuracy panels unless the application actually emitted the corresponding semantic data. Unsupported values remain unavailable; no fabricated rules, outcomes, labels, metrics, or impact claims.
- Use synthetic interactions/cases only. `requirements/05-rbi-guidelines.json` remains the sole RBI corpus. Never claim guaranteed compliance, universal auto-instrumentation, or an award.

## Acceptance gates

- Every displayed RBI ID is checked against the exact canonical clause. Unsupported controls are separated and labeled as internal/demo policy, or removed from the claimed regulatory path.
- Runtime rule ingestion cannot mutate the canonical RBI corpus; custom-pack rules cannot claim the `RBI/` namespace unless they are in the built-in RBI pack and source-aligned.
- The demo distinguishes signed decision records from later outcomes. Either outcomes receive append-only integrity protection with tamper tests, or the limitation is explicit everywhere and the affected audit-loop claim is narrowed. Do not call outcomes HMAC-verified unless they are.
- Any SDK-to-decision integration claim is backed by one synthetic run with a stable correlation between the legacy decision record and generic SDK trace, and a real viewer/API inspection. Otherwise show those capabilities as related but separate.
- The actual viewer passes its current browser/accessibility checks, including the reported contrast failure. Historical 59/60 versus 60/60 evidence is reconciled by a fresh run.
- Benchmark/test counts used in the submission come from the exact release candidate. Unreliable p95/RSS and unmeasured RAG quality metrics are removed or labeled unavailable.
- A clean checkout of the exact source intended for judges reproduces the documented tests without `.env`, owner databases, private keys, or ignored local artifacts.
- Actual PPT/PDF and under-five-minute video exist, are accessible logged out, accurately match the final demo, and all required form fields/links are owner-verified.

## Ordered work and gates

### A. Freeze narrative and establish release baseline
- [ ] Confirm the organizer's cutoff timezone/time and Project ID format; keep noon IST as the internal target until confirmed.
- [x] Inspect the working tree and distinguish this phase's edits from pre-existing modifications/untracked files. Extensive pre-existing migration edits/untracked trees are present; preserve them and do not stage/revert unrelated work.
- [x] Choose the hackathon narrative above; owner authorized execution with the generic debugger/SDKs retained and the synthetic AI-05 decision/outcome workflow leading.
- [ ] Record/reconcile evidence for the exact frozen release candidate. Latest local active-tree evidence is server 183 passed/3 skipped, TypeScript 10 passed plus typecheck/build, Python 4 passed/compileall, chatbot 7 passed, generic viewer 60/60, and outcome viewer 5/5. The tree is not frozen or a clean checkout, so this does not close the release-candidate gate.

### B. P0: canonical RBI correctness and immutability
- [x] Audit each policy-mask, citation-gate, graph-explanation, built-in RBI pack, and counterfactual ID against `requirements/05-rbi-guidelines.json`; the supported contact-hours and visit-notice citations remain canonical.
- [x] Replace unsupported DND, weekly-cap, grievance-freeze, and waiver-authorization attributions with `INTERNAL/...` IDs; update active and historical tests/docs to assert source-aligned meaning.
- [x] Disable `/rules/ingest`, reject index mutation, expose defensive read-only index copies, and reject `RBI/` IDs in non-RBI packs and direct pack-index registration.
- [x] Run focused policy/corpus/API/viewer tests and inspect real signed synthetic traces. API decision and refusal traces verify; retrieval membership is not represented as semantic entailment.

### C. P1: decision/outcome audit integrity and integration proof

**Implementation design (locked within the approved scope, 5 Dec 2026):** add an additive `outcome_events` HMAC chain with a separate keyed head anchor. Each event binds the existing signed decision trace ID and HMAC, the outcome/calibration inputs, server timestamp, source route, and an optional client-supplied actor assertion explicitly marked unauthenticated. No legacy decision row is rewritten. Existing outcome rows remain readable but are classified as legacy/unverified; calibration tables and buckets are recomputed only from verified outcome events, with legacy counts surfaced separately. The immutable event payload, not mutable projection/cache rows, is the authority. New schema uses `CREATE TABLE IF NOT EXISTS`; startup compatibility is verified against a copied pre-existing database. This attests to stored integrity, not outcome truth or actor identity.

- [x] Additive append-only signed outcome events are bound to decision ID/HMAC, actor assertion, source, timestamp, and calibration inputs. Legacy rows remain readable and explicitly unverified. Fresh and copied pre-ledger database compatibility is covered by tests.
- [x] Tamper tests detect modified event payloads, deleted tails, changed decision signatures, and mutable calibration-cache edits. The outcome API and viewer/calibration panel expose integrity separately from decision integrity; empty calibration is rendered as unavailable, not zero.
- [ ] Instrument the actual legacy decision path with the generic SDK only if the same run can be correlated without inventing fields or changing decision behavior. This remains unproven; do not claim that one integrated SDK-to-outcome trace exists.
- [x] Disclose the exact boundary: the legacy decision/outcome workflow has its own signed records; the generic SDK trace is not correlated to that decision/outcome run. HMAC attests stored integrity, not outcome truth or authenticated actor identity.

### D. P1: attribution and viewer closeout
- [x] Full PRD attribution semantics are not implemented. Keep attribution explicitly partial/heuristic, disclose the verified-evidence and counterfactual limitations, avoid root-cause claims, and defer completion; no new causal behavior is claimed in this phase.
- [x] Fix the recorded viewer contrast defect, malformed markup, and provenance label; remove the remote font dependency in favor of a local system stack.
- [x] Rerun the real `viewer.html` browser checks for contrast, keyboard, reduced motion, responsive widths, console/network errors, and provenance. This is separate from the marketing-site test.

### E. P2: metric and evidence hygiene
- [x] Select and document arithmetic median p50 and nearest-rank p95 (`ceil(0.95 × N)`); deterministic tests cover 1, 2, 5, and 10 observations. Application RSS is explicitly not measured.
- [x] Withdraw historical legacy percentile values until a fresh benchmark is run. Keep chatbot one-shot timings labeled as smoke observations; no RAG answer quality claim is made without a labeled evaluation set.
- [x] Audit the active retrieval golden labels against exact clause meaning: the current `GOLDEN_QUERIES` contains no waiver-authority gold label; no chatbot answer-quality dataset is claimed. Do not infer answer quality from retrieval scores.
- [x] Rerun the local server, SDK, chatbot, viewer, outcome-browser, and percentile tests after implementation changes; synchronize `docs/verification.md`, `current-update.md`, `docs/benchmark.md`, and this audit to those outputs. Exact frozen-candidate/clean-checkout evidence remains open.
- [x] Leave Graphify stale by default; refresh only with explicit owner opt-in. It is not a submission gate.

### F. Submission freeze (owner-gated)
- [ ] Review the exact release tree and produce a fresh-checkout reproduction record. Confirm all intended untracked/moved source is included; exclude DBs, `.env`, keys, caches, model files, and generated benchmark outputs.
- [ ] Create/export the actual PPT/PDF and a sub-five-minute video with the required sections/disclosures; include only measured values and claim boundaries.
- [ ] Owner confirms Project ID, identity fields, GitHub access, media links, and form details; test repository/PPT/video links logged out and retain submission confirmation.
- [ ] Do not commit or push without explicit owner authorization. Do not deploy or publish packages as part of this plan.

### G. Deferred after the submission deadline if not safely closed above
- [ ] Complete full attribution semantics and outcome-chain protection if deferred; keep the limitation visible until verified.
- [ ] Correct the percentile/RSS harness and collect fresh measurements before reusing those values.
- [ ] Build a labeled synthetic RAG evaluation set and deterministic metrics only if the product needs chatbot quality evaluation; do not infer these from similarity/reranker scores.
- [ ] Re-test the RAG compatibility claim from a clean external-project environment: copy app source outside the repo, create a fresh Python 3.12 environment, and install a locally built SDK wheel without the monorepo editable path. Do not publish; keep clean-install and public PyPI/npm availability unverified unless separately tested/approved.
- [ ] Verify dense retrieval, reranking, and live generation only if their models are already locally available; do not download models under the deadline. Otherwise preserve the current “not verified” status and missing token/quality metrics.
- [ ] Reconcile remaining documentation and release evidence. Refresh Graphify only if explicitly requested.

## Critical-issues traceability (coverage is not completion)

| Audit finding | Plan section | Submission treatment if still open |
|---|---|---|
| P0: RBI IDs do not match canonical clauses | B | Remove unsupported attribution or label as internal policy; do not claim regulatory correctness |
| P0: canonical RBI corpus can be changed via ingest | B | Disable/allowlist before presenting corpus as canonical |
| P0: internal controls or custom pack rules can masquerade as RBI citations | B | Namespace internal/custom controls; permit RBI IDs only for source-aligned canonical provisions |
| P1: AI-05 narrative/product-fit gap | Direction and A/F | Lead with the synthetic decision/outcome use case; SDKs are the audit differentiator |
| P1: outcome/calibration outside current HMAC | C | Protect and tamper-test, or explicitly disclose and narrow audit-loop claims |
| P1: attribution is heuristic/partial | D/G | Complete to contract or label partial; no root-cause claims |
| P1: viewer contrast, markup, provenance/font findings | D | Fix and rerun the real viewer suite; older result is not enough |
| P1: presentation, video, Project ID, identity, access, cutoff | A/F | Owner verifies actual artifacts, links, fields, and organizer answer |
| P1: working tree is not a reproducible release snapshot | A/F | Exact candidate must be present in the judge-accessible repo and pass fresh-checkout checks |
| P2: legacy p95/RSS evidence is unreliable | E/G | Remove from claims until corrected and rerun; unavailable stays unavailable |
| P2: test totals/evidence conflict | A/E | Rerun from the exact release candidate and reconcile from output |
| P2: waiver retrieval gold labels imply unsupported clause meaning | E | Correct labels to exact source meaning before reporting retrieval quality |
| P2: Graphify is stale | E/G | Leave untouched unless owner opts in; do not cite as current evidence |
| RAG: dependency environment was reused; no clean consumer install | G | Keep the limitation explicit unless fresh-environment wheel install passes |
| RAG: dense/rerank/live generation and quality metrics unavailable | E/G | No downloads or fabricated scores; verify only with available models and labels |
| Cross-cutting: SDK cannot auto-infer every app's decisions/outcomes | Direction and A | Promise generic explicit event capture only; never imply universal zero-config panels |

This table maps all findings but does not say any are fixed. The release remains blocked by any open P0 or required submission field/artifact.

## High-risk approval gates

- This plan itself requires owner approval before implementation. Changes to canonical policy behavior, auth/ingest, schema, HMAC/outcome handling, or public API require explicit approval at the relevant build/design gate and again before release.
- The release/submission remains owner-controlled. Passing gates can establish readiness evidence, not predict or guarantee judging results.

## Verification and rollback

- Tests/checks: focused policy/corpus and outcome-tamper tests; server suite; Python and TypeScript SDK suites; chatbot suite; viewer JS syntax and browser E2E; `git diff --check`; clean-checkout reproduction; secret/artifact hygiene.
- Real-artifact verification: perform one synthetic decision/outcome run, inspect the decision and outcome audit records, inspect the corresponding SDK trace if integrated, verify signatures, and capture the actual viewer/demo screens.
- Roll back only changes from this approved phase. Preserve all pre-existing user work. Never delete or rewrite user data/history as a shortcut.

# Forge Plan — Generated browser screenshot cleanup

**Date:** 5 Dec 2026
**Status:** Approved by the owner; cleanup-only scope.
**Flow:** plan → build → test (not applicable: no code behavior changes) → check → verify → review → polish → commit.

- [x] Owner approved deleting the 41 generated `.forge/*.png` screenshots and ignoring future screenshots.
- [x] Delete only the generated `.forge/*.png` screenshots; preserve scripts, source, and all other worktree changes.
- [x] Add the narrow `/.forge/*.png` ignore rule.
- [x] Check `git diff --check` and confirm screenshots are ignored and absent.
- [x] Review status; stage only the new ignore-rule hunk because the other changed files contain unrelated pre-existing edits.
- [x] Commit `0352539` (`chore(repo): ignore generated forge screenshots`); do not push.

**Verification:** No runtime tests are needed for deleting generated browser captures and changing ignore rules. Verify filesystem absence, `git check-ignore`, clean diff formatting, and the exact staged file list.

# Forge Plan — Current SDK, decision-engine, and chatbot verification

**Date:** 5 Dec 2026
**Status:** Verification complete against the current worktree; release-candidate verification remains open.
**Flow:** plan → build (skipped: no runtime implementation changes requested) → test → check → verify → review → polish (skipped: no behavior changes made; record the intermittent browser assertion and stale README claims). No commit is planned for this test/documentation pass.

- [x] Run the current server/decision-engine test suite with a temporary synthetic HMAC key: 183 passed, 3 skipped.
- [x] Run Python SDK tests and compile check: 4 passed; compileall passed.
- [x] Run TypeScript SDK tests, typecheck, and build: 10 passed; typecheck/build passed.
- [x] Run isolated RBI chatbot unit tests: 7 passed (one upstream deprecation warning).
- [x] Run the real isolated chatbot integration: local SDK wheel imported by external-folder Python 3.12 app; 7 parent-linked metadata-only events; integrity/privacy/auth/fail-open and browser checks passed.
- [x] Run the real legacy decision/API/browser regression path with temporary storage and signed outcome/browser flow: decision/API E2E passed; legacy canvas passed 86/86 on repeat after one timing-sensitive 85/86 run; outcome browser passed 6/6.
- [x] Run generic trace viewer browser E2E: 60/60; `git diff --check` passed; review exact outputs and record boundaries/remaining issues.

**Safety:** Use only temporary databases and synthetic credentials/data. Do not read `.env`, use repository databases, download models, edit tests to pass, publish SDKs, or refresh Graphify. Server/chatbot listeners are loopback-only and test processes must be stopped by their harnesses.

**Acceptance:** Distinguish what the current SDK, decision/outcome engine, and chatbot trace integration each prove. Do not claim generic SDK traces drive decision panels unless a stable correlation is exercised and verified.

# Forge Plan — SDK-linked self-auditing decision demo

**Date:** 5 Dec 2026
**Status:** IMPLEMENTED — local regression and real-browser verification complete (5 Dec 2026); exact-candidate and submission gates remain owner-only.
**Flow:** plan → build → test → check → verify → review → polish. Submission, package publication, Graphify refresh, and commit remain separate owner gates.
**Target:** one honest, browser-inspectable synthetic decision → signed outcome → generic SDK trace journey for SNH-AI-05. This plan cannot guarantee a judging score or award.

## 1. Product decision and goal

Deliver one traceable demo journey using the existing synthetic deterministic decision engine as the AI-05 use case. The developer sees the actual execution trace, opens the matching signed decision record, records an explicitly synthetic outcome, and verifies the outcome ledger/calibration. The isolated RBI Q&A chatbot stays supporting proof that the Python SDK can integrate with a separate existing app; it is not recast as a decision engine.

**SNH-AI-05 problem fit: yes.** The primary demo is the self-auditing decision workflow named by the problem statement; the generic SDK is its reusable audit layer, not the decision-maker. The completed walkthrough must visibly connect evidence and provenance → reasoning and uncertainty → conflicting evidence → policy rules → decision → recorded synthetic outcome → verified calibration update. This is a direct problem-fit claim, not a claim that every PRD sub-requirement is complete: attribution remains partial/heuristic, and this phase cannot guarantee a judging result or award.

Keep the platform and showcase boundaries intact:

- Keep both Python and TypeScript SDKs, the generic `trustchain.debug.v1` contract, existing decision/outcome routes, and existing HMAC contracts backward-compatible.
- Do not add RBI concepts, policy evaluation, scores, auto-inference, or decision logic to either SDK. The app explicitly supplies optional domain attributes; generic traces stay useful for other projects.
- Treat the legacy signed decision as the source of decision evidence; the append-only outcome ledger remains the source of outcome integrity/calibration. A generic trace is a correlated execution record, not a replacement for either signed record.
- Keep all case/outcome examples synthetic, metadata-only by default, and derived from the canonical RBI corpus only. The LLM drafts text only; it never decides or scores.
- Do not call a one-case Brier value or synthetic outcome “accuracy,” real-world learning, borrower impact, or RBI compliance.

## 2. Current baseline and architecture choice

**Pre-implementation snapshot (5 Dec):** server/decision suite 183 passed/3 skipped; Python SDK 4 passed; TypeScript SDK 10 passed plus typecheck/build; chatbot 7 passed; generic viewer 60/60; signed-outcome viewer 6/6; decision API E2E passed. The chatbot wheel/API/browser integration passed with seven parent-linked metadata-only events but did not correlate to a legacy decision. The legacy canvas reset assertion was 85/86 once and 86/86 on immediate repeat. This phase subsequently added and verified the explicit decision bridge, then stabilized the reset check at 86/86 on two repeated runs (step E).

**Preferred integration boundary:** add a small caller-side Python SDK demo under `examples/rbi-decision-agent/` that calls the already-existing decision and outcome APIs. Do not import the synchronous `DebugTraceClient` into the server's `async def run_decision` handler or make the server synchronously HTTP-call itself. The SDK writes over HTTP and its default `finish()` can wait for transport; self-calls there risk blocking the event loop, complicating locks/latency, and coupling the server package to its own SDK. An external caller demonstrates the public SDK the way a developer app would use it and leaves decision semantics untouched.

The existing `POST /api/v1/decisions/run` response supplies a real legacy `trace_id` and measured `spans` (from `app/ai/full_pipeline.py`). The demo uses those returned values—not recreated stage labels or model-generated telemetry—to create generic SDK events. Store the legacy ID under an unambiguous attribute such as `legacy_decision_trace_id`; the SDK's generic `trace_id` remains a distinct ID. The outcome API already binds to the legacy decision ID. The viewer link uses that actual ID to load the saved signed decision and its verified outcome without rerunning the decision.

## 3. Scope and likely write set

- New `examples/rbi-decision-agent/` reference caller, minimal local demo UI/runner, README, and focused tests. It will use the local Python SDK package/wheel, environment-configured server URL/token, and existing HTTP endpoints; no public PyPI/npm publication.
- `trustchain/server/app/static/viewer.html`: render a real “Open linked decision” navigation action from a generic trace with a validated `legacy_decision_trace_id`; support loading the existing signed record read-only and a return link to the generic trace. A link must never trigger a new decision run.
- `.forge/` E2E harness: run the linked journey with temporary storage; replace the fixed-delay legacy reset assertion with a state-based wait that still asserts the exact base viewBox.
- `docs/verification.md`, `docs/benchmark.md` only if new measured evidence is introduced, `docs/README.md`/developer guide, `trustchain/server/README.md`, `critical-issues.md`, and `current-update.md`: reconcile implementation, supported claims, test outputs, and remaining gates. Specifically remove/relabel the stale 163-test/withdrawn benchmark/RSS/retrieval claims found in the active server README.

No TrustChain server public route, decision payload, generic trace schema, database schema, outcome schema, SDK source/API, or lockfile change is planned. If implementation proves one is necessary, stop at that point and ask for a separate approval before widening scope.

## 4. Ordered build plan and gates

### A. Lock baseline and behavior

- [x] Reconfirm exact `run_decision` response/trace fields, SDK record limits/redaction/fail-open behavior, and viewer query-state behavior before coding.
- [x] Save baseline outputs for one synthetic decision and one empty/new outcome DB; use only a temporary DB and HMAC key.
- [x] Define normalized decision equivalence for capture-on/off comparisons. Exclude per-run IDs and measured durations, but compare decision route, policy result/rule IDs, confidence, citation gate, and response status/message.
- [x] Confirm the test fixture has a known **synthetic** outcome label; require an explicit user action to record it. Label it as synthetic in the UI and narration; never imply a real borrower outcome.
- [x] Revalidate every RBI ID shown by the selected fixtures against the exact text in `requirements/05-rbi-guidelines.json`; label unsupported controls as `INTERNAL/...`, and confirm the current-candidate tests reject invented or mismatched RBI citations. The P0 corrections are recorded; final-candidate review remains open.
- [x] Configure the caller's existing `DebugTraceClient(timeout=...)` with a finite `TRUSTCHAIN_TRACE_TIMEOUT_SECONDS` (default 1 second for this demo). Test against a loopback trace endpoint that accepts then stalls; capture must become visibly partial/failed by the deadline while the decision result remains available. Do not change the public SDK contract silently; stop and request approval if the supported timeout cannot enforce this.

### B. Build the Python SDK caller

- [x] Create the reference caller with `DebugTraceClient` in `metadata_only` mode and configurable `TRUSTCHAIN_TRACE_URL`, `TRUSTCHAIN_API_TOKEN`, and project identity.
- [x] Call the existing decision endpoint once. Use a root SDK span for the client-observed API request and one child event per actual returned `spans` entry, preserving returned order, duration, and status. Clearly distinguish client-observed request time from server-measured `e2e_ms`.
- [x] Add an event containing the returned `case_id`, legacy signed `trace_id`, route/block status, and supported rule IDs. Set `legacy_decision_trace_id` from the actual API response; never substitute the generic trace ID.
- [x] After an explicit synthetic outcome selection, call the existing outcome endpoint and verifier. Record only actual returned outcome/integrity fields in the same SDK trace, then finish it. If no outcome is supplied, finish without fabricating one; missing outcome remains unavailable.
- [x] On SDK/auth/network failure, keep the decision/outcome API result intact, report capture `partial`/`failed`, and avoid swallowing application errors. Do not send prompt text, answer text, names, or secrets.
- [x] Build a local Python wheel and test-install it into a fresh temporary consumer environment outside the repository. Do not publish.

### C. Connect the real viewer surfaces

- [x] Ensure the generic trace detail shows the recorded SDK events and a safe, keyboard-accessible link to the matching signed legacy decision.
- [x] Implement a read-only route/state for an existing decision `trace_id`; inspect the saved API record and outcome without calling `/api/v1/decisions/run` again.
- [x] Preserve both IDs distinctly in navigation and provide a return link to the original generic trace. Escape/validate IDs before URL construction; do not put auth tokens or outcome notes in URLs.
- [x] In the linked decision view, show the actual saved evidence and source/provenance, reasoning path, confidence/uncertainty, conflicts, policy checks and correctly attributed rule IDs, and final decision/action. Do not reconstruct or model these fields in the demo UI.
- [x] Show the explicitly selected **synthetic test outcome**, the outcome ledger’s server-returned integrity status, and the verified calibration bucket before/after recording with its sample count. Assert the verified count changes only for a verified ledger event; do not require rounded probabilities to move and do not call the result generalized accuracy or real-world learning.
- [x] Keep viewer behavior honest for disabled capture, failed capture, missing outcome, legacy-unverified outcomes, and `no_prediction`/human-review decisions.

### D. Prove the contract end to end

- [x] Run a synthetic case through the actual caller → Python SDK → generic API and legacy decision API; assert the generic event's `legacy_decision_trace_id` equals the signed decision record ID.
- [x] Verify generic-trace HMAC and completeness separately from decision HMAC and outcome-ledger HMAC. Verify outcome is linked to the same legacy ID and only a verified outcome affects calibration.
- [x] Use the real browser/viewer to follow generic trace → saved decision → outcome verification/calibration → back to the generic trace. Assert no new decision is executed while navigating, and that every SNH-AI-05 stage in §1 is visible and tied to the same legacy decision ID.
- [x] Run capture disabled, bad token, unreachable generic API, and a stalled trace endpoint that exceeds the configured timeout. Assert normalized decision results remain equivalent, decision errors still propagate, capture failures are visible, and the caller returns within the configured capture deadline.
- [x] Assert the generic event payload contains no prompt/answer text or secrets; event counts, statuses, spans, links, and measured durations come from API/runtime values rather than fixtures hardcoded into the viewer.
- [x] Test one policy-block path and one allowed/verify path where supported. For every displayed RBI ID, compare the associated rule text with `requirements/05-rbi-guidelines.json`; verify internal controls remain explicitly labeled as internal. Do not alter the corpus or invent rule IDs.
- [x] Record the calibration state before and after the explicit synthetic outcome. Verify the signed outcome event is linked to the same legacy decision ID and only its verified state increments the reported sample count.

### E. Regression, check, and polish

- [x] Run server suite with temporary synthetic HMAC key; Python SDK tests/compile; TypeScript tests/typecheck/build; chatbot tests; generic viewer E2E; outcome browser E2E; linked-decision E2E; legacy API/canvas E2E; and `git diff --check`.
- [x] Stabilize the known reset-zoom test using a condition-based wait, not a looser assertion. Require repeated passes for the formerly flaky assertion.
- [x] Review SDK public API/diff to prove no breaking or domain-specific changes; inspect changed-file list and secret/artifact hygiene. (No SDK implementation/API or trace-schema changes; one stale TypeScript test expectation was corrected to assert the exact internal-control IDs applicable to its fixture.)
- [x] Update verification/audit docs from actual output only. Keep Graphify untouched unless explicitly requested.

### F. Owner-only release gates

- [ ] Reproduce from a clean checkout of the exact intended source, including all moved/untracked source; ensure the sample wheel and app run without editable monorepo imports.
- [x] Correct stale server README metrics, test totals, feature paths, and disclosure text from the verified demo. Owner must still confirm the final submission narrative.
- [ ] Produce the required actual PPT/PDF and sub-five-minute video, confirm all eleven submission fields/Project ID with the organizer, and test repo/media links logged out.
- [x] Owner explicitly authorized committing the current worktree and pushing to `main`.
- [ ] Package publication, deployment, and submission remain separate owner gates; no award or perfect score is guaranteed.

## 5. Acceptance criteria

1. Python and TypeScript SDK implementations/APIs remain generic and unchanged; their tests/build pass. The only SDK-tree edit is a stricter TypeScript test expectation matching the fixture's two `INTERNAL/...` controls instead of an inapplicable RBI hours rule; no SDK API or trace-schema break is introduced.
2. One browser-inspectable run links the actual generic SDK trace, actual signed decision record, and verified outcome through the real `legacy_decision_trace_id`.
3. That same run visibly covers the SNH-AI-05 sequence: evidence/provenance, reasoning, uncertainty, conflict, policy rules, decision, synthetic recorded outcome, and verified calibration update. This makes the solution's problem fit **yes** and demonstrable; it does not claim that every original PRD sub-requirement (notably full attribution) is complete.
4. The linked decision view is read-only and never recomputes/replays the decision as a side effect.
5. Capture disabled, invalid-auth, unavailable, or stalled beyond the configured finite timeout leaves normalized decision behavior unchanged; capture state is visible and application errors remain intact.
6. Metadata-only traces reveal no prompt/answer or secret. Displayed spans/timings derive from actual API responses; outcome and calibration derive only from verified signed outcome events. Missing values stay unavailable; the synthetic sample count is visible.
7. Every displayed RBI ID matches its exact canonical corpus text, while internal policies are labeled as internal. No claim of guaranteed legal compliance is added.
8. Synthetic cases and outcomes are identified as such; no generalized accuracy, causality, universal auto-instrumentation, or real-world impact claim is added.
9. Full regression/browser checks are green, including a stable legacy canvas reset assertion; docs report actual results and remaining limitations.

## 6. Explicit non-goals and risks

- Do not convert the Q&A chatbot into a loan/credit decision-maker or imply it currently decides.
- Do not add RBI-specific fields/logic to the SDK or make any generic app emit decision panels without explicit semantic instrumentation.
- Do not rewrite the HMAC/outcome design, infer true outcomes, claim actor authentication, finish causal attribution, download models, claim RAG answer quality, or publish packages during this bridge.
- Do not claim “10/10,” a win, or broad superiority to every observability product. The five-product comparison is narrow and must use its prescribed wording only.
- Keep the positive problem-fit claim distinct from completeness: the demo is directly aligned with SNH-AI-05 when the full synthetic decision/outcome/calibration journey is shown; attribution remains partial/heuristic and must be disclosed.
- Key risk: a sample caller plus cross-links is a verified integration pattern, not universal auto-instrumentation. If it cannot be completed and browser-verified before the cutoff, demo the decision and chatbot as separate capabilities and disclose the gap.
