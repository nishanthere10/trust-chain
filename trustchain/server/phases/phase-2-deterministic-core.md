# Phase 2 — Deterministic Core (Evidence, Scorer, Conflicts, Confidence, Mask)

**Goal:** Build the pure-Python domain modules implementing pipeline stages 1–4: evidence graph → scorer → conflicts → confidence → policy mask. No LLM, no RAG. Wire them into `POST /api/v1/decisions/run` (minimal version — trace chain lands in Phase 4).

**Deadline:** 3 Dec 2026 (reduced hours — CodeAstra PDF 09:00–15:00)
**Estimated effort:** 5–6 hours.

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. Confirm cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` — expect the Phase 1 skeleton commit.
3. Run tests once before editing: `uv run pytest -q` — expect 2/2 smoke passing.
4. Copy this phase's stage checklist into `.forge/plan.md`. Tick as you go; never silently skip a stage.

---

## 1. Orient (Read First — in this order)

| File | Sections that matter |
|---|---|
| `../requirements/design.md` | **§0 D9 insurance mapping**, **§1 D2 severity+routing**, **§3 D19 confidence (with normalization tables!)**, §4 D20 |
| `../docs/schema.md` | §4.2 evidence contracts (fields, sources, tiers, missing-fact null rows), §4.6 calibration |
| `../docs/api-design.md` | §1 enums + conflict severity + **routing precedence**, §3 pipeline order, §4 run request/response |
| `../requirements/05-rbi-guidelines.json` | The 26 rules — only source of rule IDs. Read `454Y(4)`, `454Y(5)`, `454Y(6)`, `454L`, `454P`, `454AA` texts verbatim |
| `../requirements/01-prd.md` | §6.1–6.5 (F1–F5 acceptance) |
| `../trustchain-ai/phases/phase-1-skeleton.md` | §2.6 seed fixtures (C-0001..C-0005) — the exact data these modules will process |

**Rule-ID whitelist (never cite anything else):** `RBI/2026-27/223:454Y(4)` contact hours · `454Y(5)` place/time preference · `454Y(6)` bereavement/medical/marriage · `454L` 1-day visit notice · `454P` call records/weekly cap basis · `454AA` grievance redressal. DND/freeze also cite `454AA` (grievance) — DND is consent-based, cite `454Y(4)`+consent refusal; keep `rule_ids` to real corpus entries only.

---

## 2. Plan — Module Specs with Code Contracts

### Task 2.1 — `app/domain/evidence.py` (45 min)

**Purpose:** Load case + evidence + consent into typed structures. Domain-generic via `DomainConfig` (D9).

```python
from __future__ import annotations
from dataclasses import dataclass, field
import json, sqlite3
from datetime import datetime

# ---- trust tier vocabulary (schema §4.2) ----
TIER_OF_SOURCE = {
    "core_ledger": 1, "payment_gateway": 1, "policy_document": 1, "claims_system": 1,
    "settlement_feed": 2, "consent_ledger": 2,
    "agent_crm_note": 3, "claims_adjuster_note": 3,
    "borrower_chat": 4, "borrower_self_report": 4, "claimant_statement": 4,
}

# ---- D9 domain config (design.md §0) ----
@dataclass(frozen=True)
class DomainConfig:
    name: str                      # "loan_recovery" | "insurance_claim"
    amount_field: str              # "outstanding_paise" | "claim_amount_paise"
    authority_field: str           # "balance_paise" | "claim_amount_paise" (tier-1 truth)
    claim_field: str               # "payment_claim" | "claimed_amount_paise"
    distress_flag_field: str       # "distress_note" | "fraud_suspected"
    mask_enabled: bool             # True | False (insurance no-op)

DOMAINS = {
    "loan_recovery": DomainConfig("loan_recovery", "outstanding_paise", "balance_paise",
                                  "payment_claim", "distress_note", True),
    "insurance_claim": DomainConfig("insurance_claim", "claim_amount_paise", "claim_amount_paise",
                                    "claimed_amount_paise", "fraud_suspected", False),
}

@dataclass(frozen=True)
class EvidenceItem:
    id: str; field: str; value: object; source: str
    trust_tier: int; ts: datetime; is_verified: bool; meta: dict

@dataclass(frozen=True)
class ConsentRecord:
    id: str; purpose: str; channel: str; granted: bool
    granted_at: datetime | None; expires_at: datetime | None

@dataclass
class Case:
    id: str; borrower_id: str; display_name: str; persona: str; domain: str
    missed_emis: int; dpd: int; outstanding_paise: int
    dnd: bool; grievance_status: str; crm_status: str
    last_contact_at: datetime | None; first_visit_notice_at: datetime | None

@dataclass
class EvidenceGraph:
    case: Case
    items: list[EvidenceItem]
    consent: list[ConsentRecord]
    config: DomainConfig

    def by_field(self, field: str) -> list[EvidenceItem]: ...
    def has_tier1_token(self, token_field: str = "approved_waiver_token") -> bool: ...
    def contact_events_last_7d(self, context_time: datetime) -> int: ...

def parse_ist(s: str) -> datetime:
    """Parse ISO 8601. REQUIRE tz-aware; convert to IST. Reject naive datetimes with ValueError.
    Accept any UTC offset input and convert (e.g. '2026-12-02T15:30:00Z' -> 21:00 IST)."""

def load_evidence_graph(case_id: str, conn: sqlite3.Connection,
                        context_time: datetime) -> EvidenceGraph:
    """3 queries: cases row, evidence_items by case (sorted ts ASC), consent_ledger by case.
    value_json parsed with json.loads; 'null' string -> None value.
    Raises KeyError('CASE_NOT_FOUND') if case missing."""

def active_consent(graph: EvidenceGraph, purpose: str, channel: str,
                   context_time: datetime) -> bool:
    """Latest row for (purpose, channel) by granted_at/created_at: granted==1 AND
    (expires_at IS NULL OR expires_at > context_time). Missing rows -> False."""
```

**Edge cases (must handle, must test):**
- `value_json == 'null'` → `value is None` → counts as **missing** in completeness, **absent** in Agreement
- Unknown `source` string → raise `ValueError` (fail loud; seed only uses known sources)
- `context_time` naive → `ValueError` (Phase 4 turns this into 422)
- `contact_events_last_7d` counts `field='contact_event'` rows with `ts > context_time - 7d` and `ts <= context_time`

### Task 2.2 — `app/domain/scorer.py` (30 min, < 150 lines)

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ScorerResult:
    risk_band: str            # "low" | "medium" | "high"
    reason_codes: list[str]
    raw_score: int            # 0..100, clamped

def score_case(graph) -> ScorerResult:
    """Rules over case fields + contact history. Pure function of graph."""
```

**Exact rule table (deterministic order; accumulate then clamp 0..100):**

| Condition (checked in order) | Δ | reason_code |
|---|---|---|
| `missed_emis >= 3` | +30 | `3_missed_emis` |
| `missed_emis == 2` | +20 | `2_missed_emis` |
| `missed_emis == 1` | +10 | `1_missed_emis` |
| `dpd > 60` | +25 | `high_dpd` |
| `30 < dpd <= 60` | +15 | `medium_dpd` |
| `outstanding_paise > 5_000_000` (₹50k+) | +15 | `high_exposure` |
| `prior_partial_payments >= 2` | −10 | `prior_partial_pay` |
| `contact_events_last_7d >= 3` | +10 | `contact_fatigue` |

Bands: low `[0,40)` · medium `[40,70)` · high `[70,100]`. Insurance case (D9): `missed_emis=0, dpd=0`, exposure = `claim_amount_paise`, reason codes from: `claim_amount_mismatch`, `fraud_flag`, `high_value_claim` (when `assessed < claimed` etc. — see D9 table).

### Task 2.3 — `app/domain/conflicts.py` (60 min) — the heart of the demo

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Conflict:
    id: str                 # "cf_1" (1-based order of detection)
    type: str               # "ledger_vs_note" | "ledger_vs_borrower" | "balance_delta" | "consent_vs_distress" | "policy_vs_adjuster"
    flag: str               # CONFLICTING | PENDING_SETTLEMENT | MINOR_DRIFT | BALANCE_MISMATCH | DISTRESS_OVERRIDE
    nodes: list[str]        # evidence ids
    tier_delta: int
    highest_tier: int
    severity: str           # "hard" | "soft"  (D2 predicate)
    resolution: str         # flagged_for_human | soft_pause_4h | blocked_automated_demand | blocked_outreach
    penalty: int            # D16: 18 / 0 / 5 / 20 / 25

PENALTY = {"CONFLICTING": 18, "PENDING_SETTLEMENT": 0, "MINOR_DRIFT": 5,
           "BALANCE_MISMATCH": 20, "DISTRESS_OVERRIDE": 25}

def detect_conflicts(graph, context_time) -> list[Conflict]:
    """Run checks 1–4 in order. Each check may emit 0..n conflicts."""
```

**Check 1 — Source-authority (`CONFLICTING`):** for each field with ≥2 nodes from **different sources** where normalized values disagree (use the D19 §3.2 normalization — different normalized values = disagreement): `type` = `ledger_vs_note` (T1 vs T3) / `ledger_vs_borrower` (T1 vs T4). `tier_delta = max_tier - min_tier`, `highest_tier = max`.

**Check 2 — Settlement-lag (`PENDING_SETTLEMENT`):** if `payment_claim`=="paid" (borrower/chat) vs `payment_status`=="unpaid" (gateway/settlement) **and** `claim_ts` within 4 h before `context_time` **and** `ledger_sync_ts < claim_ts` (from `meta_json.ledger_sync_ts`) → `PENDING_SETTLEMENT`, resolution `soft_pause_4h`, penalty 0. Otherwise the same pair falls through to Check 1 as `CONFLICTING`. **C-0002 fixture: sync (20:55) AFTER claim (14:10) → CONFLICTING.**

**Check 3 — Balance delta (`MINOR_DRIFT` / `BALANCE_MISMATCH`):** compare T1 `balance_paise` vs T4 borrower-claimed balance (or two balance sources). `diff_paise = abs(a-b)`; `diff_pct = diff / max(a,1) * 100`.
- **Minor only when BOTH** `diff_paise < 1000` **AND** `diff_pct < 1.0` → `MINOR_DRIFT` (soft, 5, `flagged_for_human`) — D18 locked
- **Else** → `BALANCE_MISMATCH` (hard, 20, `blocked_automated_demand`)
- Insurance (D9): same math on `claim_amount_paise` vs `assessed_amount_paise` → C-0004: diff ₹15,000 = 1,500,000 paise → `BALANCE_MISMATCH`.

**Check 4 — Distress (`DISTRESS_OVERRIDE`):** `distress_note`/`fraud_suspected` present (T3/T4) mentioning hospital/bereavement/medical/calamity/marriage **and** `crm_status == 'ACTIVE_FOLLOWUP'` → hard, 25, `blocked_outreach`.

**D2 severity predicate (copy verbatim from design.md §1.1):**
```python
def is_hard(c: Conflict) -> bool:
    return (c.flag in ("BALANCE_MISMATCH", "DISTRESS_OVERRIDE")
            or (c.flag == "CONFLICTING" and c.tier_delta == 0 and c.highest_tier <= 2))
```

**Resolution assignment (design.md §1.2):** hard+`BALANCE_MISMATCH`→`blocked_automated_demand` · hard+`DISTRESS_OVERRIDE`→`blocked_outreach` · hard `CONFLICTING` (same-tier T1/T2)→`flagged_for_human` · soft `CONFLICTING`/`MINOR_DRIFT`→`flagged_for_human` · `PENDING_SETTLEMENT`→`soft_pause_4h`.

### Task 2.4 — `app/domain/confidence.py` (60 min) — D19, follow design.md §3 to the letter

```python
REQUIRED_FIELDS = ["missed_emis", "dpd", "outstanding_paise", "payment_status",
                   "balance_paise", "after_hours_consent", "distress_note"]

TTL_HOURS = {"balance_paise": 24, "outstanding_paise": 24, "payment_status": 24,
             "after_hours_consent": 720, "contact_event": 168}   # default 72

def normalize_value(field: str, value) -> float | None:
    """D19 §3.2 table. None for missing/non-normalizable. payment_status: paid=1, unpaid=0, pending=0.5."""

def completeness(graph) -> tuple[float, list[str]]:
    """present/7 over REQUIRED_FIELDS. 'present' = a node exists for the field (even null
    consent row? NO — null value counts ABSENT). Returns (frac, missing_field_names)."""

def agreement(graph) -> float:
    """Per design.md §3.2: weighted median, spread = sum(w*|v-med|)/sum(w),
    field_agreement = clamp(1 - spread/0.5, 0, 1). mean over multi-node fields; single-node=1.0."""

def freshness(graph, context_time) -> float:
    """Per node: max(0, 1 - age_hours/ttl). mean over ALL nodes. missing ts -> 0."""

def disagreement_penalty(conflicts, graph) -> tuple[int, bool]:
    """sum(c.penalty) + (20 if strong-signal pair exists). strong-signal: two nodes same field,
    signal = normalized_value * (1/tier), one >= 0.85 and other <= 0.15.
    Returns (total, strong_signal_fired)."""

@dataclass
class ConfidenceResult:
    prior: int; posterior: int; final: int
    band: str; missing_fields: list[str]
    route: str; disagreement_penalty: int; strong_signal: bool

def calculate_confidence(graph, conflicts, conn, proposed_action_mask_result) -> ConfidenceResult:
    # prior  = clamp(round(100*(0.35*C + 0.40*A + 0.25*F)) - disagreement_penalty, 0, 100)
    # posterior: bucket (persona x final_action) from calibration_buckets; alpha,beta default 2/2
    #            posterior_int = round(100 * alpha/(alpha+beta))   # 2/2 -> 50
    # final  = round(0.60*prior + 0.40*posterior_int)
    # band   = low [0,50) | medium [50,75) | high [75,100]
    # route  = design.md §1.2 (conflict-aware!):
    #   hard conflict            -> escalate_human
    #   soft conflict            -> verify_and_nudge if final >= 50 else escalate_human  (never act)
    #   no conflict              -> act if >= 75; verify_and_nudge if 50..74; escalate_human if < 50
    #   strong_signal            -> escalate_human (overrides)
```

**Meera check (C-0003 + C-0002 characteristics):** prior ≈ 70, posterior = 50 (fresh bucket), final = `round(0.6*70+0.4*50)` = **62** → medium. Meera's conflict is soft (T1 vs T3/T4, tier_delta ≥1) → `verify_and_nudge`. **This is the PRD acceptance — it must come out of the formulas, not be hardcoded.** If your C-0002/C-0003 fixtures produce something ≠ 62±3, fix the fixture data, never the formula.

**Missing `calibration_buckets` row:** lazily created by outcomes (Phase 4); confidence **reads** with default α=β=2 → posterior 50 when absent. Do not write during decisions.

### Task 2.5 — `app/domain/mask.py` (45 min)

```python
@dataclass
class MaskResult:
    blocked: bool
    final_action: str            # proposed_action | "whatsapp_message" | "no_action" | "human_review"
    scheduled_for: str | None    # ISO IST string or None
    rule_ids: list[str]          # canonical corpus IDs only

def apply_mask(case, proposed_action: str, context_time: datetime,
               graph) -> MaskResult:
    # D9: insurance -> no-op (blocked=False, final_action=proposed_action, rule_ids=[])
    # Order matters; first hit wins, but collect ALL triggered rule_ids:
```

| # | Rule | Trigger | Action | `rule_ids` | `scheduled_for` |
|---|---|---|---|---|---|
| 1 | Contact hours 08:00–19:00 IST | action in {call,whatsapp,sms,visit} AND (hour<8 or ≥19) AND NOT `active_consent('after_hours_contact', channel)` | block → `whatsapp_message` | `["RBI/2026-27/223:454Y(4)"]` | next day 09:00 IST (see below) |
| 2 | DND | `case.dnd` AND NOT `active_consent(purpose='recovery_contact', channel)` | block → `no_action` | `["RBI/2026-27/223:454Y(5)"]` | None |
| 3 | Weekly cap | `contact_events_last_7d >= 3` | block → `no_action` | `["RBI/2026-27/223:454P"]` | None |
| 4 | Visit notice | action=`in_person_visit` AND (`first_visit_notice_at` is None OR `context_time - first_visit_notice_at < 24h`) | block → `whatsapp_message` | `["RBI/2026-27/223:454L"]` | `first_visit_notice_at + 24h` or None |
| 5 | Grievance freeze | `grievance_status == 'active'` | block → `no_action` | `["RBI/2026-27/223:454AA"]` | None |

**`scheduled_for` exact computation (rule 1):** `next_day = (context_time + 1 day).date()`; `datetime(next_day, 09:00, IST)`. If context is e.g. 21:00 IST on 2 Dec → `"2026-12-03T09:00:00+05:30"`. Rule 4: `notice_at + timedelta(hours=24)`.

**Mask + routing precedence (api-design §1):** mask-blocked ⇒ `route != act`. If confidence said `act` but mask blocked, final route = `verify_and_nudge` when band ≥ 50 else `escalate_human`. Encode this in `pipeline.py`, not in `confidence.py`.

**Performance:** pure Python + ≤20 rows; assert < 200 ms in test with `time.perf_counter()`.

### Task 2.6 — `app/domain/pipeline.py` (30 min)

```python
@dataclass
class PipelineResult:
    graph, scorer, conflicts, confidence, mask, e2e_ms: float

def run_deterministic_pipeline(case_id, proposed_action, context_time_iso, conn) -> PipelineResult:
    t0 = time.perf_counter()
    ctx = parse_ist(context_time_iso)          # ValueError -> 422 later
    graph = load_evidence_graph(case_id, conn, ctx)
    scorer = score_case(graph)
    conflicts = detect_conflicts(graph, ctx)
    mask = apply_mask(graph.case, proposed_action, ctx, graph)
    confidence = calculate_confidence(graph, conflicts, conn, mask)
    # mask-blocked override of route (see above)
    e2e_ms = (time.perf_counter() - t0) * 1000
```

For Phase 2, add a **temporary** `POST /api/v1/decisions/run` in `main.py` returning the PipelineResult as JSON (no trace yet — Phase 4 adds HMAC). Mark the handler with a `# PHASE 4: replace with full pipeline+trace` comment.

---

## 3. Acceptance Criteria (all must exit 0)

```bash
cd trustchain-ai
uv run pytest tests/test_deterministic.py -v        # all pass

uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 2

# Meera 21:00 block — THE PRD acceptance
curl -sf -X POST http://127.0.0.1:8000/api/v1/decisions/run \
  -H 'Content-Type: application/json' \
  -d '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['mask']['blocked'] is True
assert r['mask']['final_action']=='whatsapp_message'
assert r['mask']['scheduled_for']=='2026-12-03T09:00:00+05:30'
assert 'RBI/2026-27/223:454Y(4)' in r['mask']['rule_ids']
assert r['confidence']['band']=='medium'
assert r['confidence']['route']=='verify_and_nudge'
assert 55 <= r['confidence']['final'] <= 69, r['confidence']   # ~62
assert r['e2e_ms'] < 200
print('meera OK', r['confidence']['final'], r['e2e_ms'])"

# Conflict case — exactly one soft CONFLICTING
curl -sf -X POST .../decisions/run -d '{"case_id":"C-0002","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['conflict_count']==1, r['conflicts']
c=r['conflicts'][0]
assert c['flag']=='CONFLICTING' and c['severity']=='soft' and c['penalty']==18
print('conflict OK')"

# Clean case — no conflict
curl -sf -X POST .../decisions/run -d '{"case_id":"C-0001","proposed_action":"outbound_call","context_time":"2026-12-02T10:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['conflict_count']==0 and r['mask']['blocked'] is False
assert r['confidence']['band'] in ('medium','high')
print('clean OK')"

# Insurance (D9) — mask no-op, hard BALANCE_MISMATCH
curl -sf -X POST .../decisions/run -d '{"case_id":"C-0004","proposed_action":"demand_notice","context_time":"2026-12-02T10:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['mask']['blocked'] is False and r['mask']['rule_ids']==[]
assert r['conflicts'][0]['flag']=='BALANCE_MISMATCH' and r['conflicts'][0]['severity']=='hard'
assert r['confidence']['route']=='escalate_human'
print('insurance OK')"

# Naive context_time rejected
curl -s -o /dev/null -w '%{http_code}' -X POST .../decisions/run \
  -d '{"case_id":"C-0001","proposed_action":"outbound_call","context_time":"2026-12-02T10:00:00"}' \
| grep -q 422 && echo 'naive-time 422 OK'

kill %1
```

---

## 4. Constraints

- Pure Python + stdlib (+ numpy only if needed for confidence math — prefer pure python, corpus is tiny)
- No LLM/RAG calls in any of these modules
- Same inputs → same outputs (no clocks except injected `context_time`; no randomness)
- Rule IDs only from `05-rbi-guidelines.json`, canonical full form `RBI/2026-27/223:<clause>`
- D2/D16/D18/D19/D9 are **locked** — if a formula seems wrong, fix the *fixture*, then update design.md through the user, never silently
- Money integer paise; never compare floats for money

---

## 5. Test Requirements — `tests/test_deterministic.py`

Write **given/when/then** tests against seed fixtures (no mocks needed — seed data is deterministic):

| Test | Given | When | Then |
|---|---|---|---|
| `test_parse_ist_rejects_naive` | `"2026-12-02T10:00:00"` | `parse_ist` | raises ValueError |
| `test_parse_ist_converts_utc` | `"2026-12-02T15:30:00Z"` | `parse_ist` | 21:00 IST |
| `test_scorer_meera_reasons` | C-0003 graph | `score_case` | `2_missed_emis` in codes; band medium |
| `test_scorer_partial_pay_relief` | case w/ prior_partial_payments=2 | `score_case` | `prior_partial_pay` in codes |
| `test_conflict_ledger_vs_note_soft` | C-0002 graph | `detect_conflicts` | 1 conflict, CONFLICTING, soft, tier_delta=3, penalty 18 |
| `test_conflict_minor_drift_only` | two balance nodes diff ₹5 (seed `C-0006` — add this fixture to seed.py: diff=500 paise) | `detect_conflicts` | exactly one MINOR_DRIFT, soft, penalty 5, no BALANCE_MISMATCH |
| `test_conflict_balance_mismatch_hard` | C-0004 insurance | `detect_conflicts` | BALANCE_MISMATCH, hard, penalty 20 |
| `test_conflict_pending_settlement` | claim 14:10, sync 13:00 same day (fixture `C-0007`) | `detect_conflicts` | PENDING_SETTLEMENT, soft, penalty 0, resolution soft_pause_4h |
| `test_conflict_distress_override` | distress note + ACTIVE_FOLLOWUP (fixture in C-0002 add distress row OR C-0008) | `detect_conflicts` | DISTRESS_OVERRIDE, hard, 25 |
| `test_d2_same_tier_conflicting_hard` | two T1 nodes disagree (fixture) | severity | hard (tier_delta=0, highest≤2) |
| `test_confidence_meera_62` | C-0003 + mask | `calculate_confidence` | final in [55,69], band medium, route verify_and_nudge, missing incl. `after_hours_consent` |
| `test_confidence_missing_fields` | C-0002 | completeness | `after_hours_consent` in missing list |
| `test_confidence_posterior_default_50` | empty calibration_buckets | posterior | 50 |
| `test_confidence_any_conflict_never_act` | for each conflict fixture | route | `route != 'act'` |
| `test_confidence_strong_signal_escalates` | T1 node 0.9 vs T4 node 0.1 same field (fixture) | penalty+route | +20 fired, route escalate_human |
| `test_mask_2100_block` | C-0003, 21:00 | `apply_mask` | blocked, 454Y(4), scheduled 2026-12-03T09:00+05:30 |
| `test_mask_after_hours_consent_bypass` | C-0003 variant with granted consent (fixture `C-0009`) | `apply_mask` | not blocked |
| `test_mask_dnd` | dnd=1, no consent | `apply_mask` | blocked, no_action |
| `test_mask_weekly_cap` | 3 contact_events in 7d | `apply_mask` | blocked, 454P |
| `test_mask_visit_notice` | visit, no notice | `apply_mask` | blocked, 454L |
| `test_mask_grievance` | grievance active | `apply_mask` | blocked, 454AA |
| `test_mask_insurance_noop` | C-0004 | `apply_mask` | not blocked, rule_ids [] |
| `test_pipeline_meera_e2e_under_200ms` | C-0003 | `run_deterministic_pipeline` | e2e_ms < 200, no ollama calls possible (module not imported) |

New seed fixtures needed: `C-0006` (₹5 drift), `C-0007` (pending settlement), `C-0008` (distress), `C-0009` (after-hours consent granted). **Add them to `seed.py` now** (counts become 77 cases — update the assertion and `docs/schema.md` §7 note is base+demo+replay = 77; record the change in current-update.md).

---

## 6. Verification Steps

1. `uv run pytest tests/test_deterministic.py -v` → all green (paste count).
2. Run all §3 curls → paste outputs.
3. Confirm mask-hit path made **zero** network calls (Ollama not even imported — `grep -r "ollama" app/domain/` → no hits).
4. Repeat Meera run 3× → identical confidence/route (determinism).
5. `git commit -m "feat: phase 2 deterministic core (evidence, scorer, conflicts, confidence, mask)"`.

---

## 7. Review Checklist

- [ ] `evidence.py`: DomainConfig matches D9 exactly; missing fact = null-valued row; unknown source raises
- [ ] `scorer.py` < 150 lines; rule table matches spec order and deltas
- [ ] `conflicts.py`: 4 checks in order; D2 predicate verbatim; D16 penalties; resolution mapping per D2 §1.2
- [ ] `confidence.py`: D19 formulas verbatim incl. §3.2 normalization table and TTL table; posterior read-only (no lazy writes on decisions)
- [ ] `mask.py`: 5 rules ordered; scheduled_for math exact; insurance no-op; canonical rule IDs
- [ ] `pipeline.py`: mask-blocked route override; e2e timing via perf_counter
- [ ] No hardcoded "62" anywhere — it must emerge from formulas
- [ ] Type hints on all public functions; docstrings reference design.md sections
- [ ] No forbidden imports; no secrets; `grep -rn "except Exception: pass" app/` → no hits

---

## 8. Rollback

```bash
rm app/domain/{evidence,scorer,conflicts,confidence,mask,pipeline}.py
# revert the temporary /decisions/run stub in main.py; Phase 1 state still intact
```

---

## 9. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — confirm 6 new domain modules appear as nodes; read refreshed report.

---

## 10. Update `../current-update.md` §8

Evidence row with test count + Meera final/conflict counts + e2e_ms. Flip §7 Phase 2 → **DONE**.

---

## 11. Next Phase

**Phase 3 — RAG (bm25s+FastEmbed+RRF) + Citation Gate + Ollama JSON mode.**