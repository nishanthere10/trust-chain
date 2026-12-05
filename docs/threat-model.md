# Threat model — local TrustChain trace capture

**Scope:** generic `trustchain.debug.v1` traces, Python/TypeScript SDKs, local viewer, and the interactive RBI RAG reference app. This is a single-operator local/self-hosted MVP threat model, not a third-party security certification.

## Assets

- Application prompts, retrieved documents, generated answers, tool inputs/outputs, and developer metadata.
- TrustChain trace manifests, ordered events, capture status, HMAC key, database, WAL files, backups, and API token.
- Application availability and behavior: trace transport must not normally block or change the host application's result.

## Trust boundaries and actors

- The developer chooses which code is instrumented and which metadata/attributes to send.
- SDK → TrustChain API is an explicit network boundary. The SDK uses the configured endpoint and never contacts a model provider.
- TrustChain process, local SQLite files, HMAC key, and backup media are operator-controlled.
- The shared API token is operator authentication; project/app IDs are labels, **not tenant authorization boundaries**.
- The browser viewer displays recorded data and does not rerun application work.

## Controls

| Threat | Current control | Residual risk / operator action |
|---|---|---|
| Accidental prompt/answer capture | `metadata_only` is the SDK default; input/output are omitted before buffering/transmission and dropped by the API. | Attributes and metadata are developer-supplied and can still contain sensitive content. Review every field before recording. |
| Common secret leakage | Secret-like keys and common bearer/API-key strings are redacted before persistence. | Redaction is defense in depth, not complete PII/secret detection. Do not rely on it instead of data minimization. |
| Trace row edit, reorder, gap, parent mismatch, or truncation | HMAC-signed manifest/state/events, sequence/parent checks, and trace-local head anchor are verified. | HMAC proves stored bytes under the key, not truthfulness, correctness, or completeness of instrumentation. |
| Key theft | Key is read from `TRUSTCHAIN_HMAC_KEY`; SDKs do not sign or persist it. | A compromised host/key can forge new valid records. Protect the environment, host, and backups; rotate using a separately planned migration. |
| API token theft or remote exposure | Protected routes require bearer auth under configured remote conditions. | One shared operator token is not per-project authorization. Keep the service loopback/private, use TLS at a trusted proxy, protect tokens, and never expose an unauthenticated server. |
| SDK outage breaks app work | Capture is fail-open by default; strict capture is opt-in. | A trace can be partial or absent. Check `capture_status`; do not treat it as a transaction log for critical work. |
| Playback repeats a side effect | Viewer playback reads persisted events only. | Replay is descriptive, not a deterministic reconstruction of code/environment. Never infer that a tool was safely rerun. |
| Whole-database rollback | Signed state/head detects many partial rollback/truncation cases. | Replacing the entire database and matching anchor with an older snapshot cannot be detected without an external trusted anchor. |
| Delete leaves physical remnants | Authenticated delete removes generic trace rows logically. | SQLite WAL, filesystem snapshots, and backups may retain bytes. Define volume/WAL checkpoint and backup-retention procedures. |
| Cross-user/project access | Single-operator deployment and shared bearer token. | Multi-tenant isolation is not implemented. Do not use this MVP as an untrusted shared SaaS service. |
| Evaluation metric is misrepresented | Missing metrics are shown as “Not reported”; custom attributes are app-supplied. | TrustChain cannot validate an application metric's unit, provenance, or evaluation design. Record provenance and retain reproducible evaluation data separately. |

## Safe deployment checklist

1. Bind to loopback for local use. For remote use, set `TRUSTCHAIN_API_TOKEN`, use TLS and a trusted/private network, and review proxy configuration.
2. Use a unique, high-entropy HMAC key from the environment; restrict database/key filesystem access and backups.
3. Keep `metadata_only`; allow content only after explicit data review and approval. Do not send real borrower/customer data in the demo.
4. Keep synthetic prompt/answer fixtures separate from public RBI source text. The public source corpus itself is real public text, not synthetic.
5. Monitor partial/failed capture and do not conflate integrity with capture completeness or factual truth.
6. Apply operator-owned retention, backup, WAL, and deletion practices.

## Out of scope

Multi-tenant authorization, secure physical erasure, an external append-only anchor, comprehensive PII discovery, provider-side truth verification, automatic framework instrumentation, and evaluation/judge correctness guarantees.
