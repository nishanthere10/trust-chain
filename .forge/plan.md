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

- [ ] **Orient** — read `current-update.md`, `graphify-out/GRAPH_REPORT.md`, `docs/techstack.md`, `docs/schema.md`, `docs/api-design.md`, `requirements/01-prd.md` §7, §14.
- [ ] **Plan** — this section.
- [ ] **Build** — create `trustchain-ai/` repo with exact layout; write `pyproject.toml`, `app/schema.sql`, `app/db.py`, `app/main.py`, `scripts/seed.py`, `app/static/viewer.html` (minimal shell).
- [ ] **Test** — `uv sync --frozen` succeeds; `uv run uvicorn` starts; `curl /api/v1/health` returns `status: ok, db: ok, hmac_key_loaded: false`.
- [ ] **Check** — no forbidden deps in `pyproject.toml`; secret scan clean; synthetic data only.
- [ ] **Verify** — `GET /` serves HTML; `GET /api/v1/health` shows `rag_mode: "hybrid_rrf"`; DB file created with 6 tables.
- [ ] **Review** — load `code-review`; verify skeleton matches `docs/schema.md` and `docs/api-design.md`.
- [ ] **Polish** — README stub with 3-command run instructions.
- [ ] **Graph** — run `graphify update .` from `trustchain-ai/` root; confirm code nodes appear.
- [ ] **Update** — evidence row in `current-update.md §8`.

## Acceptance checks

- `trustchain-ai/pyproject.toml` exists with Python 3.12, uv, fastapi, uvicorn, fastembed, bm25s, numpy, psutil, pytest, httpx, ragas (dev).
- `trustchain-ai/app/schema.sql` creates 6 tables with exact DDL from `docs/schema.md` §3.
- `trustchain-ai/app/db.py` opens SQLite WAL, sets PRAGMAs, runs DDL, `row_factory = sqlite3.Row`.
- `trustchain-ai/app/main.py` FastAPI app with lifespan (DDL on startup), `/api/v1/health`, `/` → static `viewer.html`.
- `trustchain-ai/scripts/seed.py` creates `data/trustchain.db`, inserts 79 cases (50 base + 9 demo/fixture + 20 replay), `data_label = 'SYNTHETIC'`.
- `trustchain-ai/app/static/viewer.html` minimal shell: header with 3 demo buttons, health dot, `SYNTHETIC` badge.
- `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` starts without error.
- `curl -s http://127.0.0.1:8000/api/v1/health | jq .status` returns `"ok"`.

## Test command

```bash
cd trustchain-ai && uv sync --frozen && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 3
curl -sf http://127.0.0.1:8000/api/v1/health | jq -e '.status == "ok" and .db == "ok" and .hmac_key_loaded == false and .rag_mode == "hybrid_rrf"'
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

