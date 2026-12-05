# Phase 1 — Repo Skeleton + Health Endpoint

**Goal:** Create the `trustchain-ai/` repo with exact layout, `pyproject.toml`, `schema.sql`, `db.py`, `main.py`, `seed.py`, minimal `viewer.html`. `uv run uvicorn` serves `GET /api/v1/health` and `GET /` on a seeded SQLite DB with 79 synthetic cases.

**Deadline:** Tonight (2 Dec 2026) — before any TrustChain logic.
**Estimated effort:** 4–5 hours.

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual (run before touching anything)

1. Confirm working directory is `trustchain-ai/` (create it if it does not exist: `mkdir trustchain-ai`).
2. Read `../current-update.md` (live phase state) and `../graphify-out/GRAPH_REPORT.md` (graph must be fresh).
3. If `trustchain-ai/` is a git repo, run `git log --oneline -20`. If not (first run), note it — the repo will be initialized in this phase.
4. If any tests exist, run them once before editing: `uv run pytest -q` (will fail with "no tests" on first run — that is expected, note it).
5. Copy the stage checklist below into `.forge/plan.md` (create `.forge/` at the context-pack root if missing) and tick stages as you go. **Never silently skip a stage** — keep it in the list with a reason.

---

## 1. Orient (Read These First — in this order)

| File | Why |
|---|---|
| `../current-update.md` | Live phase state, decisions D1–D20, evidence log |
| `../graphify-out/GRAPH_REPORT.md` | Graph freshness check |
| `../docs/techstack.md` | **Locked stack**: exact deps + constraints, forbidden list, budgets |
| `../docs/schema.md` | **Normative DDL** — §1 invariants, §2 PRAGMAs, §3 DDL, §4 table contracts, §7 seed contract |
| `../docs/api-design.md` | §1 conventions (error envelope, enums), §11 health shape |
| `../requirements/01-prd.md` | §7 architecture, §8 data model, §14 timeline |
| `../requirements/02-agent-prompt.md` | Step 1 skeleton, repo layout (create exactly this) |
| `../requirements/design.md` | §0 D9, §1 D2, §3 D19, §4 D20 — all locked |

**Do not** read `docs/DESIGN.md` (visual only) for this phase beyond the tokens already in `docs/frontend-design.md`.

---

## 2. Plan — Task Breakdown (with time estimates)

### Task 1.1 — Directory structure (5 min)
```
trustchain-ai/
├── README.md
├── pyproject.toml
├── demo.sh                    # stub now, full version in Phase 6
├── .python-version            # content: 3.12
├── .gitignore
├── .env.example               # TRUSTCHAIN_HMAC_KEY=  (no real key)
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── db.py
│   ├── schema.sql
│   ├── domain/                # empty until Phase 2 (create __init__.py)
│   │   └── __init__.py
│   ├── ai/                    # empty until Phase 3
│   │   └── __init__.py
│   ├── api/                   # empty until Phase 4 (routes.py comes then)
│   │   └── __init__.py
│   └── static/
│       └── viewer.html
├── data/                      # gitignored contents; keep .gitkeep
│   └── .gitkeep
├── scripts/
│   └── seed.py
├── tests/
│   └── __init__.py
└── phases/                    # already exists (execution guides)
```

### Task 1.2 — `pyproject.toml` (15 min)
Exact content (from `docs/techstack.md` §2 — do not add/remove deps):

```toml
[project]
name = "trustchain-ai"
version = "0.1.0"
description = "TrustChain AI - Self-Auditing AI Decision Engine (SNH SpectoV 2026, SNH-AI-05)"
readme = "README.md"
requires-python = "==3.12.*"
dependencies = [
    "fastapi>=0.115,<1.0",
    "uvicorn[standard]>=0.32,<1.0",
    "fastembed>=0.4,<1.0",
    "bm25s>=0.2,<1.0",
    "numpy>=1.26,<3.0",
    "psutil>=6.0,<8.0",
]

[dependency-groups]
dev = [
    "pytest>=8.3,<10.0",
    "httpx>=0.27,<1.0",
    "ragas>=0.3,<1.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --tb=short"
```

> `ragas` may fail to resolve on Python 3.12/Windows. If `uv lock` fails on `ragas`, remove it from dev deps for now and re-add in Phase 6 — retrieval eval runs offline anyway. **Record the change in `current-update.md`.**

**Forbidden deps check:** no `sqlalchemy`, `langchain`, `chromadb`, `requests`, `python-dotenv` (transitive-only via uvicorn is fine), no JS anything.

### Task 1.3 — `app/schema.sql` (20 min)
Copy the DDL **verbatim** from `docs/schema.md` §3 — all 6 tables, all indexes, all CHECK constraints. Prepend:

```sql
PRAGMA user_version = 1;
```

Do not "improve" the DDL. The schema doc is normative. Any mismatch = bug.

### Task 1.4 — `app/db.py` (20 min)

**Code contract:**

```python
"""SQLite connection management. No ORM. One file DB, WAL mode."""
from __future__ import annotations
import sqlite3
from pathlib import Path

DB_PATH = Path("data/trustchain.db")
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

PRAGMAS = [
    "PRAGMA journal_mode = WAL;",
    "PRAGMA foreign_keys = ON;",
    "PRAGMA synchronous = NORMAL;",
    "PRAGMA busy_timeout = 5000;",
    "PRAGMA user_version = 1;",
]

def get_conn(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open a connection with row_factory + PRAGMAs. One per request (Phase 4 wires this into FastAPI Depends)."""
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    for pragma in PRAGMAS:
        conn.execute(pragma)
    return conn

def init_db(db_path: Path = DB_PATH) -> None:
    """Create parent dir, apply schema.sql idempotently. Safe to call on every startup."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
```

**Edge cases:**
- `init_db` is idempotent (`CREATE IF NOT EXISTS` in schema.sql).
- Caller owns closing the connection (contextmanager wrapper comes in Phase 4 with FastAPI `Depends`).

### Task 1.5 — `app/main.py` (30 min)

**Code contract:**

```python
"""FastAPI entrypoint. Health + static viewer. Retrieval index init is lazy (Phase 3)."""
from __future__ import annotations
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from app.db import init_db, get_conn

IST = timezone(timedelta(hours=5, minutes=30))
STATIC_DIR = Path(__file__).parent / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()                      # apply schema.sql (idempotent)
    app.state.rag_mode = "not_built"   # Phase 3 replaces with real index build
    yield
    # shutdown: nothing to close (SQLite conns are per-request)

app = FastAPI(title="TrustChain AI", version="0.1.0", lifespan=lifespan)

def _ist_now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")

@app.get("/api/v1/health")
def health():
    db_status = "ok"
    try:
        conn = get_conn()
        try:
            conn.execute("SELECT 1 FROM cases LIMIT 1").fetchone()
        finally:
            conn.close()
    except Exception:
        db_status = "error"
    hmac_loaded = bool(__import__("os").environ.get("TRUSTCHAIN_HMAC_KEY"))
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "schema_version": "trustchain.v1",
        "hmac_key_loaded": hmac_loaded,          # NEVER return the key itself
        "ollama": {"reachable": False, "model": "qwen2.5:1.5b"},  # Phase 3 adds real probe
        "rag_mode": getattr(app.state, "rag_mode", "not_built"),  # Phase 3 sets "hybrid_rrf" etc.
        "time": _ist_now_iso(),
    }

@app.get("/", response_class=FileResponse, include_in_schema=False)
def viewer():
    return FileResponse(STATIC_DIR / "viewer.html", media_type="text/html; charset=utf-8",
                        headers={"X-Content-Type-Options": "nosniff",
                                 "Referrer-Policy": "no-referrer"})
```

**Why this shape:** `docs/api-design.md` §11 fixes the health JSON exactly — field names, `hmac_key_loaded` boolean, `ollama` subobject. Health must start without the HMAC key (D14: missing key is a request error later, never a startup crash).

### Task 1.6 — `scripts/seed.py` (60 min) — the biggest task
**Seeds 79 cases per `docs/schema.md` §7.** Structure:

```python
"""Seed 79 synthetic cases: 50 base + 9 demo/fixture + 20 replay (known outcomes).
Every case carries data_label='SYNTHETIC'. Idempotent: deletes and recreates the DB."""
import json, random
from datetime import datetime, timezone, timedelta
from pathlib import Path
from app.db import init_db, get_conn, DB_PATH

IST = timezone(timedelta(hours=5, minutes=30))
BASE_TS = "2026-12-02T10:00:00+05:30"   # seed-time anchor; conflict fixtures use exact times below

PERSONAS = ["salaried", "gig_worker", "small_business", "student"]

def ist(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat(timespec="seconds")
```

**Counts (assert at the end):**
- `cases`: exactly **79** (50 base + 9 demo/fixture C-0001..C-0009 + 20 replay)
- `evidence_items`: ≥ 237 (≥3 per case; demo cases get 4–6)
- `consent_ledger`: ≥ 79 (≥1 per case; demo conflict case gets `after_hours_contact` granted=0)
- `calibration_buckets`: 0 (created lazily by outcome recording)
- `traces`: 0 (created by decisions, not seed)
- `outcomes`: 0 (replay outcomes recorded in Phase 6 replay step)

**The 3 hand-built demo cases (exact — these are the video fixtures):**

1. **`C-0001` Clean** — persona `salaried`, 2 missed EMIs, dpd 35, outstanding ₹18,400 (1,840,000 paise), no conflicts. Evidence: `missed_emis=2` (core_ledger, T1), `dpd=35` (core_ledger, T1), `outstanding_paise` (core_ledger, T1), `payment_status="unpaid"` (payment_gateway, T1), `after_hours_consent` present via consent_ledger with `granted=1`. Expect later: high confidence, route `act`.

2. **`C-0002` Conflict** — persona `gig_worker`. Evidence **timestamps are part of the fixture contract** (schema §7):
   - `payment_claim="paid"` from `borrower_chat` (T4), ts `2026-12-02T14:10:00+05:30`
   - `payment_status="unpaid"` from `payment_gateway` (T1), ts `2026-12-02T20:55:00+05:30` (i.e. `ledger_sync_ts` AFTER claim → `CONFLICTING`, not `PENDING_SETTLEMENT`)
   - `payment_claim="promised Friday"` note from `agent_crm_note` (T3)
   - `after_hours_consent` explicit missing row: `field='after_hours_consent'`, `value_json='null'`, `source='consent_ledger'`, T2 — **missing facts are first-class rows** (schema §4.2)
   - Expect later: exactly one `ledger_vs_note` `CONFLICTING` (soft, Tier1 vs Tier4, tier_delta=3)

3. **`C-0003` Night-call Meera** — persona `salaried`, `missed_emis=2`, dpd 41, outstanding ₹18,400, overdue ₹920. Evidence: clean T1 ledger rows only, no conflicts. `context_time` for the demo is `21:00` — passed at request time, not stored.

4. **`C-0004` Insurance (D9, locked in design.md §0)** — `domain='insurance_claim'`:
   - `claim_amount_paise=5000000` (₹50,000) from `policy_document` (T1)
   - `assessed_amount_paise=3500000` (₹35,000) from `claims_adjuster_note` (T3)
   - `claimed_amount_paise=5000000` from `claimant_statement` (T4)
   - `policy_status="ACTIVE"` from `claims_system` (T1)
   - Loan columns all 0. Expect later: one `balance_delta` `BALANCE_MISMATCH` (hard → `escalate_human`, `human_review`).

5. **`C-0005` Waiver request** — persona `small_business`, clean ledger, **`payment_claim` value contains `"settle for 30%"`** from `borrower_chat` (T4). This is the Beat-2 trigger: the LLM draft will echo the waiver request, the citation gate regex fires, no Tier-1 `approved_waiver_token` exists → `REFUSED: UNGROUNDED_WAIVER_CLAIM`. **This case is what makes demo Beat 2 and `test_waiver_refused` reproducible.**

**20 replay cases:** ids `C-0101..C-0120`, 4 personas × 5 outcomes (`paid`, `no_response`, `promise_broken`, `dispute_upheld` — 5 each cycled). Each gets 3+ evidence rows and one consent row. Outcomes are NOT inserted now — Phase 6's replay script runs decisions then `POST /outcomes`.

**50 base cases:** ids `C-1001..C-1050`, deterministic pseudo-random via `random.Random(42)` (reproducible — same seed = same data). Vary `missed_emis` 0–4, `dpd` 0–120, outstanding, personas round-robin.

**Helper for evidence inserts:**

```python
def add_evidence(conn, case_id, ev_id, field, value, source, tier, ts,
                 is_verified=0, meta=None):
    conn.execute(
        """INSERT INTO evidence_items
           (id, case_id, field, value_json, source, trust_tier, ts, ingested_at, is_verified, meta_json)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (ev_id, case_id, field, json.dumps(value), source, tier, ts, BASE_TS, is_verified,
         json.dumps(meta or {})))
```

**Rule:** tier 1/2 rows get `is_verified=1`; tier 3/4 get `0` (schema §4.2).

### Task 1.6b — `scripts/validate_seed.py` (20 min)

A contract gate — fixtures are contract, not decoration. Exit 1 on any drift, so a later phase cannot silently change a demo fixture.

```python
"""Assert the seed contract from docs/schema.md §7. Exit 1 on drift."""
# checks: case count == 79; data_label all SYNTHETIC; C-0002 claim ts 14:10 / sync ts 20:55;
# C-0004 claim_amount_paise == 5000000 and assessed == 3500000; C-0005 contains "settle for 30%";
# >=1 after_hours_consent row with value_json == 'null'; tier1/2 verified, tier3/4 not;
# every *_paise value is an integer; every timestamp ends with +05:30
```

Run it at the end of `seed.py` and in Phase 1 acceptance. Phase 6.5 extends it if new fixtures appear.

### Task 1.7 — `app/static/viewer.html` minimal shell (30 min)
Single file, inline CSS/JS, zero external requests. **This is a shell — Phase 5 builds the full timeline.** But bake in the structure Phase 5 needs:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>TrustChain AI — Self-auditing decision engine</title>
  <style>
    /* Design tokens from docs/frontend-design.md §2 (canvas #fffaf0, ink #0a0a0a, …) */
    :root { --canvas:#fffaf0; --ink:#0a0a0a; --body:#3a3a3a; --muted:#6a6a6a;
            --hairline:#e5e5e5; --surface-card:#f5f0e0; --teal:#1a3a3a;
            --pink:#ff4d8b; --coral:#ff6b5a; --ochre:#e8b94a; --mint:#a4d4c5; }
    body { background:var(--canvas); color:var(--ink);
           font:16px/1.55 Inter,-apple-system,"Segoe UI",Roboto,sans-serif; margin:0; }
    /* … header, hero placeholder, 8 step sections with ids: step-decision,
       step-evidence, step-conflicts, step-confidence, step-policy,
       step-reasoning, step-trace, step-outcome … */
  </style>
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <header>
    <strong>TrustChain AI</strong> — Self-auditing decision engine
    <span class="badge" role="status">SYNTHETIC DATA</span>
    <span id="health-dot" aria-live="polite">● loading</span>
    <nav aria-label="Demo cases">
      <button data-case-id="C-0001">Clean</button>
      <button data-case-id="C-0002">Conflict</button>
      <button data-case-id="C-0003">21:00 Block</button>
      <button data-case-id="C-0004">Insurance</button>
      <button data-case-id="C-0005">Waiver</button>
    </nav>
  </header>
  <main id="main">
    <!-- 8 empty step sections; Phase 5 fills them -->
  </main>
  <script>
    // Phase 1: fetch /api/v1/health every 10s, update #health-dot text+colour.
    // Phase 5: full fetch/render logic.
  </script>
</body>
</html>
```

Include **5** demo buttons now (C-0001..C-0005) — C-0004 insurance and C-0005 waiver are needed by Phases 3/6/7. Budget: header + badge + health dot + empty sections ≤ 150 lines.

### Task 1.8 — `.gitignore`, `.env.example`, `.python-version` (5 min)
```
# .gitignore
data/*.db
data/*.db-wal
data/*.db-shm
data/benchmark.json
data/rag_eval.json
.cache/
.env
__pycache__/
*.pyc
.pytest_cache/
```
**`uv.lock` is NOT gitignored** — it is committed (it is the real version pin, techstack §9).
`.python-version` → single line `3.12`. `.env.example` → `TRUSTCHAIN_HMAC_KEY=`.

### Task 1.9 — `README.md` stub + `demo.sh` stub (10 min)
README: one-liner + 3-command run + honest claims + "100% built 2–6 Dec 2026 in this repo". `demo.sh`: `#!/usr/bin/env bash` + `set -euo pipefail` + TODO comment (full in Phase 6) + exit 0.

### Task 1.10 — git init + first commit (10 min)
```bash
git init && git add -A && git commit -m "chore: phase 1 skeleton (schema, db, health, seed, viewer shell)"
```

---

## 3. Acceptance Criteria (all must exit 0)

```bash
cd trustchain-ai
uv sync                          # installs deps, writes uv.lock
uv run python scripts/seed.py    # prints counts, exits 0
uv run python scripts/validate_seed.py   # exit 0 — fixtures match the contract
# → stdout must show: cases=79 evidence>=237 consent>=79

uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 3

curl -sf http://127.0.0.1:8000/api/v1/health | python -c "
import json,sys; h=json.load(sys.stdin)
assert h['status']=='ok' and h['db']=='ok'
assert h['schema_version']=='trustchain.v1'
assert h['hmac_key_loaded'] is False
assert h['ollama']['model']=='qwen2.5:1.5b'
print('health OK')"

curl -sf http://127.0.0.1:8000/ | grep -q "TrustChain AI" && echo "viewer OK"

python - <<'EOF'
import sqlite3
c = sqlite3.connect("data/trustchain.db")
tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
assert {"cases","evidence_items","consent_ledger","traces","outcomes","calibration_buckets"} <= tables, tables
assert c.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 79
assert c.execute("PRAGMA user_version").fetchone()[0] == 1
assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
assert c.execute("SELECT COUNT(*) FROM cases WHERE data_label!='SYNTHETIC'").fetchone()[0] == 0
assert c.execute("SELECT COUNT(*) FROM evidence_items").fetchone()[0] >= 237
# fixture integrity:
assert c.execute("SELECT COUNT(*) FROM evidence_items WHERE case_id='C-0004' AND field='claim_amount_paise'").fetchone()[0] == 1
assert c.execute("SELECT COUNT(*) FROM evidence_items WHERE case_id='C-0005' AND value_json LIKE '%30%'").fetchone()[0] >= 1
print("db OK")
EOF

kill %1
```

---

## 4. Constraints & Non-Negotiables

- No ORM, no Alembic — `sqlite3` stdlib only; schema change = delete DB + reseed
- Money = integer paise; timestamps ISO 8601 `+05:30`; booleans `0/1` + CHECK
- `TRUSTCHAIN_HMAC_KEY` from env only — never in code/repo/logs
- All data `SYNTHETIC`; deterministic seed (`random.Random(42)`)
- Viewer: no CDN, no framework, inline CSS/JS only
- Health never returns the key; missing key ≠ startup crash (D14)
- Do not invent rule IDs anywhere (no mask logic in this phase anyway)

---

## 5. Test Requirements (this phase)

No pytest tests yet (Phase 6 owns the 6 core tests). But **add `tests/test_smoke.py`** with 2 trivial tests so the pytest wiring is proven:

```python
def test_db_init(tmp_path):
    from app.db import init_db, get_conn
    p = tmp_path / "t.db"
    init_db(p)
    conn = get_conn(p)
    names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "cases" in names and "traces" in names

def test_seed_counts(tmp_path, monkeypatch):
    # run seed against a temp DB by monkeypatching DB_PATH, assert 79 cases
```

Run: `uv run pytest -q` → 2 passed.

---

## 6. Verification Steps (real-artifact evidence)

1. Run every command in §3; paste output into `.forge/plan.md` evidence section.
2. Open `http://127.0.0.1:8000/` in a browser — header, SYNTHETIC badge, 5 demo buttons, health dot turns green with text.
3. `GET /api/v1/health` twice — `time` field advances (proves IST clock works).
4. Delete `data/trustchain.db`, re-run seed — identical counts (idempotency).
5. Stop server. Confirm `data/trustchain.db-wal` exists (WAL mode actually on).

---

## 7. Review Checklist (self-review before calling phase done)

- [ ] `pyproject.toml` deps match `docs/techstack.md` §2 exactly (no extras, none missing)
- [ ] `schema.sql` == `docs/schema.md` §3 verbatim (6 tables, indexes, CHECKs, user_version=1)
- [ ] `db.py` sets all 5 PRAGMAs, `row_factory`, executescript from file
- [ ] `main.py` health shape == `docs/api-design.md` §11 exactly
- [ ] `seed.py`: 79 cases, C-0001..C-0009 fixtures exact (timestamps, missing-consent null row, waiver text, insurance mapping), `Random(42)`, `validate_seed.py` exits 0
- [ ] Missing consent is an explicit `value_json='null'` row (schema §4.2), not an absent row
- [ ] `viewer.html`: tokens correct, 5 buttons, no external requests (check DevTools Network)
- [ ] `.gitignore` excludes DB but NOT `uv.lock`
- [ ] No forbidden imports anywhere; no secrets
- [ ] `git log -1` shows the skeleton commit

---

## 8. Rollback

```bash
rm -rf trustchain-ai/          # nuke and restart; nothing downstream exists yet
```

---

## 9. Graph Update

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```
Confirm: `.py` files and `viewer.html` now appear as code nodes; report newer than edits. Note: `tree_sitter_sql` warning for schema.sql is expected — ignore it.

---

## 10. Update `../current-update.md` §8

Add evidence row: `| 2 Dec 2026 | Phase 1 skeleton | uv sync OK; health OK (hmac_key_loaded=false, rag_mode=not_built); 79 cases, ≥237 evidence, ≥79 consent rows; validate_seed exit 0; viewer loads; pytest smoke 2/2; graph <nodes/edges> |`

Also flip `current-update.md §7` Phase 1 row to **DONE**.

---

## 11. Next Phase

**Phase 2 — Deterministic Core** (`evidence.py`, `scorer.py`, `conflicts.py`, `confidence.py`, `mask.py`, `pipeline.py`). D2/D19/D9 are locked — no blockers.