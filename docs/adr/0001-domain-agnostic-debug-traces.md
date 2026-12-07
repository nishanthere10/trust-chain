# ADR 0001: Domain-agnostic AI debug traces

- **Status:** Accepted for implementation
- **Date:** 3 Dec 2026
- **Decision owner:** Product owner
- **Scope:** Generic trace capture, storage, API, SDK transport, and replay

## Context

Docket's current decision traces (`trustchain.v1`) and policy-enforced agent runs (`trustchain.agent.v2`) are useful domain-specific products, but neither is a passive, domain-agnostic debugger. The new path must capture what an existing AI application did without asking Docket to decide, gate, or rerun it. Existing routes, schemas, signed bytes, SDK methods, MCP tools, CLI semantics, viewer URLs, and outcomes remain compatibility contracts.

The product direction is approved: Docket's primary product is a developer-first AI trace debugger; the existing loan-recovery decision engine remains an optional synthetic example/domain pack. The delivery schedule is moved from post-freeze to active implementation by the owner's instruction. Keep the 8 Dec 2026, 11:59 PM IST submission target visible (extended from 6 Dec noon IST) and do not claim that the new feature has passed submission gates until it has.

## Decisions

### Product and compatibility

1. The core promise is **trace, inspect, replay, verify**. “Plug and play” means explicit, small supported SDK integration, not automatic introspection of arbitrary code.
2. MVP SDKs are TypeScript and Python; initial capture is manual/generic spans. Framework adapters are separate and limited.
3. Decision traces and policy-enforced agent runs remain separate, unchanged families. Generic traces use schema `trustchain.debug.v1`, tables `debug_traces` and `debug_events`, and routes under `/api/v1/debug/traces`.
4. Playback selects and displays persisted events only. It never re-executes application code, tools, providers, or policy checks.
5. Integrity proves only that the signed stored trace has not changed since capture; it does not establish complete instrumentation or correct application behavior. Partial capture is visible and never called complete/verified.

### Event and trace contract

The immutable signed manifest contains `schema_version`, `trace_id`, `project_id`, `app_name`, `started_at`, `content_mode`, and `metadata`. The separately signed mutable state contains `capture_status` (`recording`, `complete`, `partial`, or `failed`) and optional `completed_at`. The head anchor binds both the event-chain head and the current state signature, so restoring an older valid state without also restoring a complete earlier database snapshot fails verification. As with the legacy local anchor, rollback of the entire database plus anchor cannot be detected without an external anchor. IDs are opaque strings: trace IDs are server-generated `dt_` identifiers; event IDs are caller-supplied, stable, unique within a trace, and at most 80 characters. Project/app names are 1–120 characters.

Each event contains `event_id`, optional `parent_event_id`, `kind`, `name`, `status`, `started_at`, optional `ended_at`/`duration_ms`, optional `provider`/`model`, optional measured `input_tokens`/`output_tokens`, optional `error`, optional `input`/`output`, and JSON-object `attributes`. `kind` is extensible (for example `model`, `retrieval`, `tool`, `policy`, `agent`, `error`, or application-defined); it is not a policy enum. Status is `started`, `ok`, `error`, or `skipped`. Parent references must point to an earlier event in the same trace. Server sequence numbers define the authoritative total order.

Exact signing bytes (all HMAC values are lowercase SHA-256 hex): canonical JSON is UTF-8 from Python `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`; object keys must be strings, and NaN/Infinity are rejected. The service is the sole signer in MVP; SDKs send JSON and never create local signatures. `manifest_hmac = HMAC-SHA256(key, b"TRUSTCHAIN_DEBUG_MANIFEST_V1\\n" + canonical(manifest))`; `state_hmac = HMAC-SHA256(key, b"TRUSTCHAIN_DEBUG_STATE_V1\\n" + manifest_hmac.encode("ascii") + b"\\n" + canonical(state))`; each event envelope is canonical JSON `{"schema_version":"trustchain.debug.v1","trace_id":id,"seq":n,"event":event}` and is signed with the existing `sign_block(key, prev_hash, envelope_bytes)`. The first event's `prev_hash` is the immutable `manifest_hmac`; later events point to the previous event HMAC. The trace-local head anchor is `HMAC-SHA256(key, b"TRUSTCHAIN_DEBUG_HEAD_V1:" + head_hash.encode("ascii") + b":" + state_hmac.encode("ascii"))`; for an empty trace, `head_hash` is the manifest signature. Each append and each state transition updates the relevant rows, event count, state signature, and head anchor in one `BEGIN IMMEDIATE` transaction; a crash cannot publish only part of a chain transition. Manifest/state/event/head bytes are separate from legacy trace-family signatures. Verification checks manifest and state signatures, the indexed `project_id` against the signed manifest, sequence continuity, parent links, previous hashes, stored payload bytes, event HMACs, and head anchor. Fixed Python canonical/signature fixtures are shared with TS/Python SDK tests; SDKs verify through the service rather than signing independently.

`POST /api/v1/debug/traces` requires `Idempotency-Key` (1–80 printable ASCII characters), scoped to `project_id`. Repeating the same key and canonical create body returns the original trace; reusing the key with different content returns `409 IDEMPOTENCY_KEY_CONFLICT`. Event IDs are append idempotency keys. Replaying a whole batch whose IDs and canonical event content match existing records succeeds without duplicate rows. Reusing an ID with different content, or mixing old and new event IDs in a retry batch, returns `409 EVENT_ID_CONFLICT`. A batch is atomic; parent events must be persisted already or precede their child in the same batch.

### Limits and pagination

- API request bodies are limited to 64 KiB based on bytes actually received (not only `Content-Length`); oversized event-ingest requests mark the addressed trace partial when the trace ID is available.
- Maximum 10 events per batch; maximum normalized, redacted event envelope 4 KiB; requests exceeding either limit are rejected before event writes.
- Maximum 10,000 events per trace. An append that would exceed the cap commits a signed `partial` state before returning `413 TRACE_EVENT_LIMIT`; the trace remains readable and verifiable as partial.
- Trace-list pages contain at most 100 traces and always return a continuation cursor when more results exist. Event/detail/export pages contain at most 100 events and return a continuation cursor/sequence; no endpoint silently truncates a trace.
- Invalid page cursors are `422 VALIDATION_ERROR`.

### Privacy and capture defaults

1. `content_mode` defaults to `metadata_only`; SDKs omit `input` and `output` before buffering or transmission in that mode, and the API drops them before persistence. `opt_in` is required to retain them.
2. Before persistence, recursively redact values under secret-like keys (`authorization`, `api_key`, `token`, `password`, `secret`, `cookie`, `set-cookie`, session credentials, `csrf`, and equivalent case-insensitive names) in manifest metadata, event attributes, error, input, and output; also redact recognizable bearer/API-key strings in all string values. This is defense in depth, not comprehensive PII detection; content capture remains an explicit developer responsibility and the UI must say so.
3. Metadata-only capture is the default. SDK capture failures are fail-open for the host application; report/mark partial where transport permits. Strict capture is not the default.
4. Narration is later, on-demand text only, previewed and consented per trace before any external request. Provider keys are environment/session-only. Narration is a separately labeled derived artifact, cites source event IDs, and never modifies signed events or decisions. TTS is out of scope.

### API, auth, retention, and deletion

Additive route set:

- `POST /api/v1/debug/traces` — create a trace manifest.
- `POST /api/v1/debug/traces/{trace_id}/events` — append an atomic, idempotent event batch.
- `POST /api/v1/debug/traces/{trace_id}/complete` — set completion and capture status.
- `GET /api/v1/debug/traces` — paginated list, optionally filtered by project.
- `GET /api/v1/debug/traces/{trace_id}` — manifest and one event page.
- `GET /api/v1/debug/traces/{trace_id}/export` — paginated export; clients follow cursors to obtain the full trace.
- `GET /api/v1/debug/traces/{trace_id}/verify` — read-only integrity/completeness result.
- `DELETE /api/v1/debug/traces/{trace_id}` — delete the whole trace and its events; no individual event deletion.

Every route uses the existing `_check_admin_token` behavior and RFC 9457-style error envelope. Do not weaken legacy auth. When the app directly receives a non-loopback connection, access requires `Authorization: Bearer <TRUSTCHAIN_API_TOKEN>`; when a token is configured, loopback requests also require it. Any reverse-proxy, tunnel, or forwarded deployment must set `TRUSTCHAIN_API_TOKEN`, restrict the upstream network, and avoid trusting spoofable forwarding headers; the current helper evaluates the direct peer address. The TS SDK's explicit `apiToken`/environment configuration must forward the bearer token to remote endpoints; the token is never persisted or logged. MVP is a trusted single-operator self-hosted deployment, not multi-tenant isolation: project IDs are organizational metadata, not authorization boundaries. Do not expose it to an untrusted shared network.

There is no automatic TTL/retention deletion in the local-first MVP. Operators explicitly delete a complete trace through the authenticated endpoint or manage the local database. The endpoint performs logical deletion of only generic debug-trace rows; it does not promise secure physical erasure from SQLite WAL pages, filesystem snapshots, or backups. Operators own volume/WAL checkpoint and backup retention policy. Deleting a trace never touches legacy decision/agent-run tables. A deleted trace can no longer be verified, so deletion is a documented operator action.

The service uses the existing `TRUSTCHAIN_HMAC_KEY` environment secret and Python canonicalization primitives after parity tests; missing/malformed keys fail closed for signed trace creation/append/verify. No key is placed in SDK configuration files, traces, logs, or responses.

## Consequences

- Generic capture is additive and can be disabled without changing legacy decisions, runs, MCP, CLI, or viewer contracts.
- Additive SQLite tables are created idempotently at startup. Existing rows and legacy chain bytes are not rewritten. Migration tests must compare old row counts and verification results before/after.
- Auth is a shared operator token, not tenant auth. Remote deployments must be private/trusted until a separate multi-tenant security design is approved.
- Built-in redaction catches common secret forms, not all sensitive content; metadata-only is safer and remains the default.
- The feature remains unshipped until fresh/pre-existing DB, SDK behavior, browser playback, and legacy regression gates pass.

## Alternatives considered

- **Repurpose policy-enforced agent runs:** rejected because passive observation must not invoke gates or alter existing records.
- **Use a third-party observability backend as the source of truth:** rejected for MVP because it adds network/privacy/runtime dependencies and does not provide Docket's local integrity contract.
- **Re-execute recorded workflows during playback:** rejected because it can repeat side effects and cannot guarantee the same environment.
- **Automatic cloud narration or TTS:** rejected; narration is optional, derived, externally consented text only in a later increment.
