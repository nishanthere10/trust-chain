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
