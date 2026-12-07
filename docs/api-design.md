# Docket — API Design

**Status:** normative for the HTTP contract.
**Base URL:** `http://127.0.0.1:8000` (localhost only).
**Storage contract:** `schema.md`. **Stack:** `techstack.md`.

---

## 1. Conventions

| Rule | Value |
|---|---|
| API prefix | `/api/v1` — except `GET /`, which serves the viewer |
| Format | JSON, UTF-8, `snake_case` |
| Timestamps | ISO 8601 with `+05:30`, e.g. `2026-12-02T21:00:00+05:30` |
| Money | integer **paise** (`₹1 = 100`) |
| IDs | `C-####`, `B-####`, `ev_####`, `tr_YYYYMMDD_<slug>_<nnn>` |
| Booleans | JSON `true` / `false` (DB uses 0/1) |
| Auth | Legacy viewer routes retain their current behavior; all `/api/v1/debug/traces` routes use `_check_admin_token`. Non-loopback and reverse-proxy/tunnel deployments require `TRUSTCHAIN_API_TOKEN`. |
| CORS | none — viewer is same-origin |
| Compression | none |
| Rate limiting | none |
| Idempotency | decisions are never idempotent; outcomes are one-shot per trace |
| Errors | RFC 9457-style `application/problem+json` |

### Error envelope

```json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "No trace with id tr_20261202_missing_001",
  "code": "TRACE_NOT_FOUND",
  "instance": "/api/v1/trace/tr_20261202_missing_001.json"
}
```

| `code` | HTTP | When |
|---|---|---|
| `CASE_NOT_FOUND` | 404 | Unknown `case_id` / case id |
| `TRACE_NOT_FOUND` | 404 | Unknown `trace_id` |
| `OUTCOME_ALREADY_RECORDED` | 409 | Second outcome for the same trace |
| `RULE_INGEST_DISABLED` | 409 | Runtime mutation of the canonical RBI corpus is rejected |
| `NO_PREDICTION` | 409 | Trace has `outcome.predicted = "no_prediction"` (human review), so there is no forecast to score |
| `ACTUAL_INVALID` | 422 | `actual` not in the four allowed values |
| `VALIDATION_ERROR` | 422 | Pydantic request validation |
| `HMAC_KEY_MISSING` | 500 | `TRUSTCHAIN_HMAC_KEY` not set |
| `INTERNAL_ERROR` | 500 | Unhandled exception |

### Enumerations (exact strings)

| Enum | Values |
|---|---|
| `proposed_action` | `outbound_call`, `whatsapp_message`, `sms`, `in_person_visit`, `demand_notice` |
| `final_action` | `outbound_call`, `whatsapp_message`, `sms`, `in_person_visit`, `demand_notice`, `human_review`, `no_action` |
| `route` | `act`, `verify_and_nudge`, `escalate_human` |
| `band` | `low` `[0, 50)`, `medium` `[50, 75)`, `high` `[75, 100]` — half-open, so 50 is medium and 75 is high |
| `actual` | `paid`, `no_response`, `promise_broken`, `dispute_upheld` |
| `conflict.type` | semantic pair: `ledger_vs_note`, `ledger_vs_borrower`, `balance_delta`, `consent_vs_distress`, `policy_vs_adjuster` |
| `conflict.flag` | `CONFLICTING`, `PENDING_SETTLEMENT`, `MINOR_DRIFT`, `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE` |
| `conflict.severity` | `hard`, `soft` |
| `conflict.resolution` | `flagged_for_human`, `soft_pause_4h`, `blocked_automated_demand`, `blocked_outreach` |
| `attribution_reason` | `conflict`, `stale`, `ablation` |

**Conflict severity (exact):**

A conflict is **hard** if any of these is true; otherwise it is **soft**:

1. `flag = BALANCE_MISMATCH`
2. `flag = DISTRESS_OVERRIDE`
3. `flag = CONFLICTING`, `tier_delta = 0`, and `highest_tier <= 2`

`tier_delta` is the absolute difference between the highest and lowest `trust_tier` among the conflict's nodes. `PENDING_SETTLEMENT` and `MINOR_DRIFT` are always soft; `BALANCE_MISMATCH` and `DISTRESS_OVERRIDE` are always hard.

**Routing precedence (exact):**

1. Any **hard** conflict → `escalate_human`, regardless of score; `final_action` is `human_review` or `no_action`.
2. Any **soft** conflict → route by band, but **never `act`**: `C_final ≥ 75` → `verify_and_nudge`; `50 ≤ C_final < 75` → `verify_and_nudge`; `< 50` → `escalate_human`.
3. No conflict → `C_final ≥ 75` → `act`; `50 ≤ C_final < 75` → `verify_and_nudge`; `< 50` → `escalate_human`.

**Routing invariants:** any conflict → `route != act`; `route = escalate_human` → `final_action` is `human_review` or `no_action`; `policy_check.blocked = true` → `route != act`. `resolution` is the conflict disposition, not a second route; `route` is authoritative.

---

## 2. Endpoint map

The PRD says "6 endpoints"; the list actually defines **7 routes** because the last bullet contains both `GET /` and `GET /api/v1/health`. F7/Beat 3 adds the calibration read; this remediation also adds independent outcome verification.

| # | Method | Path | Purpose | LLM? |
|---|---|---|---|---|
| 1 | POST | `/api/v1/decisions/run` | Run the full pipeline, write a trace | conditional |
| 2 | GET | `/api/v1/trace/{trace_id}.json` | Export the full trace | no |
| 3 | GET | `/api/v1/trace/{trace_id}/verify` | Verify the hash chain + head anchor | no |
| 4 | POST | `/api/v1/outcomes` | Record actual outcome, update calibration | no |
| 5 | GET | `/api/v1/cases/{id}` | Case + evidence + consent | no |
| 6 | GET | `/` | Static trace viewer | no |
| 7 | GET | `/api/v1/health` | Liveness + dependency status | no |
| 8 | GET | `/api/v1/calibration` | Signed-event-derived reliability table + persona buckets | no |
| 9 | GET | `/api/v1/outcomes/{trace_id}/verify` | Verify the signed outcome event chain independently | no |
| 10 | POST | `/api/v1/traces/{trace_id}/ask` | Text-only Q&A about one recorded trace, cited and audited | conditional |

Generic debug trace routes are defined in §15. The ask endpoint is defined in §16.

---

## 3. Pipeline behind `POST /api/v1/decisions/run`

Fixed order — each stage is deterministic except stage 5:

1. Load `cases` + `evidence_items` + `consent_ledger` → evidence graph.
2. Conflict detector (4 checks) → `conflicts[]`.
3. Confidence engine → `confidence{prior, posterior, band, missing_fields, route}`.
4. Policy mask → `policy_check{blocked, final_action, rule_ids[]}`. If blocked, **skip stage 5** and use the compliant template.
5. RAG retrieve → selected-provider JSON draft (Groq is the default online provider; Ollama remains selectable) → deterministic citation gate. Provider failure uses the deterministic template; gate refusal records its refusal result and also uses the template.
6. Build trace payload → HMAC block → insert `traces` row → update `__head__` anchor.

**Citation gate (deterministic, before any message leaves):**

1. Every `cited_rule_ids` entry must be a non-empty subset of the rule IDs RAG actually retrieved for this turn.
2. Regex `waive|waiver|forgive|zero interest|settle for \d+%` is refused **unless** a Tier-1 `approved_waiver_token` exists in the evidence graph.
3. A refusal logs `REFUSED: UNGROUNDED_WAIVER_CLAIM` or `REFUSED: UNGROUNDED_RULE_ID`, sets `final_action = human_review` for a waiver claim, and falls back to a pre-approved template for other refusals.
4. Gate time is measured separately and must stay **< 2 ms**.

The LLM never decides, blocks, approves, scores, or sets confidence.

---

## 4. `POST /api/v1/decisions/run`

### Request

```json
{
  "case_id": "C-1042",
  "proposed_action": "outbound_call",
  "context_time": "2026-12-02T21:00:00+05:30"
}
```

| Field | Type | Required | Rules |
|---|---|---|---|
| `case_id` | string | yes | 1–64 chars, must exist |
| `proposed_action` | enum | yes | see `proposed_action` |
| `context_time` | string (ISO 8601, tz-aware) | yes | the "now" the mask evaluates; `+05:30` required |

### Response `200 OK`

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "case_id": "C-1042",
  "blocked": true,
  "route": "verify_and_nudge",
  "confidence": {"prior": 70, "posterior": 50, "final": 62, "band": "medium"},
  "conflict_count": 1,
  "policy": {
    "blocked": true,
    "final_action": "whatsapp_message",
    "scheduled_for": "2026-12-03T09:00:00+05:30",
    "rule_ids": ["RBI/2026-27/223:454Y(4)"]
  },
  "citation_gate_passed": true,
  "citation_gate_result": "passed",
  "e2e_ms": 0.0,
  "telemetry": {"provider": "groq", "model": "configured-model", "prompt_tokens": null, "completion_tokens": null, "e2e_ms": 0.0},
  "trace_url": "/api/v1/trace/tr_20261202_c1042_001.json"
}
```

| Field | Type | Notes |
|---|---|---|
| `trace_id` | string | New row in `traces`, `seq = N+1` |
| `blocked` | bool | `policy_check.blocked` |
| `route` | enum | `confidence.route` |
| `confidence.prior` | int 0–100 | `C_prior` |
| `confidence.posterior` | int 0–100 | `round(100 × Beta_Posterior)` |
| `confidence.final` | int 0–100 | `round(0.60·prior + 0.40·posterior_component)`, where `posterior_component = 100 × Beta_Posterior` |
| `conflict_count` | int | `len(conflicts)` |
| `policy.final_action` | enum | what will actually happen |
| `policy.scheduled_for` | ISO string \| null | additive convenience field; absent when `final_action` is immediate |
| `policy.rule_ids` | string[] | rule IDs from the 26-rule corpus only |
| `citation_gate_passed` | bool | `true` when no LLM was called (template path) or the gate passed |
| `citation_gate_result` | enum | `not_run`, `passed`, `REFUSED: UNGROUNDED_WAIVER_CLAIM`, `REFUSED: UNGROUNDED_RULE_ID`. Mirrors `reasoning_path.gate_result` in the trace. |
| `e2e_ms` | float | measured with `time.perf_counter()`; pipeline time excludes the separate signing span |
| `telemetry` | object | provider, model, nullable provider-reported prompt/completion tokens, and measured pipeline time; additive on the run response |
| `trace_url` | string | relative URL of the export |

**`final` is derivable, not a second source of truth.** The signed trace stores `prior` and `posterior`; every read recomputes `final` with the same function. `predicted_p = final / 100` when an outcome is recorded.

### Errors
`404 CASE_NOT_FOUND` · `422 VALIDATION_ERROR` · `500 HMAC_KEY_MISSING` · `500 INTERNAL_ERROR`

### Side effects
- Inserts exactly one `traces` row.
- Updates the `__head__` anchor row.
- No `outcomes` row.

### Budget
Policy-mask path: zero provider calls and the existing `< 200 ms` acceptance. Full provider-path latency is measured by provider/model and environment; there is no unverified fixed latency promise.

---

## 5. `GET /api/v1/trace/{trace_id}.json`

Returns the stored trace with `integrity` and the current `outcome` merged at read time.

### Response `200 OK`

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "borrower_id": "B-1042",
  "schema_version": "trustchain.v1",
  "evidence": [
    {"id": "ev_1", "field": "missed_emis", "value": 2, "source": "core_ledger", "trust_tier": 1, "ts": "2026-12-02T18:00:00+05:30"}
  ],
  "conflicts": [
    {"id": "cf_1", "type": "ledger_vs_note", "flag": "CONFLICTING", "nodes": ["ev_2", "ev_3"], "tier_delta": 2, "severity": "soft", "resolution": "flagged_for_human", "penalty": 18}
  ],
  "confidence": {"prior": 70, "posterior": 50, "final": 62, "band": "medium", "missing_fields": ["after_hours_consent"], "route": "verify_and_nudge"},
  "policy_check": {"proposed_action": "outbound_call", "blocked": true, "final_action": "whatsapp_message", "rule_ids": ["RBI/2026-27/223:454Y(4)"], "citation_gate_passed": true},
  "reasoning_path": {"scorer_reason_codes": ["2_missed_emis", "prior_partial_pay"], "llm_summary": "...", "cited_rules": ["RBI/2026-27/223:454Y(4)"], "gate_result": "passed", "refusal_rule_ids": [], "retrieval": {"mode": "hybrid_rrf", "sparse_top": ["RBI/2026-27/223:454Y(4)", "RBI/2026-27/223:454Y(8)"], "dense_top": ["RBI/2026-27/223:454Y(4)", "RBI/2026-27/223:454Y(6)"], "fused_top": ["RBI/2026-27/223:454Y(4)", "RBI/2026-27/223:454Y(8)", "RBI/2026-27/223:454Y(6)"], "reranked_top": ["RBI/2026-27/223:454Y(4)", "RBI/2026-27/223:454Y(8)", "RBI/2026-27/223:454Y(6)"], "scores": {"RBI/2026-27/223:454Y(4)": 0.91}}},
  "outcome": {"predicted": "pay_within_48h", "actual": null, "brier_error": null, "attributed_node": null},
  "telemetry": {"provider": "groq", "model": "configured-model", "prompt_tokens": null, "completion_tokens": null, "e2e_ms": 0.0},
  "integrity": {"prev_hash": "a9f1…", "hmac_sha256": "8c3e…", "verified": true}
}
```

- **11 top-level keys** (the PRD's "7-key" name refers to the 7 signed sections; the envelope adds 4).
- `evidence[]` is the decision-time snapshot, not a live join.
- `conflicts[]` entries carry derived `tier_delta` and `severity` so the viewer can show why a conflict escalated or only paused; `route` remains the single authority.
- `outcome.actual` is `null` until `POST /api/v1/outcomes`.
- `integrity.verified` is computed on read and never signed.
- `confidence` has **no `final` subkey** in the signed payload; `GET` adds `final = round(0.60 × prior + 0.40 × posterior)` at read time (schema S14), so the viewer never recomputes it differently. The run response returns the same value.
- `reasoning_path.gate_result` carries `not_run` / `passed` / `REFUSED: …`; `refusal_rule_ids` carries the waiver citations when refused.
- `reasoning_path.retrieval` is optional and additive: Phase A mode is `hybrid_rrf` with `sparse_top`, `dense_top`, `fused_top`, `reranked_top` (same as fused_top in Phase A), and `scores` (RRF scores). V2 adds FlashRank scores and policy rerank. It is signed with `reasoning_path` but never changes routing.
- `Content-Type: application/json`.

### Errors
`404 TRACE_NOT_FOUND`

---

## 6. `GET /api/v1/trace/{trace_id}/verify`

### Response `200 OK` (both valid and invalid chains)

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "verified": false,
  "blocks_checked": 7,
  "broken_at": 5,
  "reason": "hash_mismatch",
  "head_hash_match": false,
  "expected_head_hash": "9d2c…",
  "actual_head_hash": "71ab…",
  "checked_at": "2026-12-02T21:30:00+05:30"
}
```

| Field | Type | Notes |
|---|---|---|
| `verified` | bool | true only if every link and the anchor match |
| `blocks_checked` | int | decision blocks walked |
| `broken_at` | int \| null | first `seq` that fails |
| `reason` | enum \| null | `hash_mismatch`, `prev_hash_mismatch`, `seq_gap`, `head_truncated`, `anchor_mismatch`, `anchor_missing`, `empty_chain`, `ok` |
| `head_hash_match` | bool | anchor comparison result |
| `expected_head_hash` | string | value stored in `__head__` |
| `actual_head_hash` | string | recomputed from the highest block |

A `404` is only for an unknown `trace_id`; a tampered chain returns **200** with `verified: false` so the viewer can render the red state.

### Errors
`404 TRACE_NOT_FOUND`

---

## 7. `POST /api/v1/outcomes`

### Request

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "actual": "paid",
  "notes": "Synthetic example note",
  "actor_assertion": "demo-operator"
}
```

| Field | Type | Required | Rules |
|---|---|---|---|
| `trace_id` | string | yes | must exist |
| `actual` | enum | yes | `paid` / `no_response` / `promise_broken` / `dispute_upheld` |
| `notes` | string | no | ≤ 500 chars, synthetic only |
| `actor_assertion` | string | no | ≤ 128 chars; signed as a client assertion, **not authenticated identity** |

### Response `200 OK`

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "recorded": true,
  "integrity": {"verified": true, "status": "verified", "actor_authenticated": false},
  "actual": "paid",
  "success": true,
  "brier_error": 0.1444,
  "bucket": {
    "persona": "salaried",
    "action": "whatsapp_message",
    "alpha": 3.0,
    "beta": 2.0,
    "posterior": 0.6,
    "n": 1
  },
  "attribution": {"attributed_node": null, "reason": null}
}
```

### Behaviour
1. Look up the trace; recompute `final = round(0.60 × prior + 0.40 × posterior)` from `confidence.prior` / `confidence.posterior` (schema S14), and read `final_action`.
2. If `outcome.predicted == "no_prediction"`, return `409 NO_PREDICTION` — there is no forecast to score.
3. `success = 1` in the DB iff `actual == "paid"`; the API returns it as JSON `true`/`false`.
4. `predicted_success = 1` iff `outcome.predicted == "pay_within_48h"`; `predicted_p = final / 100`; `brier_error = (predicted_p − success)²`.
5. If the decision chain or existing outcome chain fails verification, refuse the write. Otherwise, in one SQLite transaction, insert the compatibility `outcomes` projection and append a signed event bound to the decision trace ID/HMAC, outcome values, persona/action/band, attribution, timestamp, source route, and optional unauthenticated actor assertion; refresh the outcome-chain head.
6. Calibration buckets and Brier metrics are derived from verified signed events. Legacy `calibration_buckets` rows are not trusted as decision-feedback inputs; old outcome rows remain visible but are reported as unverified and excluded from calibration.

### Errors
`404 TRACE_NOT_FOUND` · `409 OUTCOME_ALREADY_RECORDED` · `409 NO_PREDICTION` · `409 DECISION_INTEGRITY_INVALID` · `409 OUTCOME_CHAIN_INVALID` · `422 ACTUAL_INVALID` · `422 VALIDATION_ERROR`

### Side effects
One `outcomes` compatibility row and one signed `outcome_events` event/head update. The decision trace is **not** rewritten. `/api/v1/calibration` and the legacy decision posterior are derived from verified events rather than mutable bucket rows.

---

## 8. `GET /api/v1/outcomes/{trace_id}/verify`

Verifies the outcome event and its global HMAC chain independently of `GET /api/v1/trace/{trace_id}/verify`. A legacy outcome without a signed event returns `verified: false`, `status: legacy_unverified`; a trace with no outcome returns `status: not_recorded`. `actor_authenticated` is always false.

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "verified": true,
  "status": "verified",
  "reason": "ok",
  "events_checked": 1,
  "chain_verified": true,
  "actor_authenticated": false
}
```

A broken outcome chain returns HTTP 200 with `verified: false` and a reason (verification is read-only). Unknown decision IDs return `404 TRACE_NOT_FOUND`.

---

## 9. `GET /api/v1/calibration`

**Required by F7 and Beat 3 (the calibration table), but absent from the PRD endpoint list — see Gap G8.**

Returns the 3-bin reliability table plus every persona bucket, so the viewer can show prior vs posterior without SQL access.

### Response `200 OK` (before any outcomes)

```json
{
  "table": {
    "bins": [
      {"band": "low",    "range": "[0,50)",   "n": 0, "mean_predicted": null, "observed_rate": null, "brier": null},
      {"band": "medium", "range": "[50,75)",  "n": 0, "mean_predicted": null, "observed_rate": null, "brier": null},
      {"band": "high",   "range": "[75,100]", "n": 0, "mean_predicted": null, "observed_rate": null, "brier": null}
    ],
    "brier_score": null,
    "n": 0
  },
  "buckets": [],
  "integrity": {"verified": true, "signed_outcomes": 0, "legacy_unverified_outcomes": 0, "reason": "empty_chain"},
  "updated_at": "2026-12-02T21:30:00+05:30"
}
```

For non-empty results, these fields contain aggregates over verified signed outcome events only. Do not insert modeled sample values here; cite a measured run with its sample count and conditions if an example is needed. Before any verified outcome exists, `brier_score` is `null`, not `0.0`, and the viewer displays **Not reported**.

| Field | Notes |
|---|---|
| `bins[].range` | String interval, half-open except the last: `"[0,50)"`, `"[50,75)"`, `"[75,100]"` |
| `mean_predicted` | Mean `predicted_p` in the bin |
| `observed_rate` | Mean `success` in the bin |
| `brier` | Mean `(predicted_p − success)²` in the bin |
| `brier_score` | Mean over verified outcomes; `null` when no verified outcome is available |
| `buckets[]` | Recomputed from verified signed events; `posterior = alpha / (alpha + beta)` |
| `integrity` | Chain status and signed/legacy outcome counts. Legacy rows are excluded from metrics. |

Before any outcome exists, `table.n = 0`, every bin is empty (`n: 0`, `null` rates), and `buckets` may be empty. The viewer must render that as an empty state, not an error.

### Errors
`409 OUTCOME_CHAIN_INVALID` when the outcome or linked decision chain fails verification; `500 HMAC_KEY_MISSING` when verification cannot run without the environment key.

---

## 10. `GET /api/v1/cases/{id}`

### Response `200 OK`

```json
{
  "case": {
    "id": "C-1042",
    "borrower_id": "B-1042",
    "display_name": "borrower_03 (synthetic)",
    "persona": "salaried",
    "domain": "loan_recovery",
    "loan_type": "personal_loan",
    "outstanding_paise": 1840000,
    "overdue_paise": 92000,
    "missed_emis": 2,
    "dpd": 41,
    "dnd": false,
    "grievance_status": "none",
    "crm_status": "ACTIVE_FOLLOWUP",
    "data_label": "SYNTHETIC",
    "created_at": "2026-12-02T10:00:00+05:30"
  },
  "evidence": [
    {"id": "ev_1", "field": "missed_emis", "value": 2, "source": "core_ledger", "trust_tier": 1, "ts": "2026-12-02T18:00:00+05:30", "is_verified": true}
  ],
  "consent": [
    {"id": "cs_1", "purpose": "after_hours_contact", "channel": "call", "granted": false, "granted_at": null, "expires_at": null}
  ],
  "latest_trace_id": "tr_20261202_c1042_001",
  "latest_outcome": {"actual": "paid", "brier_error": 0.1444}
}
```

- `evidence[]` sorted by `trust_tier ASC, ts ASC`.
- `consent[]` sorted by `created_at DESC`.
- `latest_trace_id` / `latest_outcome` are `null` when absent.

### Errors
`404 CASE_NOT_FOUND`

---

## 11. `GET /`

Serves `app/static/viewer.html` with `Content-Type: text/html; charset=utf-8`.

- One page, vanilla JS, same-origin `fetch()` to the endpoints above.
- No CDN assets.
- Demo case buttons are bound to the three seeded demo case IDs. There is no case-list endpoint (Gap G1).

---

## 12. `GET /api/v1/health`

### Response `200 OK`

```json
{
  "status": "ok",
  "db": "ok",
  "schema_version": "trustchain.v1",
  "hmac_key_loaded": true,
  "ollama": {"reachable": true, "model": "qwen2.5:1.5b"},
  "cloud_llm": {"configured": true, "provider": "groq", "model": "configured-model"},
  "providers": [{"provider": "groq", "mode": "online", "model": "configured-model", "ready": true}],
  "rag_mode": "hybrid_rrf",
  "time": "2026-12-02T21:30:00+05:30"
}
```

| Field | Notes |
|---|---|
| `status` | `ok` / `degraded` |
| `db` | `ok` / `error` |
| `hmac_key_loaded` | never returns the key |
| `ollama.reachable` | probe with 1 s timeout; `degraded` does **not** fail the request |
| `cloud_llm` | selected configured cloud provider/model; never returns credentials |
| `providers` | configured online providers, local Ollama readiness, and deterministic-template availability |
| `rag_mode` | `hybrid_rrf`, `bm25_only`, `keyword_only` |

Returns `503` only when the SQLite database cannot be opened. A provider being down is not fatal; the deterministic template path remains available. A Groq request sends the synthetic case summary and retrieved public rule text outside the local process; do not use real borrower data on this path.

---

## 13. Cross-cutting behaviour

| Topic | Contract |
|---|---|
| Ordering | `POST /decisions/run` is synchronous; the response is only sent after the trace block is committed. |
| Atomicity | Decision insert + decision anchor, and outcome projection + signed outcome event + outcome head each happen atomically in SQLite. |
| Concurrency | Single process, SQLite serialises writes. A second outcome for the same trace loses the race and gets `409`. |
| Chain scope | Decision blocks and post-decision outcome events use separate HMAC chains and verification results. Legacy outcomes without events are readable but unverified and excluded from calibration. |
| Signed bytes | `POST /decisions/run` stores canonical `payload_json`; `verify` hashes those exact bytes (schema S9). |
| HMAC key | App starts without it; `/health` reports `hmac_key_loaded: false`; chain verification, decision signing, and outcome recording require `TRUSTCHAIN_HMAC_KEY`. |
| Time zone | `context_time` is converted to IST before any mask/conflict comparison; responses are IST. |
| No leakage | Responses never include `TRUSTCHAIN_HMAC_KEY`, full file paths, or stack traces. |
| Determinism | Same case + same context_time + same DB state → same decision, same conflicts, same confidence. Only `telemetry` timing varies. |
| Validation | Pydantic v2 models; unknown fields rejected (`extra="forbid"`). |
| Max body | 64 KiB based on actual received bytes for all `/api/` requests; chunked requests are bounded too. |
| Headers | API: `Cache-Control: no-store`. Viewer: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. Generic debug endpoints require bearer auth when configured. |

---

## 14. Gaps and decisions (surface these in `../requirements/design.md`)

| ID | Gap | Locked decision |
|---|---|---|
| G1 | PRD lists `GET /cases/{id}` but no `GET /cases`, so the viewer cannot discover cases. | Viewer hardcodes the 3 seeded demo case IDs. Add a list route only if you approve it (it would be the 9th route). |
| G2 | `policy_check.scheduled_for` is not in the PRD's subkey list. | Added as an **optional additive** field; the five required subkeys are unchanged. |
| G3 | PRD says "6 endpoints" but defines 7 routes, and F7 needs an 8th. | Treat 7 as the PRD baseline; calibration is route 8 (G8). |
| G4 | `/trace/{id}.json` vs `/api/v1/trace/{trace_id}.json` appear in different sections. | Use the prefixed path above; `trace_url` always returns it. |
| G5 | Routing says "any conflict → escalate" but the C-0003 conflict case is specified as `verify_and_nudge`. | **Resolved and locked (D2):** hard = `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`, or `CONFLICTING` with `tier_delta = 0` and `highest_tier <= 2`; soft = all other conflicts. Any conflict blocks `act`; soft caps at `verify_and_nudge`; hard escalates. C-0003 is Tier 1 vs Tier 3 → soft. |
| G6 | `actual` is 4-valued but Beta-Binomial is binary. | `paid = 1`, all others `= 0` (schema S7). |
| G7 | Outcomes arrive after signing. | Resolved with the additive signed `outcome_events` chain; the decision block remains immutable and outcome verification is separate (schema S5/S12). Legacy rows remain unverified. |
| G8 | F7/Beat 3 needs the calibration table, but no PRD endpoint returns it. | `GET /api/v1/calibration` exposes the signed-event-derived calibration table; the separate outcome-verification route is additive. |
| G9 | The viewer cannot trigger a decision without a control surface. | The viewer may POST `/decisions/run` from the demo-case buttons; the CLI path (`demo.sh`) stays authoritative. |
| G10 | Insurance case has no RBI rules. | Mask no-ops for `domain = insurance_claim`; conflict checks run on mapped fields. See `rubric-coverage.md` D9. |
| G11 | The trace has `outcome.predicted` but no rule maps route/action → predicted label. | **Locked (D15):** automated contact (`whatsapp_message`, `sms`, `outbound_call`) → `pay_within_48h`; `human_review`, `no_action`, `in_person_visit`, `demand_notice` → `no_prediction`. |
| G12 | Conflict penalties are shown (18) but not defined in the PRD. | **Locked (D16):** `CONFLICTING` 18, `PENDING_SETTLEMENT` 0, `MINOR_DRIFT` 5, `BALANCE_MISMATCH` 20, `DISTRESS_OVERRIDE` 25. `../requirements/design.md §3.4`; code must not invent a second table. |
| G13 | Weekly contact cap and freshness TTLs are named but not valued. | **Locked (D17):** cap 3 contacts / 7 days; 24 h money/payment status, 720 h consent, 168 h contact event, 72 h generic. `../requirements/design.md §3.3`. |
| G14 | F3 says “diff < ₹10 **or** < 1 % → MINOR_DRIFT; ≥ ₹10 **or** > 1 % → BALANCE_MISMATCH”, which overlaps (a ₹5 diff can be > 1 %). | **Locked (D18):** minor only when **both** are below threshold; mismatch when **either** is at/above. The ₹5 fixture is minor. |
| G15 | F4 names `Completeness`, `Agreement`, `Freshness`, and a “0.85 vs 0.15” disagreement penalty but never defines them. | **Locked (D19):** `../requirements/design.md §3` defines all four, the weighted-median Agreement, the TTL table and the strong-signal route. The build must not guess. |
| G16 | Dense-only retrieval is too weak to differentiate. | **Locked (D20):** Phase A: `bm25s` + FastEmbed + RRF (k=60) top-5; V2 adds FlashRank + deterministic policy reranker after benchmark. RAGAS dev-only. `../requirements/design.md` §4. |

---

## 15. Generic AI debug traces (`trustchain.debug.v1`)

This additive API family is independent of decision traces and policy-enforced agent runs. Contract authority: `adr/0001-domain-agnostic-debug-traces.md`. All routes use `_check_admin_token`, RFC 9457-style errors, and `Cache-Control: no-store`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/debug/traces` | Create an immutable trace manifest. Requires `Idempotency-Key` (1–80 printable ASCII chars), scoped by `project_id`; identical retries return the original trace, changed bodies return `409 IDEMPOTENCY_KEY_CONFLICT`. |
| POST | `/api/v1/debug/traces/{trace_id}/events` | Append an ordered, atomic batch of 1–10 events. Stable event IDs make exact batch retries idempotent. |
| POST | `/api/v1/debug/traces/{trace_id}/complete` | Close capture as `complete`, `partial`, or `failed`. |
| GET | `/api/v1/debug/traces` | Paginated list, optional `project_id`, `limit` 1–100 and opaque `cursor`. |
| GET | `/api/v1/debug/traces/{trace_id}` | Trace manifest/state plus event page (`after_seq`, `limit` 1–100, `next_after_seq`). |
| GET | `/api/v1/debug/traces/{trace_id}/export` | Same cursor-based event envelope for complete client-side export; follow pages until `next_after_seq` is null. |
| GET | `/api/v1/debug/traces/{trace_id}/verify` | Verify manifest, state, event order/parents, stored bytes, HMAC links, and head anchor. Reports capture status separately from integrity. |
| DELETE | `/api/v1/debug/traces/{trace_id}` | Authenticated logical deletion of the entire generic trace only; never changes legacy traces/runs. |

Create request fields: `project_id`, `app_name`, timezone-qualified `started_at`, optional `content_mode` (`metadata_only` default or `opt_in`), and optional object `metadata`. Event fields are versioned in ADR 0001: stable `event_id`, optional earlier `parent_event_id`, extensible `kind`, `name`, status, timestamps, measured duration/token values, optional provider/model/error/input/output, and object `attributes`. Unknown fields are rejected.

Limits: 64 KiB actual request bytes; 10 events/batch; 4 KiB canonical redacted event envelope; 10,000 events/trace; 100 events/page. A limit rejection writes no partial batch and marks capture partial when a trace ID is available. No automatic retention TTL. Delete is logical, not secure filesystem erasure; operators own WAL and backup retention.

Privacy: metadata-only mode drops `input`/`output`; opt-in mode retains these fields only after recursive secret redaction (including token/password/API-key, cookie/session, and authorization fields). This is not complete PII detection. All generic endpoints are authenticated using the existing shared operator token. `project_id` is not a tenant authorization boundary; do not expose this MVP to an untrusted shared network.

---

## 16. `POST /api/v1/traces/{trace_id}/ask`

Text-only question answering about **one recorded trace**. The model writes prose with citations; it never decides, blocks, approves, scores, or recommends, and the endpoint performs no writes. Added for the P4 "ask the trace" flow; the viewer's Traces panel is the reference caller.

### Request

```http
POST /api/v1/traces/{trace_id}/ask
Content-Type: application/json

{ "question": "Why did this trace fail?" }
```

`question` is required, 1–500 characters; unknown fields are rejected.

### Response `200 OK`

```json
{
  "trace_id": "dt_8ab316f41df6b0e14f3db7c528be9c62",
  "answer": "The retrieval step errored at [event:demo_evt_014].",
  "citations": { "events": ["demo_evt_014"], "rules": [] },
  "grounded": true,
  "provider": "groq",
  "model": "qwen/qwen3.8-27b",
  "prompt_tokens": 4530,
  "completion_tokens": 221,
  "latency_ms": 942.8
}
```

- `citations` are parsed from the answer text (`[event:<id>]`, `[rule:<rule_id>]`), de-duplicated in order of appearance.
- `grounded` is a deterministic audit, `true` only when at least one citation was made **and** every cited event ID exists in the target trace **and** every cited rule ID exists in the rule corpus (`requirements/05-rbi-guidelines.json` as loaded by the index). A `false` value is a normal, visible outcome; callers must show it as ungrounded rather than hide it.
- `prompt_tokens` / `completion_tokens` are provider-reported and `null` when the provider reports none. `latency_ms` measures the provider call — measured, never modelled.
- `Cache-Control: no-store`.

Trace families: generic debug traces resolve first, then saved decision traces. For debug traces the prompt carries metadata-only event fields (IDs, kind, name, status, timings, provider/model, token counts, error, attributes) and never `input`/`output` content; for decision traces it carries the stored payload minus its integrity MAC. Rule grounding uses the existing hybrid retrieval (top 5 excerpts); the trace JSON is capped at 24 KiB with an explicit truncation marker — never silently truncated. Temperature is 0.

### Errors

| Status | Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | Non-loopback client without the shared operator token, or a wrong bearer token. |
| 404 | `TRACE_NOT_FOUND` | Unknown trace in either family. |
| 422 | `VALIDATION_ERROR` | `question` missing, empty, or over 500 characters; unknown fields. |
| 503 | `INTERNAL_ERROR` | Retrieval index not ready. |
| 503 | `PROVIDER_UNAVAILABLE` | No configured or reachable LLM provider, or the provider call failed. |

### Side effects

None. Read-only selects only — a row-count test proves zero rows are written to any table. No chat history, no memory, no actions, no stored answers. The HMAC key never enters the prompt or logs.
