# Scalability — TrustChain AI

Status: current as of the M3 freeze (3 Dec 2026). Every number here is measured on
this machine, not modelled.

## 1. What the system is today

| Layer | Implementation | Concurrency model |
|---|---|---|
| API | FastAPI on Uvicorn (`app/main.py`) | one process, async routes |
| Store | SQLite in WAL mode (`app/db.py`, `app/schema.sql`) | one connection per request, `busy_timeout=5000` |
| Retrieval | Qdrant embedded at `data/qdrant_db` (`app/ai/rag.py`) | built once at startup, process-local |
| Provenance | Kùzu embedded (`app/domain/graph_store.py`) | process-local |
| UI | single `viewer.html`, no build step | static file + fetch |
| MCP | in-process proxy (`app/mcp/proxy.py`) | one upstream session per proxy |

This is the right shape for a local-first deployment: zero infrastructure, one command to run,
and the audit trail is a real HMAC chain rather than a log line. It is **not** a
horizontally scalable deployment yet. The limits below are explicit so nobody
discovers them in a demo.

## 2. Measured baseline

| Metric | Value | How measured |
|---|---|---|
| Initial HTML transfer | 147.7 KB | `viewer.html` on disk |
| Vendor JS on first paint | 0 KB (was 294.9 KB) | Chart 201.1 KB + dagre 93.8 KB now lazy |
| First-load JS reduction | 66% | 432 KB → 148 KB |
| Seeded database | 528 KB | 79 cases, 247 evidence, 81 consent |
| Test suite | 127 passed, 3 skipped | `uv run pytest -q` |
| Live E2E checks | 45/45 | `scripts/e2e_live.py` |
| Idle poll cost | 0 bytes | `ETag` → `304` on unchanged `/api/v1/runs` |

## 3. What shipped in this pass

1. **Conditional polling on `/api/v1/runs`** — the response carries a
   `blake2b` ETag; a matching `If-None-Match` returns `304` with an empty body.
   The 3 s live view now costs a header exchange instead of a full JSON payload
   when nothing changed (`app/api/routes.py`, `get_runs_list`).
2. **Visibility-aware polling** — the viewer skips the timer while the tab is
   hidden and refreshes once on return (`viewer.html`, `visibilitychange`).
3. **Lazy vendor JS** — Chart.js and dagre load on first use of the analytics or
   run-graph view, not on page load (`viewer.html`, `loadScript`/`ensureChart`).
4. **Indexes already present** — `agent_steps(run_id, step_index)`,
   `traces(case_id, seq)`, `outcomes(case_id, recorded_at)`, `evidence_items(case_id, field)`.

## 4. Where it breaks first

Ranked by the order a real deployment would hit them.

### 4.1 Single writer (first wall)
SQLite allows one writer at a time. Writes are short and wrapped in
`begin_immediate` (approval leases, outcomes), so the demo is fine, but a burst
of concurrent trace writes serialises behind `busy_timeout=5000`.
**Add when needed:** move to PostgreSQL 18 and keep the same repository
functions. The SQL is already isolated in `app/domain/*` and `app/db.py`; no ORM
to unwind. Add `psycopg` + a connection pool, and change `?` placeholders to
`%s` (or use a small dialect shim).

### 4.2 Process-local vector index
Qdrant runs in embedded mode against a local path. Two Uvicorn workers would
open the same path twice. Today the app must run with **one worker**.
**Add when needed:** point `RetrievalIndex` at a Qdrant server (`qdrant_path`
already accepts a URL string — see `app/ai/rag.py`), then scale workers freely.

### 4.3 Run list is a full scan of the recent window
`list_runs` groups every run with a `LEFT JOIN` on steps and outcomes, ordered by
`created_at`, capped at 100 (`app/domain/agent_trace.py`). It is fine at 79 runs
and will stay fine into the thousands. It is not a cursor API.
**Add when needed:** keyset pagination — `WHERE (created_at, run_id) < (?, ?)`
with an index on `agent_runs(created_at DESC, run_id)`, returning `next_cursor`.

### 4.4 Chain verification is O(steps) per call
`verify_agent_chain` re-walks every step and recomputes HMACs on each
`/runs/{id}/verify` and on run detail. A 200-step run is trivial; a 100k-step
ledger is not.
**Add when needed:** cache the verified prefix hash per run
(`(run_id, last_step_hash) → verified_at`) and only verify the tail. Invalidate
on any new step, which the HMAC chain already makes detectable.

### 4.5 Demo-scale graph store
Kùzu is embedded and single-process, like Qdrant. Read-only Cypher is guarded,
which is the important part.
**Add when needed:** keep Kùzu for local demos, add a Postgres recursive-CTE
fallback or a read replica for the hosted path.

## 5. Deliberately not done

- **SSE / WebSocket push.** ETag polling is 20 lines and works behind every
  proxy. A push channel needs a broker, reconnect logic, and a second data path
  to test — not worth the risk before the 6 Dec freeze.
- **Redis cache.** There is nothing expensive enough to cache yet; the ETag
  already removes the repeated payload.
- **Horizontal autoscaling.** Blocked by 4.1 and 4.2; solve those first.
- **Front-end framework / build step.** The single file is 148 KB, has no
  dependency tree, and can be served by any static host. Splitting it would add
  a toolchain without improving the demo.

## 6. Capacity estimate (honest)

| Workload | Comfortable | Degrades at |
|---|---|---|
| Demo / judging | 1–5 concurrent viewers | — |
| Pilot (single lender, one region) | ~20 req/s reads, ~5 writes/s | SQLite writer contention |
| Multi-tenant SaaS | not supported | 4.1 + 4.2 |

The claim we can defend is **compliance-by-design for a single-tenant pilot**,
not "web-scale". Scaling is a Postgres + Qdrant-server migration, and the code
is shaped to allow it: domain logic owns the SQL, adapters are swappable, and no
route talks to a database driver directly.
