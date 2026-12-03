# Generic Trace Debugger Acceptance Matrix

Product scope is defined by `requirements/01-prd.md` §6.0. The event, API, privacy, integrity, and rollout contract is `adr/0001-domain-agnostic-debug-traces.md`. Legacy decision/agent-run tests remain separate compatibility evidence.

| ID | Acceptance | Evidence | Status |
|---|---|---|---|
| GT-01 | Create traces with stable retry semantics and isolated project/app metadata. | `trustchain-ai/tests/test_debug_trace.py::test_create_and_create_retry_are_idempotent` | Pass |
| GT-02 | Append ordered events with parent links; exact batch retries do not duplicate; conflicting IDs are rejected. | `test_event_batch_is_ordered_parented_and_retry_safe`, `test_event_id_conflicts_and_unknown_parent_are_rejected` | Pass |
| GT-03 | Metadata-only drops content; opt-in content is recursively redacted before persistence. | `test_metadata_only_drops_content_and_recursive_redaction_applies`, `test_content_requires_opt_in_but_is_still_redacted` | Pass |
| GT-04 | Verify stored bytes, event chain, capture state, and tamper/rollback; distinguish integrity from completeness. | `test_verify_detects_tamper_and_completion_is_separate`, `test_state_rollback_is_detected_by_head_anchor` | Pass |
| GT-05 | Event-count and request-byte limits reject safely and mark capture partial when the trace is addressable. | `test_trace_limit_marks_capture_partial_and_keeps_chain_valid`, `test_oversized_event_request_marks_capture_partial`, `test_chunked_api_body_limit_uses_received_bytes_without_content_length` | Pass |
| GT-06 | Trace and event reads paginate without silent truncation. | `test_trace_and_event_pages_have_continuation` | Pass |
| GT-07 | Every generic route respects existing admin-token behavior. | `test_all_debug_routes_require_admin_token_when_configured` | Pass |
| GT-08 | Whole-trace deletion is scoped to generic tables. | `test_delete_removes_only_generic_trace_rows` | Pass |
| GT-09 | Additive schema recreation leaves existing decision and agent-run rows and HMAC chains unchanged. | `test_additive_schema_recreation_preserves_legacy_signed_records` | Pass |
| GT-10 | TypeScript passive SDK preserves application results/errors and remote auth is actionable. | `packages/sdk-ts/tests/sdk.test.ts` — 10 tests; `.forge/trace-replay-cdp.mjs` creates and verifies an authenticated 45-event trace against FastAPI | Pass (unit + live API) |
| GT-11 | Python passive SDK records the shared event fixture without policy enforcement. | `packages/sdk-py/tests/test_debug_trace.py` — 4 tests, including sync/async spans, redaction, content opt-in, and size bounds | Pass (unit; live API integration pending) |
| GT-12 | Actual viewer supports trace selection, read-only playback, event details, verification, partial state, keyboard/mobile/themes. | `.forge/trace-replay-cdp.mjs` — 12/12 live checks for selection, playback, details, verification, partial state, responsive sizes/themes, settled title/contrast, and console; keyboard path not exercised | Partial (keyboard evidence pending) |
| GT-13 | Optional narration is previewed, consented, cited, separately stored, and cannot affect decisions. | Narration API/UI tests | Deferred until core trace/replay is complete |
| GT-14 | Synthetic TS/Python sample flows through SDK → API → SQLite → viewer → verify. | TS SDK live HTTP capture + browser replay/verify; Python SDK unit tests only | Partial (Python live end-to-end pending) |

## Baseline and release gates

- Baseline before generic schema work: `uv run pytest -q tests/test_trace_api.py tests/test_agent_runs.py` — **34 passed**.
- Current backend slice: `cd trustchain-ai && uv run pytest -q tests/test_debug_trace.py` — **17 passed**.
- Full Python suite: **152 passed, 3 skipped** (Ollama unavailable); rerun after viewer heading regression test was added.
- TypeScript SDK: `cd packages/sdk-ts && npm test && npm run typecheck && npm run build` — **10 tests passed**, typecheck and ESM/CJS/DTS build passed.
- Python SDK: `cd packages/sdk-py && python -m unittest discover -s tests -v` — **4 tests passed**; `python -m compileall -q src tests` passed.
- Live TS SDK-to-FastAPI/browser replay passed **12/12** checks. Python SDK live integration, actual keyboard-only replay evidence, legacy canvas CDP rerun, a fresh/pre-existing DB migration exercise, and sample-app onboarding remain outstanding; narration is explicitly deferred. This matrix does not imply feature completion.
