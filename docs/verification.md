# Verification and release evidence

**Last updated:** 8 Dec 2026 (full-UI demo populator + linked chatbot decision). **Submission target:** 8 Dec 2026, 11:59 PM IST (extended from 6 Dec noon IST).

This file distinguishes automated contract checks, live local integration, browser evidence, and submission artifacts. A passing test suite does not mean a cloud package is published, a model is installed, or a video/PPT has been produced.

## Product flow verified

- The generic Docket viewer is served from the real FastAPI app and exercised in headless Microsoft Edge through CDP.
- The harness creates synthetic Python and TypeScript traces, reads/replays/verifies them through the API and viewer, checks the legacy route, and uses temporary databases and synthetic keys.
- The isolated RBI chatbot verifier builds and installs a temporary Python SDK wheel, starts the chatbot and Docket as separate processes with a temporary DB/key and synthetic bearer token, then checks metadata-only capture, absence of prompt/answer content, HMAC integrity, capture-disabled/wrong-token/offline fail-open behavior, and the configured viewer URL.
- A separate SDK-linked decision demo uses the same generic Python SDK to correlate a synthetic decision with its saved decision/outcome records; the correlation and full viewer journey are verified below. The chatbot optionally links a synthetic case to a real decision run and records only the decision metadata in its chat trace.
- Headless Edge submits a synthetic chat turn through the actual chatbot UI. BM25-only retrieval is active; dense retrieval/reranking were disabled for the offline compatibility run. Ollama is unavailable, so live generation was not verified. A separate one-query retrieval probe is recorded below.

## Checks and evidence

| Scope | Command / artifact | Result |
|---|---|---|
| Generic viewer browser E2E | `node .forge/trace-replay-cdp.mjs` | **60/60 passed** in the current verification pass. Headless Edge verified zero vs missing telemetry, synthetic provenance, collapsed detail disclosures, pointer drag, Alt+arrow on the focused node, keyboard move controls, reset, unchanged signed events, replay, integrity, responsive layouts, contrast, reduced motion, keyboard navigation, no console errors, and no unexpected authenticated API errors. The browser harness may save an ignored local screenshot for visual inspection; screenshots are not part of the source or submission evidence. |
| Focused viewer contracts | `cd docket/server && uv run pytest -q tests/test_viewer_canvas.py` | **23 passed** in the latest server suite, including the corrected SDK checkout paths. |
| Viewer/harness JavaScript | `cd docket/server && uv run python scripts/check_viewer_js.py`; `node --check .forge/trace-replay-cdp.mjs` | Both syntax checks passed; existing `sim-presets` container-reference warning is expected. |
| Landing/docs browser | `node .forge/site-browser-check.mjs` | **58/58 passed** in headless Edge with no page exceptions or failed HTTP responses; covered curated routes (including the linked-decision docs subroute), keyboard/focus, contrast, reduced motion, 320–1440px layouts, 44px mobile copy targets, and the visible submission target. Three front-door drifts were fixed to get here: the `Get started` docs H1, the missing `examples/rbi-decision-agent/README.md` docs source, and the `Agent guide` H1 plus its MCP resource URI. |
| Docket server/decision suite | `cd docket/server && TRUSTCHAIN_HMAC_KEY=<temporary-hex-key> HF_HUB_OFFLINE=1 OLLAMA_HOST=http://127.0.0.1:1 GROQ_API_KEY= TRUSTCHAIN_LLM_PROVIDER=groq ./.venv/Scripts/python.exe -m pytest -q` | **290 passed, 3 skipped** (293 collected) after Phase 1–3 edits; Ollama was deliberately unreachable and Groq unconfigured for offline unit tests. |
| Python SDK | `cd docket/packages/sdk-py && python -m unittest discover -s tests -v`; `python -m compileall -q src tests` | **4 passed** with Python 3.12; `compileall` passed. The built wheel was also exercised by the isolated Python 3.12 chatbot and linked-decision consumer. |
| Linked-decision caller unit tests | `PYTHONPATH=../../docket/packages/sdk-py/src ../../docket/server/.venv/Scripts/python.exe -m unittest discover -s tests -v` from `examples/rbi-decision-agent/` | **6 passed**, including distinct trace IDs, API-returned span fidelity, verified-only calibration claims, and propagation of a decision API error when capture is disabled. |
| TypeScript SDK | `cd docket/packages/sdk-ts && npm test`; separately `npm run typecheck`, `npm run build`, and packed-tarball consumer smoke | Latest `npm test`: **10 passed**, `npm run typecheck` clean. |
| RBI chatbot tests | `cd apps/rbi-rag-chatbot && python -m pytest tests -q` (repo Python 3.12 environment; `PYTHONPATH` includes the app and `docket/packages/sdk-py/src`) | **26 passed**, including signal extraction without fake `dpd`/`missed_emis`, opt-in vs metadata-only trace capture, gate blocking on unsafe replies, and `/api/outcome` F8 attribution + 409 handling. |
| Full-UI demo populator | `cd docket/server && ./.venv/Scripts/python.exe -m pytest -q tests/test_demo_rbi_full.py` | **5 passed**, covering decision scenarios, replay outcomes, agent-run outcomes, eval-suite summary parsing against the real response shape, the SDK-linked trace, and idempotent skip behavior. The live populator itself is exercised in the demo run below. |
| Isolated chatbot → SDK wheel/API/trace/browser | `python .forge/verify-rbi-chatbot-isolation.py` | **Passed on latest 5 Dec rerun.** Chatbot source was copied to a temporary folder outside the repo and run on Python 3.12 using the existing chatbot dependency environment (not a clean dependency install). It imported the temporary `trustchain-ai-traces` wheel; authenticated capture produced 7 parent-linked metadata-only events; HMAC verified; prompt/answer absent. Headless Edge submitted the chat and used the configured viewer URL. Disabled, wrong-token, and unavailable-server capture returned the exact same answer. |
| Legacy decision/API/canvas browser | `docket/server/.venv/Scripts/python.exe .forge/isolated-regression.py` | Two repeated isolated runs passed: decision/API **46/46** and legacy canvas **86/86** each time. The reset check uses a state-based wait with the exact original bounds; a viewBox tween is cancelled when newer direct input takes over. |
| Documentation links/claims | Local Markdown link check on the 10 changed Markdown docs | **0 broken local links**. Official reference checks remain historical; this pass did not refetch external pages. |
| Outcome API contracts | `cd docket/server && ./.venv/Scripts/python.exe -m pytest -q tests/test_trace_api.py tests/test_viewer_canvas.py -k "outcome or calibration_empty_shape"` (with a temporary synthetic `TRUSTCHAIN_HMAC_KEY`) | **11 passed**; signed-event tampering, decision binding, tail deletion, legacy compatibility, calibration cache tampering, and empty calibration are covered. |
| Outcome integrity UI | `.forge/verify-outcome-ledger-browser.py` | **6/6 passed** against real FastAPI/viewer with temporary DB and synthetic key: empty Brier is “Not reported”, then outcome record, independent verification link, verified calibration count, mobile overflow, and no browser/network errors. |
| SDK-linked decision E2E | `docket/server/.venv/Scripts/python.exe .forge/verify-sdk-linked-decision.py` | **Passed; real Edge viewer journey 23/23.** The verifier built/installed a local Python SDK wheel in a temporary consumer, correlated the actual generic SDK trace to the distinct signed decision ID, checked returned span fidelity and separate HMACs, recorded an explicitly synthetic outcome, verified the calibration sample count changed 0 → 1, and followed trace → saved decision → outcomes/calibration in the real viewer. Capture-off, invalid auth, unavailable API, and stalled API preserved normalized decision behavior. The selected case is policy-blocked, so this run does not verify live Groq. No package was published. |
| F1–F12 focused tests | `cd docket/server && TRUSTCHAIN_HMAC_KEY=<temporary-hex-key> HF_HUB_OFFLINE=1 OLLAMA_HOST=http://127.0.0.1:1 GROQ_API_KEY= TRUSTCHAIN_LLM_PROVIDER=groq ./.venv/Scripts/python.exe -m pytest -q tests/test_attribution.py tests/test_provider_usage.py tests/test_bench_scenarios.py` | **20 passed**. Includes F8 conflict/stale/loan and insurance ablation tie/direction cases, provider telemetry/fallback, and complete benchmark sample checks. Groq behavior is mocked; no live provider call was made. |
| Scenario benchmark | Temporary synthetic DB + `scripts/bench_scenarios.py` | **3 scenarios × 10/10 requests** measured offline. C-0002 returned `conflict_count=1`; the injected waiver draft was refused by the deterministic gate. No provider key was configured for that run; `--require-groq` refused before requests. Exact telemetry and conditions are in `benchmark.md`. |
| Live Groq adapter smoke | One synthetic direct call through `app.ai.providers.generate_json_with_provider` | **Passed:** `qwen/qwen3.8-27b`, provider-reported usage **73 prompt / 72 completion tokens**. Key loaded in-process from the ignored local env file; never printed. This was not the full `POST /api/v1/decisions/run` F9 path and is not a performance benchmark. The separate chatbot Groq turn is recorded in `benchmark.md`; it is not decision-path evidence. |

| Diff formatting | `git --no-pager diff --check` | Passed; only existing line-ending normalization warnings, no whitespace errors. |

## Live F9 & 3-catch verification (8 Dec 2026)

Measured on 8 Dec 2026 against an isolated loopback `docket/server` and `apps/rbi-rag-chatbot` using a temporary seeded SQLite database, a synthetic hexadecimal `TRUSTCHAIN_HMAC_KEY`, `HF_HUB_OFFLINE=1`, `TRUSTCHAIN_LLM_PROVIDER=groq`, and `TRUSTCHAIN_CLOUD_MODEL=qwen/qwen3.8-27b` (API key loaded in-process from the ignored local env file, never printed or committed):

- **Live F9 (`POST /api/v1/decisions/run` on `C-0001`, `outbound_call`):** HTTP `200`, wall `7818.37 ms` (`e2e_ms=7673.76`), `trace_id=tr_20261208_c-0001_001`, `route=verify_and_nudge`, `blocked=False`, `final_action=outbound_call`, `provider=groq`, `model=qwen/qwen3.8-27b`, provider-reported usage **345 prompt / 160 completion tokens**, `citation_gate_passed=True`, `citation_gate_result=passed`, `claim_audit` lexical mode evaluated 3 claims, and 9 trace spans including `HMAC-SHA256 Audit Sign`.
- **Catch 1 (`C-0002` conflict detection):** `POST /api/v1/decisions/run` returned HTTP `200` (`908.6 ms`), `trace_id=tr_20261208_c-0002_002`, `route=escalate_human`, `conflict_count=1`.
- **Catch 2 (`:8090` RBI RAG Chatbot live Groq):** `POST /api/chat` returned HTTP `200` (`1289.78 ms`, `pipeline_ms=1279.948`), `provider=groq`, `model=qwen/qwen3.8-27b`, `input_tokens=717`, `output_tokens=377`, `generation_status=ok`, `citation_check=passed`, `retrieval_mode=hybrid_reranked`, `sources_count=5`.
- **Catch 3 (Closed-loop outcome + reversible HMAC tamper check):** `POST /api/v1/outcomes` on `tr_20261208_c-0001_001` (`actual=paid`) returned HTTP `200` (`brier_error=0.1936`). `GET /api/v1/trace/tr_20261208_c-0002_002/verify` returned `verified=true` (`blocks_checked=3`, `reason=ok`) on the clean DB; after mutating `traces.route` in an isolated copy of the temp DB, `GET /api/v1/trace/tr_20261208_c-0002_002/verify` returned `verified=false` (`blocks_checked=2`, `broken_at=2`, `reason=hash_mismatch`).

## SDK-linked decision demo verified

- The demo is an additive caller-side bridge; Python and TypeScript SDK implementations, public APIs, generic event schema, and server routes remain unchanged. The generic event contains the actual `legacy_decision_trace_id`; the SDK trace keeps its own distinct ID.
- Server-returned decision spans, statuses, and durations are recorded from the actual decision response. The saved legacy decision is read-only when opened from the trace; browser navigation did not POST a new decision or outcome.
- A user-selected **synthetic test outcome** is linked to the signed decision. The outcome verifier and calibration integrity response were checked independently; the verified sample count changed by one. This is not real-world accuracy, outcome truth, or generalized learning.
- A stalled trace request returned capture failure in about 279 ms in this run while the decision result stayed available. This is a bounded-failure test observation, not a latency benchmark; the SDK timeout applies per request.
- The selected `RBI/2026-27/223:454L` citation was matched to the canonical requirements corpus. Attribution remains partial/heuristic, and the bridge does not imply automatic semantics for arbitrary connected applications.

## Full-UI synthetic RBI demo run (8 Dec 2026)

Measured against a real `docket/server` instance on `127.0.0.1:8010` with a temporary database and a synthetic hexadecimal HMAC key, driven by `docket/server/scripts/demo_rbi_full.py` over real HTTP. All data is synthetic.

- Nine decision traces (`C-0001`..`C-0009`), each saved, retrievable, and HMAC-verified. Routing measured: C-0002 `escalate_human` (Tier-1 vs Tier-4 conflict), C-0003 blocked (after-hours without consent), C-0005 `citation_gate_passed=false` with `REFUSED: UNGROUNDED_WAIVER_CLAIM`, C-0008 `escalate_human` (distress override), C-0009 allowed (after-hours consent).
- Twenty replay decisions with outcomes plus the one C-0006 decision outcome: 21 signed outcomes, calibration integrity `verified=true`, drift `stable`, 5 persona buckets. The stale-evidence agent run attributed its failure to `agent_crm_note` and produced a failure lesson and a promoted eval; the success run recorded `paid` with a verified run chain.
- Evaluation suite: 7 decision cases, routing accuracy 1.0, policy compliance 1.0, conflict detection 1.0, citation-gate accuracy 1.0, adversarial probes 7/7, retrieval recall@5 1.0 / MRR 0.975 / p50 161.59 ms, RAGAS `skipped` (no judge configured). Learning replay: 1 tightened case, safety gain 1.0.
- One SDK-captured generic trace linked to the saved C-0002 decision (`legacy_decision_trace_id`): `dt_fba1f184757a75637031d6bf7a35b136` → `tr_20261208_c-0002_002`, capture `complete`, with a direct viewer URL.
- Totals after the run: 29 traces, 21 outcomes, routes `verify_and_nudge` 25 / `escalate_human` 4, 1 blocked; decision latency p50 1198.26 ms / p95 1325.69 ms over this single cold synthetic run — a demo observation, not a throughput benchmark. An immediate second run was idempotent: 9 decisions skipped, 0 outcomes recorded, both runs skipped.
- RBI chatbot linked-decision turns (chatbot on `127.0.0.1:8090`, decision API on `:8010`): C-0002 returned `escalate_human`, C-0003 returned `blocked=true` (`verify_and_nudge`), C-0009 returned `act` — each response carried a `viewer_url` resolving the fresh decision trace together with its linked SDK trace. Retrieval ran hybrid (BM25 + `BAAI/bge-small-en-v1.5` + FlashRank `ms-marco-TinyBERT-L-2-v2`) and generation ran on Groq `qwen/qwen3.8-27b` with the citation check passing; those provider calls used the owner's local key loaded at runtime and are not decision-path evidence.

## Outcome-ledger behavior verified

- Each new outcome is appended in a separate HMAC chain and linked to the signed decision trace HMAC. The outcome chain has an independent head anchor and verification endpoint.
- Calibration and source reliability are derived from verified signed events; mutable summary/cache rows are not authoritative. A broken chain fails closed for calibration.
- Existing outcome rows from before the ledger remain readable but are marked `legacy_unverified` and excluded from calibration; no retroactive signatures are invented.
- Verification binds stored bytes and a caller-provided actor assertion is explicitly unauthenticated. This does not prove outcome truth, actor identity, or complete instrumentation.

## Metric/model availability notes

The bullets below record the 5 Dec isolated compatibility run. The 8 Dec full-UI demo run above superseded several of them: dense retrieval and FlashRank reranking were both active from the local model cache, and Groq generation was live. The caveats about single-request timings, no labeled evaluation set, and no answer-quality score still apply.

- Chatbot BM25 was active in the 5 Dec isolated two-process integration run; dense retrieval/reranking were explicitly disabled for that offline run.
- One offline retrieval probe loaded FlashRank `ms-marco-TinyBERT-L-2-v2` into a temporary cache and measured one query: BM25 4.038 ms, RRF 0.023 ms, FlashRank 42.576 ms, retrieval total 46.658 ms; 10 sparse candidates, 0 dense candidates, 10 fused, 5 reranked. This is a **single warm-query observation, not a p50/p95 benchmark**. The model was downloaded during this probe; it was not present in the chatbot's own cache beforehand.
- FastEmbed `BAAI/bge-small-en-v1.5` was not present in the isolated cache and was not downloaded. Dense retrieval therefore remains unverified.
- `ollama list` returned “command not found”; live generation and provider token counts remain unavailable. The integration used retrieval fallback; token fields stayed `null`.
- `context_precision` stayed `null`. No labeled chatbot evaluation set or disclosed judge was run. No chatbot answer-quality score is claimed.
- The latest 5 Dec verification measured one request only: pipeline 535.199 ms, SDK capture 59.522 ms, request total 594.914 ms. The configured local Ollama endpoint was unavailable with a 0.5 s timeout; these smoke timings are not p50/p95, throughput, or a stable performance claim.
- Local SDK wheel installation and one Python 3.12 application integration were verified. The app source ran from a temporary external-project folder, but its existing dependency environment was reused. Public PyPI availability, Python 3.10+ compatibility beyond the tested runtime, other frameworks/providers, and clean external dependency installation were not verified.

## Submission artifacts still requiring owner action

- Generate and export the actual PPT/PDF; the outline is not the deliverable.
- Record and upload the final video; the script is not a recording.
- Confirm Project ID source/format with the organizer and complete owner-only identity fields.
- Confirm GitHub visibility and judge access, and test repository/PPT/video links in a logged-out or incognito session.
- Run the final frozen-checkout and secret/artifact hygiene checks before submission.

## Reproduction safety

The phase browser and isolation harnesses use temporary SQLite databases and synthetic keys. Do not point verification at the owner's existing database, inspect `.env`, use real customer data, or store benchmark output in the repository. Browser screenshots must use new, unique names; do not overwrite prior evidence.
