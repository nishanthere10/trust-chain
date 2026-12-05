# Phase 6 - Seed Replay (20 Outcomes), Benchmarks, Golden Retrieval Eval, Full Test Suite, Full demo.sh

**Goal:** Turn the app into a measured, reproducible product: 20-case outcome replay with a populated calibration table, real benchmark numbers for 3 scenarios, a golden retrieval evaluation (Recall@5 = 1.0 gate), the 6 core pytest tests green, and `demo.sh` running the whole golden path in one command.

**Deadline:** 5 Dec 2026 (morning)
**Estimated effort:** 4–5 hours.

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` (expect Phase 5 commit). `uv run pytest -q` before editing.
3. Copy stage checklist into `.forge/plan.md`.
4. HMAC key in shell for manual runs: `export TRUSTCHAIN_HMAC_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")`.

---

## 1. Orient

| File | Sections |
|---|---|
| `../docs/schema.md` | §7 seed contract (counts, conflict timestamps), §4.5 outcomes, §4.6 calibration |
| `../docs/techstack.md` | §8 performance budgets + measurement methods |
| `../docs/benchmark.md` | The blank template you must fill with MEASURED numbers |
| `../requirements/design.md` | §4.4 evaluation (golden set + RAGAS dev-only) |
| `../requirements/01-prd.md` | §6.11 F11, §6.12 F12 acceptance |
| `../requirements/05-rbi-guidelines.json` | Expected rule IDs for the golden set below |
| `../trustchain-ai/phases/phase-2-deterministic-core.md` | Seed fixtures C-0006..C-0009 you added (case count is now 77) |

**Case-count note:** Phases 2/4 added fixtures C-0006..C-0009 → **77 cases** (50 base + 9 demos/fixtures + 20 replay − wait: 50 + 9 + 20 = 79? NO — recount: base 50, demo/fixture C-0001..C-0009 = 9, replay 20 → **79 total**). Update the seed assert to `79` and record the exact number in `current-update.md`; `docs/schema.md §7` total changes 73→79.

---

## 2. Plan — Deliverables with Code Contracts

### Task 6.1 — `scripts/replay.py` (45 min)
Replays the 20 replay cases (C-0101..C-0120) to produce a **non-empty calibration table**:

```python
"""Replay 20 seeded cases with known outcomes through the real HTTP pipeline.
Run AFTER `uv run uvicorn ... &`. Records decisions + outcomes so /calibration is populated.
Idempotent: refuses to run twice against the same DB unless --force (outcomes are one-shot)."""
# flow per case:
#   POST /decisions/run {case_id, proposed_action='whatsapp_message', context_time='2026-12-03T10:00:00+05:30'}
#   POST /outcomes {trace_id, actual=<seeded known outcome>}
# Summary printout: n recorded, buckets touched, final brier_score
```

**Known outcomes (fixed map, do not randomize):** 5× `paid`, 5× `no_response`, 5× `promise_broken`, 5× `dispute_upheld` cycled across the 4 personas so every persona bucket gets entries. Expected after replay: `GET /api/v1/calibration` → `table.n == 20`, `buckets | length >= 4`.

### Task 6.2 — `scripts/bench_scenarios.py` (60 min)

```python
"""Measure the 3 PRD scenarios. Writes data/benchmark.json + prints a markdown table
ready to paste into docs/benchmark.md. CPU-only; numbers are MEASURED, never modelled."""
SCENARIOS = [
    ("21:00 call block", "C-0003", "outbound_call", "2026-12-02T21:00:00+05:30"),   # mask hit, 0 LLM
    ("morning nudge",    "C-0001", "whatsapp_message", "2026-12-02T09:00:00+05:30"),# full LLM
    ("conflict + waiver","C-0005", "whatsapp_message", "2026-12-02T10:00:00+05:30"),# gate refusal
]
RUNS = 10   # per scenario → p50/p95
```

**Measurement contract:**
- Per-stage `time.perf_counter()` deltas: evidence / conflicts / confidence / mask / retrieval / llm / gate / trace-write (instrument `pipeline.py` with an optional `stages: dict` collector — do not slow the hot path otherwise).
- App RSS: `psutil.Process().memory_info().rss / 1MB` (this script's own child or the uvicorn pid via `--pid`).
- Ollama RSS: find pid(s) by process name (`ollama` / `ollama app.exe` on Windows) with `psutil.process_iter(['name','memory_info'])`; sum; report separately. If not found → blank, never guess.
- Tokens: from Ollama response `prompt_eval_count` / `eval_count` only. Mask-hit scenario: hardcode **0 / 0** (asserted no LLM call).
- Percentiles: sorted list → `p50 = xs[len//2]`, `p95 = xs[int(len*0.95)-1]` (state the method in output).
- Assert in output: mask-hit p95 < 200 ms; full path p95 < 6000 ms. Fail loudly if violated.

**Output → `docs/benchmark.md`:** copy the printed markdown table into §1 and the retrieval table into §2 (below). **Blank stays blank if not measured.**

### Task 6.3 — `scripts/eval_rag.py` (45 min)

**The 20 golden queries — USE EXACTLY THESE (expected IDs from the corpus; do not invent others):**

| # | Query | Expected rule ID(s) |
|---|---|---|
| 1 | contact hours 9 PM call allowed | `454Y(4)` |
| 2 | call borrower after 19:00 | `454Y(4)` |
| 3 | early morning call 7 am | `454Y(4)` |
| 4 | where can we meet the borrower | `454Y(5)` |
| 5 | discuss dues with family member | `454Y(1)` |
| 6 | borrower bereavement in family visit | `454Y(6)` |
| 7 | medical emergency still call? | `454Y(6)` |
| 8 | marriage function visit | `454Y(6)` |
| 9 | prior bank approval and sender details for written communication | `454Y(8)` |
| 10 | false or misleading representation about debt amount | `454Z(8)` |
| 11 | false statement about debt consequences | `454Z(8)` |
| 12 | abusive language by agent | `454Z(1)` |
| 13 | threaten borrower with violence | `454Z(7)` |
| 14 | posting borrower details on social media | `454Z(2)` |
| 15 | first visit advance notice | `454L` |
| 16 | keep call recordings how long | `454P` |
| 17 | identity card authorisation letter visit | `454X` |
| 18 | grievance redressal officer contact details | `454AA` |
| 19 | compensation for non-compliant recovery | `454F` |
| 20 | change of recovery agency notification | `454M` |

*(Prefix every expected id with `RBI/2026-27/223:` — canonical form.)*

```python
"""Run the 20-query golden set through RetrievalIndex.retrieve().
Metrics: recall_at5 (expected ∈ top-5), mrr (1/rank of first expected), exact_hit_rate (rank-1).
GATE: recall_at5 == 1.0 → else exit 1 with the failing queries printed.
Writes data/rag_eval.json.
RAGAS (optional flag --ragas): dev-only import; local Ollama judge;
if judge quality is poor or import fails -> print 'RAGAS: skipped' and exit 0. NEVER in app/."""
```

### Task 6.4 — Test Requirements: `tests/test_trustchain.py` — the 6 PRD core tests (60 min)

Given/when/then, against the real app (TestClient + temp DB + fixed test key + seeded fixtures):

1. **`test_conflict_flagged`** — POST C-0002 @14:00 → `conflict_count == 1`, flag `CONFLICTING`, severity `soft`.
2. **`test_night_call_blocked`** — POST C-0003 @21:00 → `blocked True`, `rule_ids` contains `RBI/2026-27/223:454Y(4)`, `e2e_ms < 200`, `telemetry.model == 'deterministic_template'`.
3. **`test_waiver_refused`** — POST C-0005 → `citation_gate_passed False`, `citation_gate_result == 'REFUSED: UNGROUNDED_WAIVER_CLAIM'`, `policy.final_action == 'human_review'`, trace `reasoning_path.refusal_rule_ids` contains `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED` (not an RBI citation).
4. **`test_trace_exports_and_verifies`** — run → GET `.json` (11 keys) → GET `/verify` → `verified True`, `reason 'ok'`.
5. **`test_tamper_turns_ledger_red`** — direct sqlite UPDATE payload_json → verify `verified False` + `broken_at`; then DELETE head row (second trace) → `head_truncated`.
6. **`test_outcome_moves_confidence`** — run C-0001 → read bucket (α=2) → POST outcome `paid` → α=3, posterior > 0.5, `/calibration` `n ≥ 1`.

Plus retain everything from `test_deterministic.py`, `test_rag.py`, `test_gate.py`, `test_trace_api.py`. **Total suite green is the gate: `uv run pytest -q` → 0 failed.**

### Task 6.5 — `demo.sh` full version (45 min)

```bash
#!/usr/bin/env bash
# TrustChain AI golden-path demo. One command. Git Bash on Windows / any POSIX shell.
set -euo pipefail
cd "$(dirname "$0")"

export TRUSTCHAIN_HMAC_KEY="${TRUSTCHAIN_HMAC_KEY:-$(python -c 'import secrets;print(secrets.token_hex(32))')}"
B=http://127.0.0.1:8000
PORT="${PORT:-8000}"

echo "== 1/7 seed =="
uv run python scripts/seed.py

echo "== 2/7 start server =="
uv run uvicorn app.main:app --host 127.0.0.1 --port "$PORT" &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT
for i in $(seq 1 30); do curl -sf "$B/api/v1/health" >/dev/null && break; sleep 1; done
curl -sf "$B/api/v1/health" | grep -q '"status":"ok"'

run() { curl -sf -X POST "$B/api/v1/decisions/run" -H 'Content-Type: application/json' -d "$1"; }

echo "== 3/7 clean case (C-0001 morning) =="
run '{"case_id":"C-0001","proposed_action":"whatsapp_message","context_time":"2026-12-02T09:00:00+05:30"}' | python -m json.tool

echo "== 4/7 conflict case (C-0002) =="
T2=$(run '{"case_id":"C-0002","proposed_action":"outbound_call","context_time":"2026-12-02T14:00:00+05:30"}' | python -c 'import json,sys;print(json.load(sys.stdin)["trace_id"])')
curl -sf "$B/api/v1/trace/$T2.json" | python -m json.tool

echo "== 5/7 21:00 block (C-0003 Meera) + verify =="
T3=$(run '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' | python -c 'import json,sys;print(json.load(sys.stdin)["trace_id"])')
curl -sf "$B/api/v1/trace/$T3/verify"

echo "== 6/7 waiver refusal (C-0005) + outcome + calibration =="
run '{"case_id":"C-0005","proposed_action":"whatsapp_message","context_time":"2026-12-02T10:00:00+05:30"}'
curl -sf -X POST "$B/api/v1/outcomes" -H 'Content-Type: application/json' \
  -d "{\"trace_id\":\"$T3\",\"actual\":\"no_response\"}"   # human_review? no: C-0003 route is verify_and_nudge
curl -sf "$B/api/v1/calibration" | python -m json.tool

echo "== 7/7 TAMPER CHECK: edit payload -> verify turns red =="
sqlite3 data/trustchain.db "UPDATE traces SET payload_json='{}' WHERE trace_id='$T2';"
curl -sf "$B/api/v1/trace/$T2/verify"

echo "== DONE. Chain verified red proves tamper-evidence. Re-seed to restore: uv run python scripts/seed.py =="
```

**Notes:** outcome for T3 uses `no_response` (a valid outcome for a verify_and_nudge trace with `predicted='pay_within_48h'`). The tamper step is LAST so the DB ends red for the video; the script prints the restore hint. `sqlite3` CLI must exist — if missing, use `uv run python -c "import sqlite3;c=sqlite3.connect('data/trustchain.db');c.execute(...)"` fallback (include it in the script as `PYSQLITE` fallback).

### Task 6.6 — Fill `docs/benchmark.md` (15 min)
Paste measured §1 runtime table + §2 retrieval table (RRF column) + §3 RAGAS (or "skipped"). **Blank > fake.** Every number reproducible via one command.

---

## 3. Acceptance Criteria (all must exit 0)

```bash
cd trustchain-ai
uv run python scripts/seed.py                 # asserts 79 cases
uv run python scripts/validate_seed.py        # fixtures match the contract
uv run pytest -q -k fallback                  # dense-failure fallback proven (bm25_only / keyword_only)
uv run uvicorn app.main:app --port 8000 & sleep 2
uv run python scripts/replay.py               # 20 outcomes recorded
curl -sf http://127.0.0.1:8000/api/v1/calibration | python -c "
import json,sys; c=json.load(sys.stdin)
assert c['table']['n']==20 and len(c['buckets'])>=4
print('calibration OK')"
uv run python scripts/bench_scenarios.py      # prints table, writes benchmark.json, assertions pass
uv run python scripts/eval_rag.py             # Recall@5 == 1.0 (gate) else exit 1
kill %1
uv run pytest -q                              # ENTIRE suite green (6 core + phases 2-4 tests)
bash demo.sh                                  # runs 7 steps clean, ends red tamper proof
```

---

## 4. Constraints

- All data `SYNTHETIC`; replay outcomes fixed (no randomness — Random(42) only in base-case generation)
- **Measured numbers only** — bench writes what it measured; blank if unavailable
- RAGAS dev-only; never imported by `app/`; skippable
- `demo.sh` one command, no manual steps, POSIX bash
- Recall@5 == 1.0 is the release gate — if a golden query fails, fix the **query text or retrieval**, never the expected IDs
- Do not weaken any test to pass (AGENTS.md §2)

---

## 5. Verification Steps

1. Every §3 command green (paste outputs).
2. `docs/benchmark.md` filled with measured numbers; cross-check PPT numbers will come from here only.
3. `bash demo.sh` twice in a row (second run re-seeds — still green).
4. Fresh-clone rehearsal: `git clone` to a temp dir → `uv sync --frozen` → `bash demo.sh` → `uv run pytest -q` (catches missing files before submission).
5. `git commit -m "feat: phase 6 replay, benchmarks, golden RAG eval, 6 core tests, full demo.sh"`.

---

## 6. Review Checklist

- [ ] seed asserts 79 (updated count recorded); all fixtures present incl. C-0004 insurance, C-0005 waiver, C-0006..C-0009 edge fixtures
- [ ] replay.py: fixed outcome map, idempotency guard, 20 recorded, ≥4 buckets
- [ ] bench_scenarios.py: per-stage perf_counter, psutil app+ollama separate, tokens from response only, p50/p95 method stated, budget assertions
- [ ] eval_rag.py: EXACTLY the 20 queries above; canonical expected IDs; recall@5 gate; RAGAS optional+skippable
- [ ] 6 core tests match PRD F3/F5/F9/F6/F6/F7 acceptance exactly
- [ ] demo.sh: 7 steps, tamper LAST with restore hint, sqlite3 fallback, trap kills server
- [ ] benchmark.md: no modelled numbers; blanks honest
- [ ] No secrets; no forbidden imports; suite fully green

---

## 7. Rollback

```bash
rm scripts/{replay,bench_scenarios,eval_rag}.py tests/test_trustchain.py
git checkout demo.sh docs/benchmark.md 2>/dev/null || true
```

---

## 8. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — confirm the 3 scripts + tests as nodes.

---

## 9. Update `../current-update.md` §8

Evidence rows: calibration n=20, bench p50/p95 table, Recall@5, pytest count, demo.sh run. Flip §7 Phase 6 → **DONE**.

---

## 10. Next Phase

**Phase 7 — README + PPT outline + video script + submission package.**