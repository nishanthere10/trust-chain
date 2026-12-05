# Verification and release evidence

**Last updated:** 5 Dec 2026 (final-readiness reconciliation; includes the latest TypeScript 9/10 test result and remaining release gates). **Submission target:** 6 Dec 2026, noon IST.

This file distinguishes automated contract checks, live local integration, browser evidence, and submission artifacts. A passing test suite does not mean a cloud package is published, a model is installed, or a video/PPT has been produced.

## Product flow verified

- The generic TrustChain viewer is served from the real FastAPI app and exercised in headless Microsoft Edge through CDP.
- The harness creates synthetic Python and TypeScript traces, reads/replays/verifies them through the API and viewer, checks the legacy route, and uses temporary databases and synthetic keys.
- The isolated RBI chatbot verifier builds and installs a temporary Python SDK wheel, starts the chatbot and TrustChain as separate processes with a temporary DB/key and synthetic bearer token, then checks metadata-only capture, absence of prompt/answer content, HMAC integrity, capture-disabled/wrong-token/offline fail-open behavior, and the configured viewer URL.
- A separate SDK-linked decision demo uses the same generic Python SDK to correlate a synthetic decision with its saved decision/outcome records; the correlation and full viewer journey are verified below. The chatbot remains independent compatibility evidence.
- Headless Edge submits a synthetic chat turn through the actual chatbot UI. BM25-only retrieval is active; dense retrieval/reranking were disabled for the offline compatibility run. Ollama is unavailable, so live generation was not verified. A separate one-query retrieval probe is recorded below.

## Checks and evidence

| Scope | Command / artifact | Result |
|---|---|---|
| Generic viewer browser E2E | `node .forge/trace-replay-cdp.mjs` | **60/60 passed** in the current verification pass. Headless Edge verified zero vs missing telemetry, synthetic provenance, collapsed detail disclosures, pointer drag, Alt+arrow on the focused node, keyboard move controls, reset, unchanged signed events, replay, integrity, responsive layouts, contrast, reduced motion, keyboard navigation, no console errors, and no unexpected authenticated API errors. The browser harness may save an ignored local screenshot for visual inspection; screenshots are not part of the source or submission evidence. |
| Focused viewer contracts | `cd trustchain/server && uv run pytest -q tests/test_viewer_canvas.py` | **16 passed** in the latest server suite. |
| Viewer/harness JavaScript | `cd trustchain/server && uv run python scripts/check_viewer_js.py`; `node --check .forge/trace-replay-cdp.mjs` | Both syntax checks passed; existing `sim-presets` container-reference warning is expected. |
| Landing/docs browser | `node .forge/site-browser-check.mjs` | **53/53 passed** in headless Edge with no page exceptions or failed HTTP responses; covered curated routes, keyboard/focus, contrast, reduced motion, 320–1440px layouts, and visible submission target. |
| TrustChain server/decision suite | `cd trustchain/server && TRUSTCHAIN_HMAC_KEY=<temporary-synthetic-key> HF_HUB_OFFLINE=1 OLLAMA_HOST=http://127.0.0.1:1 GROQ_API_KEY= TRUSTCHAIN_LLM_PROVIDER=groq ./.venv/Scripts/python.exe -m pytest -q` | **198 passed, 3 skipped** (201 collected) in 86.37s. Ollama was deliberately unreachable; Groq was explicitly unconfigured; the HMAC key was synthetic and test-only. |
| Python SDK | `cd trustchain/packages/sdk-py && python -m unittest discover -s tests -v`; `python -m compileall -q src tests` | **4 passed** with Python 3.12; `compileall` passed. The built wheel was also exercised by the isolated Python 3.12 chatbot and linked-decision consumer. |
| Linked-decision caller unit tests | `PYTHONPATH=../../trustchain/packages/sdk-py/src ../../trustchain/server/.venv/Scripts/python.exe -m unittest discover -s tests -v` from `examples/rbi-decision-agent/` | **6 passed**, including distinct trace IDs, API-returned span fidelity, verified-only calibration claims, and propagation of a decision API error when capture is disabled. |
| TypeScript SDK | `cd trustchain/packages/sdk-ts && npm test`; separately `npm run typecheck`, `npm run build`, and packed-tarball consumer smoke | Latest `npm test`: **9 passed, 1 failed**. The legacy mask assertion depends on wall-clock time; after 19:00 IST the result includes `RBI/2026-27/223:454Y(4)` in addition to the two expected internal IDs. Typecheck, ESM/CJS/DTS build, and disposable tarball consumer smoke passed. The test was not changed or weakened; treat the SDK suite as not fully green until its clock input is deterministic. |
| RBI chatbot tests | `cd apps/rbi-rag-chatbot && uv run --locked pytest -q` | **15 passed** in the latest focused provider suite; provider-selection and response/usage cases use mocks. One upstream Starlette/httpx deprecation warning; no failures. |
| Isolated chatbot → SDK wheel/API/trace/browser | `python .forge/verify-rbi-chatbot-isolation.py` | **Passed on latest 5 Dec rerun.** Chatbot source was copied to a temporary folder outside the repo and run on Python 3.12 using the existing chatbot dependency environment (not a clean dependency install). It imported the temporary `trustchain-ai-traces` wheel; authenticated capture produced 7 parent-linked metadata-only events; HMAC verified; prompt/answer absent. Headless Edge submitted the chat and used the configured viewer URL. Disabled, wrong-token, and unavailable-server capture returned the exact same answer. |
| Legacy decision/API/canvas browser | `trustchain/server/.venv/Scripts/python.exe .forge/isolated-regression.py` | Two repeated isolated runs passed: decision/API **46/46** and legacy canvas **86/86** each time. The reset check uses a state-based wait with the exact original bounds; a viewBox tween is cancelled when newer direct input takes over. |
| Documentation links/claims | Local Markdown link check on the 10 changed Markdown docs | **0 broken local links**. Official reference checks remain historical; this pass did not refetch external pages. |
| Outcome API contracts | `cd trustchain/server && ./.venv/Scripts/python.exe -m pytest -q tests/test_trace_api.py tests/test_viewer_canvas.py -k "outcome or calibration_empty_shape"` (with a temporary synthetic `TRUSTCHAIN_HMAC_KEY`) | **11 passed**; signed-event tampering, decision binding, tail deletion, legacy compatibility, calibration cache tampering, and empty calibration are covered. |
| Outcome integrity UI | `.forge/verify-outcome-ledger-browser.py` | **6/6 passed** against real FastAPI/viewer with temporary DB and synthetic key: empty Brier is “Not reported”, then outcome record, independent verification link, verified calibration count, mobile overflow, and no browser/network errors. |
| SDK-linked decision E2E | `trustchain/server/.venv/Scripts/python.exe .forge/verify-sdk-linked-decision.py` | **Passed; real Edge viewer journey 23/23.** The verifier built/installed a local Python SDK wheel in a temporary consumer, correlated the actual generic SDK trace to the distinct signed decision ID, checked returned span fidelity and separate HMACs, recorded an explicitly synthetic outcome, verified the calibration sample count changed 0 → 1, and followed trace → saved decision → outcomes/calibration in the real viewer. Capture-off, invalid auth, unavailable API, and stalled API preserved normalized decision behavior. The selected case is policy-blocked, so this run does not verify live Groq. No package was published. |
| F1–F12 focused tests | `cd trustchain/server && TRUSTCHAIN_HMAC_KEY=<temporary-synthetic-key> HF_HUB_OFFLINE=1 OLLAMA_HOST=http://127.0.0.1:1 GROQ_API_KEY= TRUSTCHAIN_LLM_PROVIDER=groq ./.venv/Scripts/python.exe -m pytest -q tests/test_attribution.py tests/test_provider_usage.py tests/test_bench_scenarios.py` | **20 passed**. Includes F8 conflict/stale/loan and insurance ablation tie/direction cases, provider telemetry/fallback, and complete benchmark sample checks. Groq behavior is mocked; no live provider call was made. |
| Scenario benchmark | Temporary synthetic DB + `scripts/bench_scenarios.py` | **3 scenarios × 10/10 requests** measured offline. C-0002 returned `conflict_count=1`; the injected waiver draft was refused by the deterministic gate. No provider key was configured for that run; `--require-groq` refused before requests. Exact telemetry and conditions are in `benchmark.md`. |
| Live Groq adapter smoke | One synthetic direct call through `app.ai.providers.generate_json_with_provider` | **Passed:** `qwen/qwen3.8-27b`, provider-reported usage **73 prompt / 72 completion tokens**. Key loaded in-process from the ignored local env file; never printed. This was not the full `POST /api/v1/decisions/run` F9 path and is not a performance benchmark. The separate chatbot Groq turn is recorded in `benchmark.md`; it is not decision-path evidence. |

| Diff formatting | `git --no-pager diff --check` | Passed; only existing line-ending normalization warnings, no whitespace errors. |

## F9 live-path boundary

The focused provider/gate tests and a direct synthetic Groq adapter smoke are recorded above. The smoke did not exercise the complete decision endpoint, retrieval-to-draft flow, citation/commitment gate, and signed trace as one live request. The separately recorded Groq chatbot turn is a different application and cannot verify SNH F9. Therefore, end-to-end live F9 remains **unverified**; no new provider call was made during this readiness phase.

## SDK-linked decision demo verified

- The demo is an additive caller-side bridge; Python and TypeScript SDK implementations, public APIs, generic event schema, and server routes remain unchanged. The generic event contains the actual `legacy_decision_trace_id`; the SDK trace keeps its own distinct ID.
- Server-returned decision spans, statuses, and durations are recorded from the actual decision response. The saved legacy decision is read-only when opened from the trace; browser navigation did not POST a new decision or outcome.
- A user-selected **synthetic test outcome** is linked to the signed decision. The outcome verifier and calibration integrity response were checked independently; the verified sample count changed by one. This is not real-world accuracy, outcome truth, or generalized learning.
- A stalled trace request returned capture failure in about 279 ms in this run while the decision result stayed available. This is a bounded-failure test observation, not a latency benchmark; the SDK timeout applies per request.
- The selected `RBI/2026-27/223:454L` citation was matched to the canonical requirements corpus. Attribution remains partial/heuristic, and the bridge does not imply automatic semantics for arbitrary connected applications.

## Outcome-ledger behavior verified

- Each new outcome is appended in a separate HMAC chain and linked to the signed decision trace HMAC. The outcome chain has an independent head anchor and verification endpoint.
- Calibration and source reliability are derived from verified signed events; mutable summary/cache rows are not authoritative. A broken chain fails closed for calibration.
- Existing outcome rows from before the ledger remain readable but are marked `legacy_unverified` and excluded from calibration; no retroactive signatures are invented.
- Verification binds stored bytes and a caller-provided actor assertion is explicitly unauthenticated. This does not prove outcome truth, actor identity, or complete instrumentation.

## Metric/model availability at this verification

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
