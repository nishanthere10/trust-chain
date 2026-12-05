# Phase 4 — Trace Chain (HMAC + `__head__`) + All 8 API Routes + Tamper Verify

**Goal:** HMAC-SHA256-chained audit ledger with `__head__` anchor, the full 11-key trace payload, all 8 REST endpoints with RFC 9457 errors, and tamper detection that catches edits AND truncation.

**Deadline:** 4 Dec 2026
**Estimated effort:** 5–6 hours.

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` (expect Phase 3 commit). `uv run pytest -q` before editing.
3. Copy stage checklist into `.forge/plan.md`.
4. Generate a dev HMAC key for your shell: `export TRUSTCHAIN_HMAC_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")` — never write it to a file.

---

## 1. Orient

| File | Sections |
|---|---|
| `../docs/schema.md` | **§5 hash-chain contract (exact)**, §4.4 traces, §4.5 outcomes, §4.6 calibration, §6 payload shape |
| `../docs/api-design.md` | **whole file** — conventions, 8 endpoints, request/response shapes, error table, cross-cutting behaviour |
| `../requirements/01-prd.md` | §6.6 F6, §6.7 F7 |
| `../requirements/02-agent-prompt.md` | Step 2.6 trace.py, Step 2.7 outcomes.py, API endpoints |
| `../requirements/design.md` | §1 D2 routing invariants (trace must store them consistently) |

---

## 2. Plan — Module Specs with Code Contracts

### Task 4.1 — `app/domain/trace.py` (90 min) — the audit core

```python
from __future__ import annotations
import hashlib, hmac, json, os, sqlite3
from datetime import datetime

GENESIS = "0" * 64
ANCHOR_ID = "__head__"
IST = timezone(timedelta(hours=5, minutes=30))

def canonical(payload: dict) -> bytes:
    """EXACT (schema §5): json.dumps(payload, sort_keys=True, separators=(',',':'),
    ensure_ascii=False).encode('utf-8')"""

def get_hmac_key() -> bytes:
    """os.environ['TRUSTCHAIN_HMAC_KEY'] -> bytes.fromhex(value). Missing/odd-length
    -> raise HmacKeyMissing (routes map to 500 HMAC_KEY_MISSING)."""

def sign_block(key: bytes, prev_hash: str, payload_bytes: bytes) -> str:
    """hmac.new(key, prev_hash.encode('ascii') + b'\n' + payload_bytes,
                hashlib.sha256).hexdigest()"""

def next_trace_id(case_id: str, now: datetime, conn) -> str:
    """f'tr_{now:%Y%mjd}_{case_id-lowercase}_{seq:03d}' with seq = next seq.
    e.g. tr_20261202_c0003_001  (schema §1 id format)"""

def append_trace(conn, case, det, retrieval, draft, gate, timing) -> str:
    """ONE transaction:
    1. payload = build_payload(...)  # 11 keys, integrity+outcome placeholder values
    2. signed_payload = {k: payload[k] for k in payload
                         if k not in ('integrity', 'outcome')}      # schema S5
    3. payload_bytes = canonical(signed_payload)
    4. prev_hash  = SELECT hmac_sha256 FROM traces WHERE seq=(SELECT MAX(seq) FROM traces
                    WHERE trace_id != '__head__')  -> GENESIS if none
    5. block_hash = sign_block(key, prev_hash, payload_bytes)
    6. INSERT traces (trace_id, seq=prev_seq+1, case_id, borrower_id, schema_version,
                      payload_json=payload_bytes.decode('utf-8'), prev_hash, block_hash,
                      created_at, e2e_ms)
    7. head_hash = block_hash (this is now the head)
       UPSERT __head__ row: hmac_sha256 = sign_block(key, 'HEAD:'+head_hash, b'') is WRONG —
       anchor value = hmac.new(key, b'HEAD:' + head_hash.encode('ascii'), sha256).hexdigest()
       (schema §5 anchor_value formula — note: NO payload bytes, just 'HEAD:'+head_hash)
    8. commit; on any failure ROLLBACK (nothing written)
    """

def build_payload(case, det, retrieval, draft, gate, trace_id, now) -> dict:
    """The 11-key trace (schema §6). Key contract:
    - evidence[]: snapshot from graph.items (id, field, value, source, trust_tier, ts, is_verified)
    - conflicts[]: {id, type, flag, nodes, tier_delta, highest_tier, severity, resolution, penalty}
    - confidence: {prior, posterior, band, missing_fields, route}   # NO 'final' — read-time only
    - policy_check: {proposed_action, blocked, final_action, rule_ids, citation_gate_passed}
    - reasoning_path: {scorer_reason_codes, llm_summary, cited_rules, gate_result,
                       refusal_rule_ids, retrieval:{mode, sparse_top, dense_top,
                       fused_top, reranked_top, scores}}
    - outcome: {predicted, actual: None, brier_error: None, attributed_node: None}
        predicted mapping (D15/api G11 — LOCKED):
            automated contact (whatsapp_message, sms, outbound_call) -> 'pay_within_48h'
            human_review, no_action, in_person_visit, demand_notice  -> 'no_prediction'
    - telemetry: {model, prompt_tokens, completion_tokens, e2e_ms}
        model = draft source: 'qwen2.5:1.5b' | 'deterministic_template'
    - integrity: {prev_hash, hmac_sha256, verified: True}   # filled at append; verified
      recomputed on read, never signed
    Rule-ID arrays use canonical full form everywhere."""

def verify_chain(conn) -> dict:
    """Walk seq ascending over decision blocks (trace_id != '__head__'):
    1. no decision blocks          -> {'verified': False, 'reason': 'empty_chain', blocks_checked: 0}
    2. __head__ row missing        -> anchor_missing
    3. seq gaps                    -> seq_gap, broken_at = first gap
    4. recompute block hash over STORED payload_json bytes
       (row['payload_json'].encode('utf-8') — NEVER json.loads then re-dump; schema S9)
       mismatch                    -> hash_mismatch, broken_at = seq
    5. prev_hash != previous block hash -> prev_hash_mismatch
    6. anchor: expected = __head__.hmac_sha256
       actual = hmac(key, b'HEAD:' + head_hash) where head_hash = last block's hash
       mismatch                    -> head_truncated (deleted trailing row) or anchor_mismatch
    Return {trace_id, verified, blocks_checked, broken_at, reason, head_hash_match,
            expected_head_hash, actual_head_hash, checked_at}"""
```

**Why stored bytes:** `telemetry.e2e_ms` is a float; re-serializing can change bytes (`4180.0` vs `4180`), falsely failing a valid chain. **Verify hashes the stored string.**

### Task 4.2 — `app/domain/outcomes.py` (45 min)

```python
def record_outcome(conn, trace_id: str, actual: str, notes: str | None) -> dict:
    """1. Load trace payload (json.loads row['payload_json']).
    2. final = round(0.60*prior + 0.40*posterior)   # from STORED ints (S14)
    3. if payload['outcome']['predicted'] == 'no_prediction': raise NoPrediction (409)
    4. success = 1 if actual=='paid' else 0            (S7: binary)
    5. predicted_success = 1 if predicted=='pay_within_48h' else 0
    6. predicted_p = final / 100
    7. brier = (predicted_p - success)**2              # PER-OUTCOME Brier — REQUIRED:
       outcomes.brier_error is REAL NOT NULL (schema §4.5). The 3-bin reliability TABLE
       and aggregate brier_score display are V2; the per-outcome number is NOT optional.
    8. Upsert calibration_buckets (persona, final_action):
         new row -> alpha=2+success, beta=2+(1-success)
         existing -> alpha+=success, beta+=(1-success); successes/failures counters;
                     brier_sum+=brier; brier_n+=1; updated_at=now
    9. attribution stub (Phase 6 / V2): if success != predicted_success ->
       (attributed_node=None, attribution_reason=None) for now; column stays nullable
    10. INSERT outcomes row (UNIQUE trace_id -> second call = IntegrityError -> 409)
    ALL in one transaction. Returns {recorded, actual, success, brier_error, bucket{...}}"""
```

### Task 4.3 — `app/api/routes.py` (75 min) — all 8 endpoints

```python
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

router = APIRouter(prefix="/api/v1")

# --- request models (extra="forbid" — api-design §12) ---
class DecisionRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(min_length=1, max_length=64)
    proposed_action: Literal["outbound_call","whatsapp_message","sms","in_person_visit","demand_notice"]
    context_time: str            # validated by parse_ist -> 422 on naive

class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trace_id: str
    actual: Literal["paid","no_response","promise_broken","dispute_upheld"]
    notes: str | None = Field(default=None, max_length=500)

# --- error envelope (RFC 9457, api-design §1) ---
def problem(status, code, detail, instance) -> JSONResponse:
    return JSONResponse(status_code=status, media_type="application/problem+json",
        content={"type":"about:blank","title":HTTP_TITLES[status],"status":status,
                 "detail":detail,"code":code,"instance":instance})
```

| # | Endpoint | Behaviour notes |
|---|---|---|
| 1 | `POST /api/v1/decisions/run` | Full pipeline → `append_trace` → 200 with `trace_id, blocked, route, confidence{prior,posterior,final,band}, conflict_count, policy{blocked, final_action, scheduled_for, rule_ids}, citation_gate_passed, citation_gate_result, e2e_ms, trace_url`. **`final` computed = round(0.6·prior+0.4·posterior) — same function as read path (S14).** Errors: 404 CASE_NOT_FOUND, 422 VALIDATION_ERROR (naive time), 500 HMAC_KEY_MISSING, 500 INTERNAL_ERROR. Sync execution; response only after commit. |
| 2 | `GET /api/v1/trace/{id}.json` | Stored payload + merge `integrity.verified` (recompute single block) + current `outcome` row + `confidence.final` (computed, never stored). 404 TRACE_NOT_FOUND. `Cache-Control: no-store`. |
| 3 | `GET /api/v1/trace/{id}/verify` | `verify_chain(conn)` result; **tampered chain = 200 with verified:false** (only unknown id → 404). |
| 4 | `POST /api/v1/outcomes` | `record_outcome`; errors 404/409 OUTCOME_ALREADY_RECORDED/409 NO_PREDICTION/422 ACTUAL_INVALID handled by Literal+problem(). |
| 5 | `GET /api/v1/cases/{id}` | case + evidence (sorted tier ASC, ts ASC) + consent (created_at DESC) + latest_trace_id + latest_outcome. |
| 6 | `GET /` | (already in main.py — keep) |
| 7 | `GET /api/v1/health` | (already — keep) |
| 8 | `GET /api/v1/calibration` | 3 bins (`[0,50)`,`[50,75)`,`[75,100]` as **strings**) with n=0/null rates when empty + `brier_score: 0.0, n: 0` + buckets from calibration_buckets (`posterior = alpha/(alpha+beta)` rounded 4dp) + `updated_at`. **No HMAC key needed.** |

**Global middleware (main.py):**
- Max body 64 KB → 413/422 VALIDATION_ERROR
- API responses: `Cache-Control: no-store`
- Never echo `TRUSTCHAIN_HMAC_KEY`, file paths, or stack traces in any response
- Unhandled exception → 500 problem(INTERNAL_ERROR) — no traceback

**HMAC key rule (D14):** app starts fine without it. `/health` → `hmac_key_loaded: false`. Endpoints 1/3/4 (and any verify) → 500 HMAC_KEY_MISSING when absent. Endpoint 8 works without the key.

### Task 4.4 — `main.py` wiring (15 min)
`app.include_router(router)`; lifespan builds retrieval index (Phase 3) and leaves HMAC lazy.

### Task 4.5 — Concurrent-append safety (30 min)

The viewer lets a judge click "Run decision" twice. Two concurrent requests must not read the same `MAX(seq)` and then collide on `traces.seq UNIQUE`.

- Wrap the read-max → sign → insert → anchor-upsert block in `conn.execute("BEGIN IMMEDIATE")` so the write lock is taken **before** reading the max (a deferred transaction takes it too late).
- Catch `sqlite3.IntegrityError` on the `seq` unique constraint and retry the whole append **once** (recompute `prev_hash` from the new max). A second failure is a real error → 500 `INTERNAL_ERROR`.
- Assert `busy_timeout = 5000` is set (Phase 1 PRAGMAs) so the second writer waits instead of failing instantly.
- Test with `ThreadPoolExecutor(max_workers=4)` firing 4 `POST /decisions/run`; assert 4 distinct `seq` and `verify.verified == true`.

---

## 3. Acceptance Criteria (all must exit 0)

```bash
cd trustchain-ai
export TRUSTCHAIN_HMAC_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
uv run pytest tests/test_trace_api.py -v

uv run uvicorn app.main:app --port 8000 &
sleep 2; B=http://127.0.0.1:8000

# 1. run → trace_id
TID=$(curl -sf -X POST $B/api/v1/decisions/run -H 'Content-Type: application/json' \
  -d '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' \
  | python -c "import json,sys;print(json.load(sys.stdin)['trace_id'])")
echo "trace: $TID"

# 2. export has 11 keys + verified true + final present at read
curl -sf $B/api/v1/trace/$TID.json | python -c "
import json,sys; t=json.load(sys.stdin)
keys={'trace_id','borrower_id','schema_version','evidence','conflicts','confidence','policy_check','reasoning_path','outcome','telemetry','integrity'}
assert set(t)==keys, set(t)^keys
assert t['integrity']['verified'] is True
assert t['confidence']['final']==round(0.6*t['confidence']['prior']+0.4*t['confidence']['posterior'])
assert t['outcome']['predicted']=='no_prediction'   # mask-blocked → template, no forecast? NO:
print('export OK')"

# 3. verify clean
curl -sf $B/api/v1/trace/$TID/verify | python -c "
import json,sys; v=json.load(sys.stdin)
assert v['verified'] is True and v['reason']=='ok' and v['blocks_checked']>=1
print('verify OK')"

# 4. TAMPER — edit payload bytes
sqlite3 data/trustchain.db "UPDATE traces SET payload_json='{}' WHERE trace_id='$TID';"
curl -sf $B/api/v1/trace/$TID/verify | python -c "
import json,sys; v=json.load(sys.stdin)
assert v['verified'] is False and v['reason'] in ('hash_mismatch','prev_hash_mismatch')
print('tamper-edit OK', v['broken_at'])"

# 5. re-seed, run 2 decisions, delete head row → head_truncated
uv run python scripts/seed.py
T1=$(curl -sf -X POST $B/api/v1/decisions/run -H 'Content-Type: application/json' -d '{"case_id":"C-0001","proposed_action":"outbound_call","context_time":"2026-12-02T10:00:00+05:30"}' | python -c "import json,sys;print(json.load(sys.stdin)['trace_id'])")
T2=$(curl -sf -X POST $B/api/v1/decisions/run -H 'Content-Type: application/json' -d '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' | python -c "import json,sys;print(json.load(sys.stdin)['trace_id'])")
sqlite3 data/trustchain.db "DELETE FROM traces WHERE trace_id='$T2';"
curl -sf $B/api/v1/trace/$T1/verify | python -c "
import json,sys; v=json.load(sys.stdin)
assert v['verified'] is False and v['reason']=='head_truncated' and v['head_hash_match'] is False
print('tamper-truncate OK')"

# 6. outcome flow (re-seed to repair chain first)
uv run python scripts/seed.py
T3=$(... C-0001 run ...)
curl -sf -X POST $B/api/v1/outcomes -H 'Content-Type: application/json' \
  -d "{\"trace_id\":\"$T3\",\"actual\":\"paid\"}" | python -c "
import json,sys; r=json.load(sys.stdin)
assert r['recorded'] is True and r['success'] is True
assert r['bucket']['alpha']>=3.0
print('outcome OK', r['brier_error'])"
# duplicate → 409
curl -s -o /dev/null -w '%{http_code}\n' -X POST $B/api/v1/outcomes \
  -H 'Content-Type: application/json' -d "{\"trace_id\":\"$T3\",\"actual\":\"paid\"}" | grep -q 409

# 7. calibration (empty-then-populated shapes)
curl -sf $B/api/v1/calibration | python -c "
import json,sys; c=json.load(sys.stdin)
assert len(c['table']['bins'])==3 and c['table']['n']>=1
assert all(isinstance(b['range'],str) for b in c['table']['bins'])
print('calibration OK')"

# 8. error envelope shape
curl -s $B/api/v1/trace/does_not_exist.json | python -c "
import json,sys; e=json.load(sys.stdin)
assert e['code']=='TRACE_NOT_FOUND' and e['status']==404 and 'type' in e
print('problem+json OK')"

# 9. missing HMAC key → 500 on run, health still ok
env -u TRUSTCHAIN_HMAC_KEY bash -c '
  T=$(curl -s -o /dev/null -w "%{http_code}" -X POST http://127.0.0.1:8000/api/v1/decisions/run -H "Content-Type: application/json" -d "{\"case_id\":\"C-0001\",\"proposed_action\":\"outbound_call\",\"context_time\":\"2026-12-02T10:00:00+05:30\"}")
  [ "$T" = "500" ] && echo "key-missing 500 OK"'

kill %1
```

---

## 4. Test Requirements — `tests/test_trace_api.py`

Use FastAPI `TestClient` + a **per-test DB** (`tmp_path` monkeypatch of `DB_PATH`) + a fixed test key constant (a test constant is not a production secret):

| Test | Then |
|---|---|
| `test_append_increments_seq_and_links` | 2 runs → seq 1,2; block2.prev_hash == block1.hmac |
| `test_anchor_row_present_and_keyed` | after 1 run: `__head__` exists, hmac != block hash |
| `test_payload_excludes_integrity_outcome_from_signature` | recompute expected hash over payload-minus-{integrity,outcome} == stored |
| `test_verify_ok` | verified True, reason ok |
| `test_tamper_edit_detected` | UPDATE payload_json → hash_mismatch + broken_at |
| `test_tamper_delete_head` | delete max-seq row → head_truncated, head_hash_match False |
| `test_tamper_seq_gap` | delete middle row → seq_gap |
| `test_tamper_row_swap` | swap `payload_json` between seq 1 and 2 → `broken_at=1` (chain link breaks) |
| `test_verify_wrong_key_fails` | chain built with key A, verify with key B → `verified=false`, `hash_mismatch` |
| `test_concurrent_runs_unique_seq` | 4 parallel runs → 4 distinct seq, chain still verifies |
| `test_verify_empty_chain` | fresh DB, anchor only → empty_chain |
| `test_export_merges_final_and_outcome` | GET .json has `confidence.final` + `outcome.actual=null` pre-outcome |
| `test_export_final_matches_formula` | final == round(0.6p+0.4q) exactly |
| `test_outcome_once_only` | 2nd POST → 409 OUTCOME_ALREADY_RECORDED |
| `test_outcome_no_prediction_409` | human_review trace → 409 NO_PREDICTION |
| `test_outcome_brier_value` | predicted_p=0.62, actual=paid → brier ≈ 0.38² = 0.1444 |
| `test_outcome_moves_bucket` | alpha before+1, posterior increases for paid |
| `test_calibration_shape_and_empty` | bins 3, string ranges, n=0 nulls before outcomes |
| `test_predicted_label_mapping` | automated contact → pay_within_48h; human_review → no_prediction (D15) |
| `test_run_404_unknown_case` | CASE_NOT_FOUND |
| `test_run_422_naive_time` | context_time without offset → 422 |
| `test_run_500_without_key` | env key removed → 500 HMAC_KEY_MISSING (D14) |
| `test_health_ok_without_key` | hmac_key_loaded false, status ok |
| `test_no_key_leakage` | all responses: key hex substring absent |
| `test_problem_envelope_shape` | type/title/status/detail/code/instance present |

---

## 5. Constraints

- Key from env only; `bytes.fromhex`; never logged/echoed
- Sign payload **minus** `integrity`+`outcome` (S5); verify **stored bytes** (S9)
- Anchor: `hmac(key, b"HEAD:" + head_hash)` — no payload bytes in anchor
- Trace insert + anchor update in ONE transaction; failure → rollback, nothing written
- Outcomes append-only; signed trace never rewritten
- `confidence.final` never stored — computed identically at run + read (S14)
- Per-outcome `brier_error` is required (schema NOT NULL); only the 3-bin aggregate table is V2
- RFC 9457 problem+json on every error; `Cache-Control: no-store`; no stack traces
- Calibrations read works without HMAC key

---

## 6. Verification Steps

1. All §3 acceptance blocks pass (paste outputs).
2. Manual tamper theatre for the demo: run 3 decisions → verify green → `sqlite3` edit → verify red naming block → reseed.
3. `python - <<` script: recompute every block hash independently and compare to `verify_chain` output.
4. Confirm `data/trustchain.db-wal` + `-shm` exist; kill server mid-write once → next start re-verifies chain (WAL durability).
5. `git commit -m "feat: phase 4 HMAC trace chain, __head__ anchor, 8 API routes, tamper verify"`.

---

## 7. Review Checklist

- [ ] canonical() exact: sort_keys, separators, ensure_ascii, utf-8
- [ ] sign = HMAC(key, prev_hash + b"\n" + payload_bytes); anchor = HMAC(key, b"HEAD:" + head_hash)
- [ ] verify uses stored bytes; seq continuity; anchor comparison; empty_chain path
- [ ] build_payload: 11 keys; D15 predicted mapping; retrieval subkey; canonical rule IDs
- [ ] outcomes: brier per-outcome (NOT NULL), one-shot 409, bucket upsert, transaction
- [ ] routes: 8 endpoints, extra=forbid, problem+json, no-store, 64 KB body cap
- [ ] key handling: missing → 500 on run/verify/outcome, health unaffected, no echo
- [ ] `final` computed same way on run + export (S14)
- [ ] No forbidden imports; type hints; no `except: pass`

---

## 8. Rollback

```bash
rm app/domain/{trace,outcomes}.py app/api/routes.py
git checkout app/main.py          # back to Phase 3 wiring
```

---

## 9. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — confirm trace/outcomes/routes nodes.

---

## 10. Update `../current-update.md` §8

Evidence rows: verify green/red outputs, tamper-edit + truncate results, outcome 409, key-missing 500. Flip §7 Phase 4 → **DONE**.

---

## 11. Next Phase

**Phase 5 — Viewer UI (functional timeline; run the 11-check UI loop to green).**