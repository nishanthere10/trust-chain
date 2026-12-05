# TrustChain AI — End-to-End Test Report

**Legacy run:** 3 Dec 2026 · **Legacy server:** `http://127.0.0.1:8080` (uvicorn, seeded 79-case DB, synthetic `TRUSTCHAIN_HMAC_KEY`, API token unset → loopback admin). The current generic viewer rerun is recorded in §9.
**Automated harness:** `scripts/e2e_live.py` (API-level E2E) + `scripts/check_viewer_js.py` (viewer static JS checks) + `examples/mcp-proxy/demo_proxy.py` (M3 firewall demo)

## Summary

| Scope | Checks | Passed | Failed |
|---|---|---|---|
| API-level E2E (all features) | 45 | **45** | 0 |
| Viewer static JS (syntax + control wiring) | node --check + 19 controls | pass | 0 |
| M3 firewall demo | 5-step narrative | DEMO PASSED | 0 |
| Browser click-through | — | generic Traces/Connect flow **60/60** in headless Edge (see §9); full legacy workbench walkthrough remains manual | — |

## 1. API-level E2E results (45/45)

### health
- [x] `GET /api/v1/health` → 200, `status=ok, db=ok`, schema v1, hmac_key_loaded=true
- [x] rag_mode = `qdrant_hybrid_reranked` (not `not_built`)
- [x] providers include `deterministic_template` (+ groq online configured, ollama local not running)

### decisions (V1 pipeline)
- [x] C-0001 run → trace id returned
- [x] C-0003 @21:00 → blocked=true (mask) — 200
- [x] C-0004 (insurance) → route `escalate_human`
- [x] Unknown case → 404 `CASE_NOT_FOUND`
- [x] Naive `context_time` → 422

### trace (audit chain)
- [x] Export trace JSON with integrity block
- [x] `verify` → verified=true (3 blocks: anchor+2)
- [x] Missing trace → 404
- [x] **Tamper test:** direct DB payload edit → verify=false (`hash_mismatch`); restore → verified=true
- [x] Chain verification after restore 200

### outcomes / calibration
- [x] Record outcome (paid) → 200, brier + bucket updated
- [x] Duplicate outcome → 409
- [x] Human-review trace (C-0004 escalate) → 409 `NO_PREDICTION`
- [x] Calibration structure (`table` + `buckets`)

### runs / agentic V2
- [x] Start run (coding_agent)
- [x] Record evidence (tier1/2)
- [x] Evaluate → BLOCK (test_status failed)
- [x] Commit blocked step (signed)
- [x] Run chain verify → true
- [x] Scoped approve (`target_action=git_push`) → 200
- [x] Resume allowed exactly once
- [x] Second resume re-blocked (lease consumed)
- [x] Record run outcome (success) → 200
- [x] Promote run → eval → 200
- [x] Learning state lists source_stats/lessons/thresholds
- [x] Failure run → lesson extracted; dismiss → 200

### packs / simulator (M2)
- [x] `GET /packs` → 4 packs
- [x] `POST /packs/simulate` (threshold 90) → 200 + metrics
- [x] Unknown pack → 404
- [x] Unsafe citation-guard regex → 422

### evals
- [x] `GET /evals` → 200 report
- [x] `POST /evals/run` (no RAGAS) → 200
- [x] `POST /evals/replay` → baseline/learned comparison

### graph / Kuzu
- [x] Read-only Cypher → 200
- [x] Mutation Cypher rejected → 422

### rules
- [x] `GET /rules` → 26+ verbatim rules
- [x] Ingest custom rule → 200, total 27 (idempotent upsert)

### MCP over HTTP
- [x] `POST /mcp/` (trailing slash) initialize → 200 with protocolVersion + capabilities
- [x] `POST /mcp` → 307 to canonical `/mcp/` (client must follow; verified)

### viewer/static
- [x] `/` → 200 HTML with all 7 views + simulator card + live-toggle + approve controls
- [x] `/static/viewer.html` → 200

## 2. Viewer static verification

- Inline JS (91,494 chars) passes `node --check` (no syntax errors).
- All 19 interactive control ids exist in HTML and are referenced by JS handlers: `eval-run-det`, `eval-run-ragas`, `sim-run-btn`, `sim-pack-select`, `sim-threshold`, `sim-ttl`, `sim-require-citations`, `runs-refresh`, `runs-live-toggle`, `runs-demo-coding`, `runs-pack-filter`, `cypher-run`, `corpus-filter`, `ingest-rule-form`, `ledger-refresh`, `run-approve-btn`, `run-reject-btn`, `promote-run-btn`.
- `sim-presets` is a container (preset buttons bound by `.sim-preset` class) — intentionally not referenced by id.

## 3. M3 firewall demo

`uv run python examples/mcp-proxy/demo_proxy.py` → all five steps + `DEMO PASSED`:
1. run_tests(fail=True) records Tier-1 failed
2. git_push blocked live on Tier-1 vs LLM-memory conflict (pushed_count=0)
3. run_shell `rm -rf` blocked; `Bearer sk-test-…` redacted in ledger
4. scoped approve → git_push succeeds once (pushed_count=1); second push re-blocked
5. HMAC chain verified (6 blocks)

## 4. Findings during testing (already resolved)

1. **Test expectation bug (not app bug):** mask-blocked C-0003@21:00 still predicts (`whatsapp_message`), so it is *not* a `NO_PREDICTION` case; escalate traces (C-0004) are. Fixed harness to use C-0004.
2. **`/mcp` canonical path:** `POST /mcp` returns 307 → `/mcp/`; initialization succeeds only on the trailing-slash path. Real MCP clients follow redirects; raw REST callers must use `/mcp/`.
3. **Rule count drift:** after ingesting the E2E custom rule, `GET /rules` count is 27 not 26. Harness now asserts ≥26 and treats ingest as idempotent upsert.

## 5. Recommended fixes / follow-ups

| # | Item | Severity | Action |
|---|---|---|---|
| 1 | **Full legacy workbench click-through not automated.** Its API paths are covered (45/45) and the legacy canvas is browser-tested (86/86); the current generic Traces/Connect flow has a separate headless Edge E2E in §9. | Medium | Run the full legacy manual walkthrough (below) before submission if those compatibility screens will be demonstrated. |
| 2 | `POST /mcp` 307 → `/mcp/` | Low (by design) | Document canonical path in `docs/api-design.md` or README; ensure SDK/tests use `engineUrl` + `/mcp/`. |
| 3 | Rule-count assertions must tolerate ingested rules | Low | Keep harness assertions at ≥26. |
| 4 | Trace/outcome E2E accumulates state across reruns (bucket n grows, duplicates 409) | Low | Re-seed DB before formal runs (`uv run python scripts/seed.py`). |
| 5 | Ollama absent + groq key present but live LLM path not exercised in e2e (draft path = deterministic template unless provider responds) | Low | Rerun with a reachable provider when available; benchmark docs already note this. |

## 6. Manual browser walkthrough (when a browser is available)

```powershell
cd trustchain/server
$env:TRUSTCHAIN_HMAC_KEY="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
uv run uvicorn app.main:app --port 8080
# open http://127.0.0.1:8080/?view=workbench
```

1. **Decision Inspector:** click each case (C-0001…C-0005); verify decision, evidence tiers, conflicts, confidence waterfall, policy chips, reasoning (retrieval/cited/draft/gate), trace verify → green, outcome recorder.
2. **Agent Runs:** click `Run Coding Agent Demo`; select run; expand steps; approve/reject; toggle `Live (3s)`.
3. **Outcomes & Accuracy:** verify Brier KPI + 3-bin table + source reliability.
4. **Analytics & Evals:** `Run Deterministic Evals`; simulator presets (Strict/Balanced/Relaxed) → Run → KPI cards + diff table; click a diff row → jumps to runs view.
5. **Provenance Graph:** run each preset Cypher; inspect node inspector.
6. **Policy Rule Lookup:** filter rules; ingest custom rule.
7. **Signed Audit Log:** refresh + verify chain; jump to trace.
8. Record browser console errors (expect zero) and any 4xx/5xx in the network panel during these flows.

## 7. How to re-run

```powershell
cd trustchain/server
uv run python scripts/seed.py            # reset data
# start server as above
uv run python scripts/e2e_live.py        # 45 checks, exit 0 when all pass
uv run python scripts/check_viewer_js.py $env:TEMP\opencode\viewer_scripts.js
uv run python examples/mcp-proxy/demo_proxy.py
```

## 8. Final UI verification (3 Dec 2026)

Re-run after the premium UI + scalability pass, against a freshly seeded server.

| Check | Result |
|---|---|
| `uv run pytest -q` | 127 passed, 3 skipped |
| `scripts/check_viewer_js.py` | inline JS `node --check` rc 0; every control wired (`sim-presets` is a container) |
| `scripts/e2e_live.py` | 45/45 checks, exit 0 |
| `GET /api/v1/runs` + `If-None-Match` | 200 with ETag, then 304 with an empty body |
| Browser live poll (`?view=runs`, Live on) | server log shows repeated `304 Not Modified` |
| Headless Edge 1440 light/dark, 390 light | rendered; `body.scrollWidth == viewport` at 390 (no horizontal overflow) |
| First-load transfer | 148 KB (Chart.js 201 KB + dagre 94 KB now load on first use) |
| Live Canvas (headless Edge CDP, `.forge/canvas-cdp.mjs`) | **68/68 checks**: trace canvas 9 nodes / 12 edges; detail-card metrics byte-equal to API JSON; Esc + focus restore order (card → focus → palette → drawer); focus-mode chrome with pinned `SYNTHETIC` + case/trace id (incl. mobile); pan/zoom clamps + reset; reduced-motion emulation → 0 pulse with static ignition kept; runs canvas N-node render + >40-step collapse (injected 45-step payload); runs focus overlay pins run id; responsive × theme matrix 360–1440 × light/dark → 0 horizontal overflow, 9 nodes, 0 console errors |

The automated pass covers rendering and the polling loop. The click-through in
section 6 is still the right pre-submission smoke test.

### 8.1 Post-review enhancement pass (Live Canvas polish)

Owner feedback after the two-axis `code-review`: the canvas still reads flat and
the live canvas code could be written much better. Polish pass landed on the
Live Canvas surface (no behaviour/API change):

| Check | Result |
|---|---|
| Canvas pane background | token-based dot grid (`radial-gradient` on `--border`) |
| Node markup/geometry | single `<g class="flow-node">`, `rx=10`, no redundant wrapper groups |
| Edge styling | round linecaps, consistent `stroke-width:1.6` |
| Selected node | accent stroke + glow (`--ring`) |
| Canvas entrance | `flowRiseIn` (260ms, stagger ≤7 children) |
| Drag pan | de-duplicated `applyFlowDrag` (single apply path, rAF throttle kept) |
| Detail card | status pill in header + token-total stat; `statusWord` scoping bug found by CDP harness and fixed |
| Reduced motion | entrance/transition still gated by global `prefers-reduced-motion` block |
| Headless Edge CDP (`.forge/canvas-cdp.mjs`) | **68/68 passed** |
| `scripts/check_viewer_js.py` | `node --check` rc=0 |
| `tests/test_viewer_canvas.py` | **6/6 passed** |
| `scripts/e2e_live.py` | **45/45 passed (exit 0)** |

## 9. Final generic trace UI and integration rerun (4 Dec 2026)

This is the current generic-product evidence, separate from the historical legacy workbench results above. All runs used synthetic traces/questions, temporary databases, and synthetic keys; the owner’s database and `.env` were not opened.

| Check | Result |
|---|---|
| Full TrustChain server suite | `uv run --locked pytest -q` — **166 passed, 3 skipped** (Ollama unavailable) |
| Python SDK | **4 passed**; `compileall` passed |
| TypeScript SDK | **10 passed**; typecheck and ESM/CJS/DTS build passed |
| Chatbot tests | **7 passed**; upstream Starlette/httpx deprecation warning only |
| Generic viewer, real FastAPI + headless Edge | `.forge/trace-replay-cdp.mjs` — **60/60 passed** after final CSS/test changes |
| Viewer contract tests / syntax | **15/15 passed**; inline JS `node --check` passed; the existing `sim-presets` container warning is expected |
| Metric honesty and layout | Numeric zero stays zero; missing duration/tokens render “Not reported”; fixture provenance is visible; pointer and keyboard arrangement/reset are presentation-only and leave signed event bytes/order/parents unchanged |
| Accessibility/responsive browser checks | Keyboard playback/navigation/disclosures, focus handling, reduced motion, no overflow at 320/768/1024/1440, AA text contrast (Traces min 5.17:1 light / 6.02:1 dark; Connect min 5.49:1 light / 6.67:1 dark), zero JS console errors, no unexpected authenticated API errors |
| Screenshot artifacts | Unique timestamped run set preserved and visually reviewed: `.forge/trace-replay-polish-2026-12-03T22-59-03-311Z-{preview,traces-dark,connect-mobile,connect-dark}.png` |
| Chatbot → SDK/API → trace | `.forge/verify-rbi-chatbot-isolation.py` — BM25-only, **6 metadata-only events**, no input/output content, `integrity_verified=true`, missing token/context metrics null |
| Legacy regression | `.forge/isolated-regression.py` under the locked server environment — API **45/45**, legacy canvas **86/86** |

The chatbot run is integration/privacy evidence, not a live-generation or quality benchmark. Dense retrieval and Ollama generation remain unverified; the FlashRank timing elsewhere in this report's current benchmark docs is a single-query smoke observation, not p50/p95.
