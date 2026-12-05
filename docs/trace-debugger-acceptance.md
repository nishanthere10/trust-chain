# Generic Trace Debugger Acceptance Matrix

Product scope is defined by `requirements/01-prd.md` §6.0. The event, API, privacy, integrity, and rollout contract is `adr/0001-domain-agnostic-debug-traces.md`. Legacy decision/agent-run tests remain separate compatibility evidence. This matrix records focused acceptance snapshots; for the latest overall SDK rerun and release caveats, see [`verification.md`](verification.md).

| ID | Acceptance | Evidence | Status |
|---|---|---|---|
| GT-01 | Create traces with stable retry semantics and isolated project/app metadata. | `trustchain/server/tests/test_debug_trace.py::test_create_and_create_retry_are_idempotent` | Pass |
| GT-02 | Append ordered events with parent links; exact batch retries do not duplicate; conflicting IDs are rejected. | `test_event_batch_is_ordered_parented_and_retry_safe`, `test_event_id_conflicts_and_unknown_parent_are_rejected` | Pass |
| GT-03 | Metadata-only drops content; opt-in content is recursively redacted before persistence. | `test_metadata_only_drops_content_and_recursive_redaction_applies`, `test_content_requires_opt_in_but_is_still_redacted` | Pass |
| GT-04 | Verify stored bytes, event chain, capture state, and tamper/rollback; distinguish integrity from completeness. | `test_verify_detects_tamper_and_completion_is_separate`, `test_state_rollback_is_detected_by_head_anchor` | Pass |
| GT-05 | Event-count and request-byte limits reject safely and mark capture partial when the trace is addressable. | `test_trace_limit_marks_capture_partial_and_keeps_chain_valid`, `test_oversized_event_request_marks_capture_partial`, `test_chunked_api_body_limit_uses_received_bytes_without_content_length` | Pass |
| GT-06 | Trace and event reads paginate without silent truncation. | `test_trace_and_event_pages_have_continuation` | Pass |
| GT-07 | Every generic route respects existing admin-token behavior. | `test_all_debug_routes_require_admin_token_when_configured` | Pass |
| GT-08 | Whole-trace deletion is scoped to generic tables. | `test_delete_removes_only_generic_trace_rows` | Pass |
| GT-09 | Additive schema recreation leaves existing decision and agent-run rows and HMAC chains unchanged. | `test_additive_schema_recreation_preserves_legacy_signed_records` — generic tables removed/recreated; legacy rows compared byte-for-byte and both HMAC chains re-verified | Pass |
| GT-10 | TypeScript passive SDK preserves application results/errors and remote auth is actionable. | `trustchain/packages/sdk-ts/tests/sdk.test.ts` — 10 tests; `.forge/trace-replay-cdp.mjs` captures and verifies a 45-event authenticated trace through FastAPI | Pass |
| GT-11 | Python passive SDK records the shared event fixture without policy enforcement. | `trustchain/packages/sdk-py/tests/test_debug_trace.py` — 4 tests; `.forge/trace-replay-cdp.mjs` captures two Python SDK events through authenticated FastAPI and verifies them | Pass |
| GT-12 | Actual viewer supports trace selection, read-only playback, event details, verification, partial state, keyboard/mobile/themes, metric honesty, and safe presentation arrangement. | `.forge/trace-replay-cdp.mjs` — latest 79/79 real-Edge checks: Python + TS capture/replay/verify, product-first Connect and project Overview, project isolation, zero vs missing telemetry, synthetic provenance, keyboard/drawer focus, responsive themes, reduced motion, contrast, console and authenticated API status | Pass |
| GT-13 | Optional narration is previewed, consented, cited, separately stored, and cannot affect decisions. | No narration API/UI implementation in this phase | Deferred; later increment |
| GT-14 | Synthetic TS/Python sample flows through SDK → API → SQLite → viewer → verify. | `.forge/trace-replay-cdp.mjs` exercises both SDKs against live FastAPI and verifies/replays each trace in the browser | Pass |

## Baseline and release gates

- Baseline before generic schema work: `uv run pytest -q tests/test_trace_api.py tests/test_agent_runs.py` — **34 passed**.
- Generic backend slice is included in the full Python run above; all generic trace tests passed.
- Final full Python suite: `cd trustchain/server && uv run --locked pytest -q` — **166 passed, 3 skipped** (Ollama unavailable).
- TypeScript SDK at this earlier acceptance run: `npm test` — **10 passed**; `npm run typecheck` passed; serial `npm run build` produced ESM, CJS, and DTS artifacts successfully. The latest final-readiness rerun is recorded in [`verification.md`](verification.md): 9 passed / 1 wall-clock-dependent failure.
- Python SDK: `python -m unittest discover -s tests -v` — **4 passed**; `python -m compileall -q src tests` passed.
- Viewer JS checker: inline JavaScript syntax passed; existing `sim-presets` container-reference warning remains expected. The arrangement-mode `user-select:none` polish is pinned by the viewer contract test.
- Generic UI and metric-polish browser gate: `.forge/trace-replay-cdp.mjs` — latest **79/79** checks passed on the real FastAPI viewer in headless Edge. Traces contrast minimum was **5.17:1** (light) and **6.02:1** (dark); Connect and the project Overview each measured **5.49:1** (light) and **6.67:1** (dark); visible action controls met the 44px target. Overview has no horizontal overflow at 320/768/1024/1440 in both themes; Traces and Connect passed their documented responsive matrices. No browser exceptions or unexpected authenticated generic-trace API 4xx/5xx responses. Screenshot filenames are unique per run; preserve prior evidence.
- Final live integration/regression: isolated synthetic FastAPI e2e **45/45** and legacy decision/run canvas **86/86**. The migration-preservation test in the full suite passed; legacy records and HMAC chains remained unchanged and verifiable.
- Metric honesty was verified: numeric zero remains zero, absent duration/token fields show “Not reported”, and synthetic fixtures are labeled. Generic event detail and advanced playback begin collapsed. Node arrangement is presentation-only; event ordering, parent links, and signatures remain unchanged. Narration/TTS is out of scope. These results close the generic trace-viewer checks, not the separate legacy nine-point decision-viewer acceptance or external submission/freeze work.

## Product-first workspace tranche (5 Dec 2026)

- `.forge/trace-replay-cdp.mjs`: **79/79** real-Edge checks passed. The test created disposable synthetic SDK traces, performed a real read-only connection check, selected a recorded project, and verified Overview activity/capability states, project-scoped traces, playback, integrity, mobile drawer focus, and legacy route compatibility. No fixture was presented as customer data.
- Overview rendered-text contrast minimum: **5.49:1 light / 6.67:1 dark** at 320/768/1024/1440px; no horizontal overflow. Visible Overview actions and project control met 44px targets. Keyboard selection focused the Overview heading with a visible focus ring.
- Focused server tests: `uv run pytest -q tests/test_trace_api.py tests/test_viewer_canvas.py` — **55 passed**. Landing/docs: `node .forge/site-browser-check.mjs` — **53/53 passed**. Isolated linked-decision consumer/browser verifier: `.forge/verify-sdk-linked-decision.py` — **23/23 Edge checks passed** using temporary storage and synthetic data.
- Compatibility boundary: this tranche uses existing trace APIs only. No public semantic schema, capability endpoint, migration, SDK helper, Groq call, model download, package publication, or customer DB was used. Typed decisions/outcomes/evaluations/policies/provenance remain uninstrumented until their contract receives separate owner approval.

## Folder separation verification (4 Dec 2026; initial post-move snapshot)

The counts in this historical folder-move snapshot are superseded by the final local rerun in §22 above.

- Standalone chatbot: `apps/rbi-rag-chatbot/uv.lock` generated and checked; final `uv run --locked pytest -q` — **7 passed** (with an upstream Starlette/httpx deprecation warning). The bundled public RBI corpus passed byte-for-byte parity against `requirements/05-rbi-guidelines.json`.
- TrustChain server final rerun: `uv run --locked pytest -q` — **166 passed, 3 skipped**; inline viewer JavaScript syntax passed. The checker retains its existing non-interactive `sim-presets` reference warning.
- After the duplicate-source removal, TypeScript SDK checks from `trustchain/packages/sdk-ts/`: **10 passed**, typecheck and ESM/CJS/DTS build passed. The emitted CLI MCP config and offline `up` fallback both reference `trustchain/server`. Python SDK: **4 passed**.
- Real two-process flow: `.forge/verify-rbi-chatbot-isolation.py` started the documented TrustChain CLI and chatbot commands with a temporary SQLite DB and synthetic HMAC key. A synthetic prompt produced exactly **6 events**; the trace manifest reported `metadata_only`, every event omitted `input` and `output`, and integrity verification returned `true`. Retrieval used BM25-only; unavailable token counts and context precision remained `null`.
- Legacy compatibility: `.forge/isolated-regression.py` passed API e2e **45/45** and legacy canvas CDP **86/86** using a temporary database. DB-path unit tests verified CLI `--db` precedence over `TRUSTCHAIN_DB_PATH`, and fallback selection of a pre-move DB. A non-invasive path check confirmed the server can resolve to `trustchain-ai/data/trustchain.db` while the new default DB does not exist; the owner’s actual DB and `.env` were not opened or moved during verification.
- TypeScript source boundary: the original `packages/sdk-ts/src/` duplicate was removed after renewed owner approval and a pre-delete file/hash comparison (13 identical files; the one `cli.ts` difference contains only relocated server paths). The active package source and metadata are under `trustchain/packages/sdk-ts/`; ignored old `dist/` and `node_modules/` artifacts were preserved.
