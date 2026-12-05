# TrustChain AI — Database Schema

**Status:** normative for storage.
**Authority:** implements `../requirements/01-prd.md` §8 and `../requirements/02-agent-prompt.md` Step 2. PRD wins on conflict.
**Engine:** SQLite 3 via stdlib `sqlite3`. WAL mode. One file. No ORM. Legacy decision schema changes are not destructive; the generic trace tables are additive and created idempotently.
**DDL file:** `app/schema.sql` (`CREATE ... IF NOT EXISTS`). Generic-trace contract: `adr/0001-domain-agnostic-debug-traces.md`.

---

## 1. Invariants

1. The legacy decision tables remain `cases`, `evidence_items`, `consent_ledger`, `traces`, `outcomes`, and `calibration_buckets`; `outcome_events` is an additive signed ledger for post-decision feedback. Existing agent-run tables are separate; generic debugging adds only `debug_traces` and `debug_events` and never repurposes a legacy table.
2. Money is **integer paise** (`INTEGER`). `₹1 = 100`. Never float.
3. Timestamps are **ISO 8601 text with `+05:30`** (IST), e.g. `2026-12-02T21:00:00+05:30`.
4. Booleans are `INTEGER` `0`/`1` with `CHECK` constraints.
5. Structured extras live in `meta_json` (`TEXT`, valid JSON, default `'{}'`) — never as new columns mid-build.
6. `schema.sql` is applied on every startup; `PRAGMA user_version = 1`.
7. `init_db` applies additive `CREATE TABLE/INDEX IF NOT EXISTS` changes idempotently. Do not delete or rewrite existing decision/run data for the generic-trace addition; migration tests verify old rows and signatures remain unchanged.
8. IDs are opaque text: `C-####` case, `B-####` borrower, `ev_####` evidence, `tr_YYYYMMDD_<slug>_<nnn>` trace, `cs_####` consent.
9. Every request carries `context_time`; it is converted to **IST (`+05:30`)** before any mask/conflict comparison. Stored timestamps are always IST.
10. `traces.payload_json` is written **already canonical** (`sort_keys=True`, `separators=(",", ":")`, `ensure_ascii=False`). Verification hashes those exact stored bytes — never a re-serialisation.

---

## 2. PRAGMAs (every connection)

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;
PRAGMA user_version = 1;
```

`db.py` opens one connection per request, sets `row_factory = sqlite3.Row`, and runs the DDL from `schema.sql` once at startup.

---

## 3. DDL

```sql
-- ---------------------------------------------------------------- cases
CREATE TABLE IF NOT EXISTS cases (
    id                       TEXT PRIMARY KEY,
    borrower_id              TEXT NOT NULL,
    display_name             TEXT NOT NULL,
    persona                  TEXT NOT NULL,
    domain                   TEXT NOT NULL DEFAULT 'loan_recovery',
    loan_type                TEXT,
    principal_paise          INTEGER NOT NULL DEFAULT 0 CHECK (principal_paise >= 0),
    outstanding_paise        INTEGER NOT NULL DEFAULT 0 CHECK (outstanding_paise >= 0),
    overdue_paise            INTEGER NOT NULL DEFAULT 0 CHECK (overdue_paise >= 0),
    emi_paise                INTEGER NOT NULL DEFAULT 0 CHECK (emi_paise >= 0),
    missed_emis              INTEGER NOT NULL DEFAULT 0 CHECK (missed_emis >= 0),
    dpd                      INTEGER NOT NULL DEFAULT 0 CHECK (dpd >= 0),
    prior_partial_payments   INTEGER NOT NULL DEFAULT 0 CHECK (prior_partial_payments >= 0),
    dnd                      INTEGER NOT NULL DEFAULT 0 CHECK (dnd IN (0, 1)),
    grievance_status         TEXT NOT NULL DEFAULT 'none'
                             CHECK (grievance_status IN ('none', 'active', 'resolved')),
    crm_status               TEXT NOT NULL DEFAULT 'ACTIVE_FOLLOWUP',
    last_contact_at          TEXT,
    first_visit_notice_at    TEXT,
    data_label               TEXT NOT NULL DEFAULT 'SYNTHETIC',
    created_at               TEXT NOT NULL,
    meta_json                TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_cases_borrower ON cases (borrower_id);
CREATE INDEX IF NOT EXISTS idx_cases_persona  ON cases (persona);
CREATE INDEX IF NOT EXISTS idx_cases_domain   ON cases (domain);

-- --------------------------------------------------------- evidence_items
CREATE TABLE IF NOT EXISTS evidence_items (
    id           TEXT PRIMARY KEY,
    case_id      TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    field        TEXT NOT NULL,
    value_json   TEXT NOT NULL,                 -- JSON scalar/object; JSON null is 'null'
    source       TEXT NOT NULL,
    trust_tier   INTEGER NOT NULL CHECK (trust_tier BETWEEN 1 AND 4),
    ts           TEXT NOT NULL,                 -- when the fact was true at source
    ingested_at  TEXT NOT NULL,                 -- when TrustChain read it
    is_verified  INTEGER NOT NULL DEFAULT 0 CHECK (is_verified IN (0, 1)),
    meta_json    TEXT NOT NULL DEFAULT '{}'     -- e.g. {"ledger_sync_ts": "...", "ttl_hours": 24}
);

CREATE INDEX IF NOT EXISTS idx_evidence_case       ON evidence_items (case_id);
CREATE INDEX IF NOT EXISTS idx_evidence_case_field ON evidence_items (case_id, field);
CREATE INDEX IF NOT EXISTS idx_evidence_source     ON evidence_items (source);
CREATE INDEX IF NOT EXISTS idx_evidence_ts         ON evidence_items (ts);

-- ---------------------------------------------------------- consent_ledger
CREATE TABLE IF NOT EXISTS consent_ledger (
    id          TEXT PRIMARY KEY,
    case_id     TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    purpose     TEXT NOT NULL CHECK (purpose IN (
                    'recovery_contact', 'after_hours_contact',
                    'visit', 'waiver_offer', 'data_processing')),
    channel     TEXT NOT NULL CHECK (channel IN (
                    'call', 'sms', 'whatsapp', 'email', 'visit', 'any')),
    granted     INTEGER NOT NULL CHECK (granted IN (0, 1)),
    granted_at  TEXT,
    expires_at  TEXT,
    evidence_id TEXT REFERENCES evidence_items (id) ON DELETE SET NULL,
    notes       TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_consent_case_purpose ON consent_ledger (case_id, purpose);

-- ---------------------------------------------------------------- traces
-- One row per decision block + one reserved anchor row (seq = 0, trace_id = '__head__').
CREATE TABLE IF NOT EXISTS traces (
    trace_id       TEXT PRIMARY KEY,
    seq            INTEGER NOT NULL UNIQUE,     -- 1..N for decisions, 0 for the anchor
    case_id        TEXT REFERENCES cases (id) ON DELETE SET NULL,
    borrower_id    TEXT,
    schema_version TEXT NOT NULL DEFAULT 'trustchain.v1',
    payload_json   TEXT NOT NULL,               -- canonical signed decision payload
    prev_hash      TEXT NOT NULL,               -- 64 hex chars; GENESIS = 64 zeros
    hmac_sha256    TEXT NOT NULL,               -- block hash, or the anchor value for seq 0
    created_at     TEXT NOT NULL,
    e2e_ms         REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_traces_case_seq ON traces (case_id, seq);
CREATE INDEX IF NOT EXISTS idx_traces_created  ON traces (created_at);

-- --------------------------------------------------------------- outcomes
CREATE TABLE IF NOT EXISTS outcomes (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id           TEXT NOT NULL UNIQUE REFERENCES traces (trace_id) ON DELETE CASCADE,
    case_id            TEXT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    predicted_label    TEXT NOT NULL,
    predicted_p        REAL NOT NULL CHECK (predicted_p >= 0 AND predicted_p <= 1),
    actual             TEXT NOT NULL CHECK (actual IN (
                           'paid', 'no_response', 'promise_broken', 'dispute_upheld')),
    success            INTEGER NOT NULL CHECK (success IN (0, 1)),
    brier_error        REAL NOT NULL CHECK (brier_error >= 0),
    attributed_node    TEXT,
    attribution_reason TEXT CHECK (attribution_reason IN (
                           'conflict', 'stale', 'ablation') OR attribution_reason IS NULL),
    recorded_at        TEXT NOT NULL,
    notes              TEXT
);

CREATE INDEX IF NOT EXISTS idx_outcomes_case ON outcomes (case_id, recorded_at);

-- ------------------------------------------ signed post-decision outcome ledger
CREATE TABLE IF NOT EXISTS outcome_events (
    event_id     TEXT PRIMARY KEY,
    trace_id     TEXT UNIQUE,
    seq          INTEGER NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    prev_hash    TEXT NOT NULL,
    hmac_sha256  TEXT NOT NULL,
    recorded_at  TEXT NOT NULL
);

-- ----------------------------------------------------- calibration_buckets
CREATE TABLE IF NOT EXISTS calibration_buckets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    persona     TEXT NOT NULL,
    action      TEXT NOT NULL,                  -- the final_action actually taken
    alpha       REAL NOT NULL DEFAULT 2.0 CHECK (alpha > 0),
    beta        REAL NOT NULL DEFAULT 2.0 CHECK (beta > 0),
    successes   INTEGER NOT NULL DEFAULT 0 CHECK (successes >= 0),
    failures    INTEGER NOT NULL DEFAULT 0 CHECK (failures >= 0),
    brier_sum   REAL NOT NULL DEFAULT 0,
    brier_n     INTEGER NOT NULL DEFAULT 0 CHECK (brier_n >= 0),
    updated_at  TEXT NOT NULL,
    UNIQUE (persona, action)
);

CREATE INDEX IF NOT EXISTS idx_buckets_persona ON calibration_buckets (persona);
```

---

## 4. Table contracts

### 4.1 `cases`
The case master. One row per borrower case; the insurance second-domain case uses `domain = 'insurance_claim'` with the same columns (unused loan fields stay `0`).

| Column | Type | Meaning |
|---|---|---|
| `id` | TEXT PK | `C-0001` … |
| `borrower_id` | TEXT | `B-1042`; may repeat across cases |
| `display_name` | TEXT | Synthetic name only |
| `persona` | TEXT | Calibration bucket key, e.g. `salaried`, `gig_worker`, `small_business`, `student` |
| `domain` | TEXT | `loan_recovery` (default) or `insurance_claim` |
| `principal_paise` … `emi_paise` | INTEGER | Loan figures in paise |
| `missed_emis`, `dpd`, `prior_partial_payments` | INTEGER | Scorer inputs |
| `dnd` | 0/1 | Do-not-disturb flag read by the mask |
| `grievance_status` | enum | `active` freezes all outreach |
| `crm_status` | TEXT | e.g. `ACTIVE_FOLLOWUP`, `DISTRESS_HOLD` |
| `last_contact_at` | ISO text | Mask contact-cap input |
| `first_visit_notice_at` | ISO text | Mask 1-day visit-notice input |
| `data_label` | TEXT | Always `SYNTHETIC` in this build |
| `meta_json` | JSON | Extra case facts (language, employer, etc.) |

Contact **history** is not a column: individual contact events are `evidence_items` rows with `field = 'contact_event'`. The mask derives the rolling-7-day count from them.

### 4.2 `evidence_items`
Every fact is a typed node: `{id, field, value, source, trust_tier, ts}` plus ingestion metadata.

| Column | Type | Meaning |
|---|---|---|
| `field` | TEXT | Stable vocabulary: `missed_emis`, `dpd`, `outstanding_paise`, `payment_status`, `payment_claim`, `balance_paise`, `after_hours_consent`, `contact_event`, `distress_note`, `approved_waiver_token`, `policy_clause`, `adjuster_note`, `claimant_statement`, … |
| `value_json` | TEXT | JSON-encoded value; read with `json.loads` |
| `source` | TEXT | `core_ledger`, `payment_gateway`, `settlement_feed`, `consent_ledger`, `agent_crm_note`, `borrower_chat`, `borrower_self_report`, `policy_document`, `claims_adjuster_note` |
| `trust_tier` | 1–4 | 1 = core ledger / payment gateway / policy document · 2 = settlement feed / consent ledger · 3 = agent CRM note / adjuster note · 4 = borrower self-report / chat / claimant statement |
| `ts` | ISO text | Source timestamp — the one used for freshness and settlement-lag |
| `ingested_at` | ISO text | Ingest time |
| `is_verified` | 0/1 | Tier-1/2 verified facts; Tier-3/4 default 0 |
| `meta_json` | JSON | `ledger_sync_ts`, `claim_ts`, `ttl_hours`, `balance_paise`, `receipt_id` |

A missing fact is represented explicitly: `field = 'after_hours_consent'`, `value_json = 'null'`, `source = 'consent_ledger'`. That is what makes `missing_fields` first-class.

A Tier-1 `approved_waiver_token` node is the **only** bypass for the citation gate's waiver regex; it must carry `trust_tier = 1` and a verifiable `source`, otherwise the gate refuses.

### 4.3 `consent_ledger`
Consent is an event log, not a boolean on `cases`.

| Column | Meaning |
|---|---|
| `purpose` | `recovery_contact`, `after_hours_contact`, `visit`, `waiver_offer`, `data_processing` |
| `channel` | `call`, `sms`, `whatsapp`, `email`, `visit`, `any` |
| `granted` | 1 granted, 0 refused/revoked |
| `granted_at` / `expires_at` | Window; `NULL` expiry = no expiry |
| `evidence_id` | Optional link to the provenance node that proved consent |

**Active consent** = latest row for `(case_id, purpose, channel)` by `granted_at` / `created_at` has `granted = 1` and (`expires_at IS NULL` or `expires_at > context_time`).

### 4.4 `traces`
The hash-chained ledger. One row per decision, plus one reserved anchor row.

| Column | Meaning |
|---|---|
| `trace_id` | `tr_20261202_c1042_001`; anchor row uses `__head__` |
| `seq` | 1..N in append order; anchor is `0` |
| `payload_json` | Canonical JSON of the trace **without** `integrity` and **without** `outcome` |
| `prev_hash` | Previous block's `hmac_sha256`; `GENESIS = "0" * 64` |
| `hmac_sha256` | `HMAC-SHA256(key, prev_hash + "\n" + canonical_payload)` |
| `schema_version` | `trustchain.v1` |
| `e2e_ms` | Measured pipeline wall time |

**Anchor row (`seq = 0`, `trace_id = '__head__'`).** Holds `hmac_sha256 = HMAC-SHA256(key, "HEAD:" + head_hash)` where `head_hash` is the `hmac_sha256` of the highest `seq` decision block. It is updated on every append. Because the anchor is keyed, an attacker cannot silently delete the trailing block and rewrite the anchor without the key. `case_id` and `borrower_id` are `NULL` for this row.

### 4.5 `outcomes`
Post-decision compatibility/projection row, one row per trace (`trace_id` is `UNIQUE`). New outcome content is authoritative only when a matching verified `outcome_events` record exists. Existing rows without a signed event remain readable and are labelled `legacy_unverified`.

| Column | Meaning |
|---|---|
| `predicted_label` | e.g. `pay_within_48h` |
| `predicted_p` | `C_final / 100`, in `[0, 1]` |
| `actual` | `paid` / `no_response` / `promise_broken` / `dispute_upheld` |
| `success` | `paid → 1`; everything else → `0` |
| `brier_error` | `(predicted_p − success)²` |
| `attributed_node` | Evidence `id` blamed, or `NULL` if the prediction was right |
| `attribution_reason` | `conflict` / `stale` / `ablation` / `NULL` |

`predicted` is `pay_within_48h` for automated contact traces and `no_prediction` for `human_review`; the latter cannot be scored (API returns `409 NO_PREDICTION`), so `predicted_p` is only ever written for a real forecast.

A second `POST /api/v1/outcomes` for the same `trace_id` returns `409`. This table is a read-compatibility projection; it is not the source of calibration metrics or decision-feedback inputs.

### 4.6 `outcome_events`

Each accepted post-decision outcome creates one immutable event bound to the decision `trace_id` and its decision HMAC. The canonical event signs the actual label, derived success/Brier inputs, persona/action/confidence band, attribution fields, optional actor assertion, source route, timestamp, and notes. `actor_authenticated` is always `false`: a client-provided actor assertion is signed as a claim, not authenticated identity.

Events have a global sequence, previous HMAC, and a keyed `__outcome_head__` anchor in the same table. Verification checks exact stored JSON bytes, sequence/link continuity, row-to-payload bindings, decision-chain validity, and the head anchor. Edits, interior/tail deletion, reordering, key mismatch, or a broken decision binding fail closed. The signed event chain proves integrity of stored records, not truthfulness of the reported outcome or completeness of instrumentation.

Existing databases gain this table via `CREATE TABLE IF NOT EXISTS`; legacy outcome rows are not retroactively signed. They remain readable but are excluded from signed calibration and are counted as `legacy_unverified_outcomes`.

### 4.7 `calibration_buckets`
Legacy/agent-run Beta-Binomial summary state per **`persona × final_action`**. The legacy decision flow no longer reads this mutable table for posterior or calibration; those values are derived from verified `outcome_events`.

| Column | Meaning |
|---|---|
| `alpha`, `beta` | Start at `2.0 / 2.0` (prior strength `α₀ + β₀ = 4`); success → `α += 1`, failure → `β += 1` |
| `successes`, `failures` | Denormalised counters for display |
| `brier_sum`, `brier_n` | Running Brier numerator/denominator for the 3-bin table |
| `posterior` | Not stored — computed as `alpha / (alpha + beta)` on read |

`C_final = round(0.60 × C_prior + 0.40 × (100 × posterior))`.
A missing bucket is created lazily at `2.0 / 2.0` before the first update.

`C_prior = round(100 × (0.35 × Completeness + 0.40 × Agreement + 0.25 × Freshness) − Disagreement_Penalty)`. The three components and the 0.85-vs-0.15 strong-disagreement rule are **behaviour**, defined in `../requirements/design.md` (see `rubric-coverage.md` D19); the schema only stores the resulting integer `prior`.

`C_final` is **not stored as a separate column**. It is recomputed from the integer `confidence.prior` / `confidence.posterior` in the trace with the same function, so the run response and every later read agree exactly. `predicted_p = C_final / 100`.

---

## 5. Legacy decision-trace hash-chain contract (exact)

```text
GENESIS        = "0" * 64
canonical(x)   = json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

# write time
payload_json   = canonical(payload)                       # stored text
block_hash     = hmac.new(KEY, prev_hash.encode("ascii") + b"\n" + payload_json, sha256).hexdigest()
anchor_value   = hmac.new(KEY, b"HEAD:" + head_hash.encode("ascii"), sha256).hexdigest()

# verify time — hash the stored bytes, do NOT re-dump the parsed object
block_hash'    = hmac.new(KEY, prev_hash.encode("ascii") + b"\n" + row.payload_json.encode("utf-8"), sha256).hexdigest()
```

- The decision `payload` excludes `integrity` (self-reference) and `outcome` (post-decision). Outcomes are separately signed in `outcome_events`; the decision chain and outcome chain have separate verification results.
- `verify_chain()` walks `seq` ascending and checks, in order: `seq` continuity (no gaps), `prev_hash` linkage, recomputed `block_hash` over the **stored** `payload_json`.
- It then recomputes `anchor_value` from the highest decision block and compares it to the `__head__` row. A **deleted trailing row** fails this comparison even though every remaining link is valid.
- An empty ledger (no decision blocks) fails with `empty_chain`; a missing `__head__` row fails with `anchor_missing`; a `seq` gap fails with `seq_gap`.
- `integrity.verified` in the exported trace is computed **on read**; it is never signed.

Why stored bytes: `telemetry.e2e_ms` is a float. Re-serialising `4180.0` can produce a different byte string than what was signed, which would falsely mark a valid chain as tampered.

---

## 6. Trace payload shape (what `payload_json` holds)

The PRD calls this the "7-key trace"; literally it is **7 signed sections + a 4-key envelope = 11 top-level keys**. That is the shape we store and export.

```json
{
  "trace_id": "tr_20261202_c1042_001",
  "borrower_id": "B-1042",
  "schema_version": "trustchain.v1",
  "evidence": [],
  "conflicts": [],
  "confidence": {"prior": 0, "posterior": 0, "band": "low", "missing_fields": [], "route": "escalate_human"},
  "policy_check": {"proposed_action": "", "blocked": false, "final_action": "", "rule_ids": [], "citation_gate_passed": true},
  "reasoning_path": {"scorer_reason_codes": [], "llm_summary": "", "cited_rules": [], "gate_result": "not_run", "refusal_rule_ids": [], "retrieval": {"mode": "hybrid_rrf_flashrank_policy", "sparse_top": [], "dense_top": [], "fused_top": [], "reranked_top": [], "scores": {}}},
  "outcome": {"predicted": "", "actual": null, "brier_error": null, "attributed_node": null},
  "telemetry": {"provider": "deterministic_template", "model": "deterministic_template", "prompt_tokens": 0, "completion_tokens": 0, "e2e_ms": 0},
  "integrity": {"prev_hash": "", "hmac_sha256": "", "verified": true}
}
```

The values in this shape example are structural placeholders, not benchmark results. Provider token counts are provider-reported: missing usage is `null`; `0` means no provider call occurred. `provider` names the actual selected/attempted provider and `model` names the model that produced the draft (or `deterministic_template` when no draft model produced one).

- A `conflicts[]` entry is `{id, type, flag, nodes, tier_delta, severity, resolution, penalty}` — `type` is the semantic pair (e.g. `ledger_vs_note`, `balance_delta`) and `flag` is the check result (`CONFLICTING`, `PENDING_SETTLEMENT`, `MINOR_DRIFT`, `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`). The PRD uses both names; keeping both avoids overloading one field. `tier_delta` is the absolute tier gap between the conflict nodes; `severity` is `hard` or `soft` from the D2 predicate. Both are derived and stored for audit, never trusted over `route`.
- `reasoning_path.gate_result` is `not_run` (mask blocked, no LLM), `passed`, `REFUSED: UNGROUNDED_WAIVER_CLAIM`, or `REFUSED: UNGROUNDED_RULE_ID`. `refusal_rule_ids` holds `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED` when the gate blocks an unapproved waiver draft. This is an internal demo control, not an RBI citation, and is signed with the trace. The gate checks whether a cited ID was retrieved; it does not prove that the retrieved clause semantically supports every statement in the draft.
- `reasoning_path.retrieval` is an optional additive subkey holding the hybrid retrieval evidence (`mode`, `sparse_top`, `dense_top`, `fused_top`, `reranked_top`, `scores`). It is signed with `reasoning_path` and never changes routing.
- `payload_json` = the object above **minus** `integrity` and `outcome`.
- RBI citations in `rule_ids`, `cited_rules`, and retrieval lists use the canonical corpus form `RBI/2026-27/223:<clause>`. `rule_ids` and `refusal_rule_ids` may also contain explicitly namespaced `INTERNAL/...` controls; these are product policies, never RBI citations. Short clause names in prose are shorthand only.
- `GET /api/v1/trace/{id}.json` merges decision integrity, outcome values and attribution reason from the signed event when present (otherwise the legacy projection), outcome-integrity status, and `confidence.final` (computed, not signed) at read time.
- `evidence[]` is a **snapshot** taken at decision time, not a live join. Editing `evidence_items` afterwards does not invalidate the trace; editing `traces.payload_json` does.
- `outcome.brier_error` is `null` until an outcome is recorded. Top-level `integrity.verified` reflects only the signed decision block; `outcome.integrity` is separate. Legacy outcome rows display as unverified and do not contribute to calibration.

---

## 7. Seed data contract (`scripts/seed.py`)

| Data | Count | Notes |
|---|---|---|
| Base cases | 50 | Personas across 4 buckets; ≥ 3 evidence items each; `data_label = 'SYNTHETIC'` |
| Hand-built demo + edge fixtures | 9 | `C-0001` clean · `C-0002` conflict · `C-0003` night-call Meera · `C-0004` insurance (D9) · `C-0005` waiver request (gate) · `C-0006` ₹5 drift (`MINOR_DRIFT`) · `C-0007` settlement lag · `C-0008` distress override · `C-0009` after-hours consent granted |
| Replay cases | 20 | Known outcomes: `paid`, `no_response`, `promise_broken`, `dispute_upheld` |
| **Total cases** | **79** | 50 + 9 + 20 |
| Trace + outcome rows | 20 | Generated by replaying the 20 replay cases |
| Calibration buckets | ≥ 4 | One per persona × action actually exercised; non-empty after replay |

Every **case** row carries `data_label = 'SYNTHETIC'`. Every exported trace, the viewer header, and the README carry the same label. Evidence/consent/outcome rows inherit the label from their case (adding the column to all six tables would duplicate state without adding truth).

**Conflict case timestamps are part of the seed contract:** claim at `14:10`, gateway sync at `20:55` (so the check is `CONFLICTING`, not `PENDING_SETTLEMENT`), and a separate ₹5 drift fixture that must produce `MINOR_DRIFT` and nothing else. The night-call case uses `context_time = 21:00` and a clean ledger, so the only block is `454Y(4)`.

---

## 8. Resolved schema decisions (override here if you disagree)

| ID | Decision | Why |
|---|---|---|
| S1 | Six legacy decision tables plus additive outcome and generic-trace ledgers | The outcome ledger protects post-decision feedback without rewriting legacy decision rows; generic traces do not repurpose decision/run tables. |
| S2 | Contact history = `evidence_items(field='contact_event')` | Keeps the 6-table contract and preserves provenance for the weekly cap. |
| S3 | Money in paise, integer | Avoids float drift in the ₹10 / 1% delta checks. |
| S4 | Separate keyed head anchors in `traces` and `outcome_events` | Each append-only chain detects a deleted trailing row without rewriting the other chain. |
| S5 | Decision payload excludes `outcome` and `integrity`; outcome records use a separate HMAC chain | Outcomes arrive post-decision and are independently verifiable; legacy outcomes without events stay explicitly unverified. |
| S6 | Beta-Binomial summaries use `persona × final_action`; `α₀ = β₀ = 2` | Prior strength 4 as the PRD requires. Legacy decision posterior/calibration are derived from verified outcome events; old bucket rows are not trusted as those inputs. |
| S7 | `outcomes.success = 1` only for `paid` | Clean binary for Beta-Binomial; `promise_broken` and `dispute_upheld` are failures. |
| S8 | Legacy insurance example reuses the core decision tables with `domain = 'insurance_claim'` | Retained as a synthetic compatibility example; the debugger itself is domain-agnostic. |
| S9 | Verify hashes the stored `payload_json` bytes | Float re-serialisation would break a valid chain. |
| S10 | Domain behaviour is configured by `cases.domain`, not new tables | Loan-recovery checks run for `loan_recovery`; the insurance case binds `policy_document` / `claims_adjuster_note` / `claimant_statement` and skips the loan-only mask rules. See `rubric-coverage.md` gap D9. |
| S11 | DB booleans are 0/1; API booleans are JSON `true`/`false` | Keeps SQLite clean and the HTTP contract conventional. |
| S12 | Signed outcome events are append-only; the signed decision trace is never rewritten | Outcome arrives after signing and uses a separate chain; exports merge it at read time with a separate integrity status. Legacy outcome rows remain visible but excluded from calibration. |
| S13 | `reasoning_path.gate_result` + `refusal_rule_ids` are additive fields | F9's refusal must be visible in the signed trace; `policy_check.citation_gate_passed` alone loses the reason and the waiver citations. |
| S14 | `C_final` is recomputed from the integer `prior` / `posterior`; never stored | Guarantees the run response, trace export, and Brier calculation agree exactly. |

---

## 9. Generic debug-trace storage (`trustchain.debug.v1`)

The generic debugger uses only additive `debug_traces` and `debug_events` tables. The DDL is at the end of `app/schema.sql`; repeated `init_db` calls create missing tables/indexes without modifying legacy rows. `PRAGMA user_version` remains the existing legacy schema marker and is not a per-feature migration counter.

`debug_traces` stores a server-issued `dt_` ID, project-scoped create idempotency key, canonical immutable manifest and HMAC, canonical mutable capture state and HMAC, event count, current event-chain head, state-bound head HMAC, and timestamps. `debug_events` stores each canonical `trustchain.debug.v1` envelope, per-trace sequence, stable event ID, optional earlier parent ID, previous HMAC, event HMAC, and creation time. Composite uniqueness and foreign keys enforce one event ID/sequence per trace and parent membership.

Signing is specified byte-for-byte in `adr/0001-domain-agnostic-debug-traces.md`: strict sorted-key compact UTF-8 JSON (non-finite numbers rejected); tagged manifest/state HMACs; event signatures use the existing `sign_block` primitive with the manifest signature as genesis; the head HMAC binds both the current event head and current state signature. Append, event count, state updates, and the head anchor are updated atomically. Verification checks stored bytes, order, parent links, signatures, and truncation independently from the capture-status label.

No automatic retention TTL is applied. `DELETE /api/v1/debug/traces/{trace_id}` removes the entire generic trace by logical SQLite deletion only; it does not promise secure physical erasure from WAL files, snapshots, or backups. The shared API token is not project-level authorization. See ADR 0001 for privacy defaults, limits, API contract, and operations caveats.
