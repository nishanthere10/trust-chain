# TrustChain AI

Developer-first, domain-agnostic AI trace debugger — **SNH SpectoV 2026**, problem `SNH-AI-05`, registration `SNH-YLVDNAQT`.

TrustChain helps developers explicitly instrument TypeScript and Python AI applications, inspect recorded model/retrieval/tool/policy events, replay the captured flow without re-running side effects, and verify stored trace integrity. Capture is metadata-only by default; content is opt-in and redacted. The existing deterministic loan-recovery decision system remains a synthetic compatibility example, not a requirement for generic tracing.

- All demo data is **synthetic**. No real bank or borrower data.
- The legacy example is **compliance-by-design** — not a guarantee of compliance.
- The only one of the five surveyed that closes the loop (evidence → conflict → confidence → mask → retrieval → gate → trace → outcome).
- Submission target: **6 Dec 2026, noon IST**.

## Quickstart (three commands)

```bash
uv sync
uv run python scripts/seed.py
uv run uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000/> and check <http://127.0.0.1:8000/api/v1/health>. The synthetic decision demo remains available; generic trace capture is a separate additive API and SDK feature.

```bash
uv run python scripts/validate_seed.py   # seed-contract gate, exit 0
uv run pytest -q                         # current evidence: 151 passed, 3 skipped
```

## Full Demo (one command)

```bash
export TRUSTCHAIN_HMAC_KEY="$(python -c 'import secrets;print(secrets.token_hex(32))')"
python demo_full.py
```

Or with the bash script:

```bash
bash demo.sh
```

**The demo runs the full golden path:**
1. Seeds 79 synthetic cases (50 base + 9 demo/fixture + 20 replay)
2. Validates seed contract
3. Starts server with HMAC-SHA256 audit chain
4. Runs 5 demo cases (clean, conflict, 21:00 block, insurance, waiver)
5. Verifies trace chain integrity
6. Records outcome + updates calibration
6. Tamper-check: edits a payload → chain turns red

## Existing decision API (legacy compatibility surface)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/health` | Health + schema + HMAC + Ollama + RAG mode |
| `POST` | `/api/v1/decisions/run` | Run stages 1–6, append trace block, return `trace_id` |
| `GET` | `/api/v1/trace/{id}.json` | Export trace (11 keys: evidence, conflicts, confidence, policy, reasoning, outcome, telemetry, integrity) |
| `GET` | `/api/v1/trace/{id}/verify` | Verify HMAC chain + `__head__` anchor |
| `POST` | `/api/v1/outcomes` | Record outcome (paid/no_response/promise_broken/dispute_upheld), Brier score, update calibration buckets |
| `GET` | `/api/v1/calibration` | 3-bin reliability table + persona/action Beta buckets |
| `GET` | `/api/v1/cases/{id}` | Case master + evidence + consent + latest trace/outcome |
| `GET` | `/` | Static viewer (same-origin) |

Generic passive trace routes are additive under `/api/v1/debug/traces`: create, append events, complete, list, detail/export, verify, and delete. See [`../docs/api-design.md`](../docs/api-design.md) and [`../docs/adr/0001-domain-agnostic-debug-traces.md`](../docs/adr/0001-domain-agnostic-debug-traces.md) for auth, limits, and exact contracts.

TypeScript SDK: [`../packages/sdk-ts/README.md`](../packages/sdk-ts/README.md) · Python SDK: [`../packages/sdk-py/README.md`](../packages/sdk-py/README.md).

## Architecture

```
app/
├── main.py              # FastAPI entrypoint, middleware, error handlers
├── api/debug_routes.py  # Additive generic debug-trace API
├── db.py                # SQLite (WAL, check_same_thread=False), shared begin_immediate()
├── domain/
│   ├── core.py          # EvidenceGraph, Case, Consent, DomainConfig, load_evidence_graph
│   ├── decide.py        # Mask, Conflicts, Scorer, Confidence, Pipeline, CitationGate
│   ├── trace.py         # Legacy decision HMAC chain and __head__ anchor
│   ├── debug_trace.py   # Generic signed trace storage, append/export/verify
│   └── outcomes.py      # Outcome recording, Brier, Beta-binomial buckets, 3-bin table
├── ai/
│   ├── rag.py           # bm25s + FastEmbed + RRF(k=60) top-5, build_query_text
│   ├── ollama_client.py # Minimal stub (Ollama not installed; template path used)
│   ├── templates.py     # Pre-approved message templates
│   └── full_pipeline.py # Stages 1–6 orchestration
├── api/routes.py        # All 8 endpoints with RFC 9457 errors
└── static/viewer.html   # Existing decision/run viewer plus generic trace views (in progress)
```

## Key Features

| Feature | Implementation |
|---------|----------------|
| **Deterministic core** | Evidence → Scorer (D19) → Conflicts (D2) → Mask (D2) → Confidence (60/40 blend) |
| **Citation gate (F9)** | Subset check + waiver refusal + Tier-1 token bypass; `< 2 ms` |
| **RAG (Phase A)** | bm25s + FastEmbed + RRF(k=60) top-5; golden set Recall@5=1.0 |
| **Audit chain** | HMAC-SHA256 per block + `__head__` anchor (`HMAC(key, "HEAD:" + head_hash)`) |
| **Tamper detection** | Edit → `hash_mismatch`; Truncate → `head_truncated`; Gap → `seq_gap`; Swap → `hash_mismatch`; Wrong key → `hash_mismatch` |
| **Outcomes** | One-shot, Brier `(p - y)²`, Beta-binomial buckets (α₀=β₀=2), 3-bin reliability table |
| **Concurrency** | `BEGIN IMMEDIATE` + retry on `seq` race; 4 parallel appends → unique seqs |

## Benchmarks (measured, not modelled)

| Scenario | Path | p50 | p95 | Budget |
|----------|------|-----|-----|--------|
| 21:00 call block | Mask hit, no LLM | 0.7 ms | 1.0 ms | < 200 ms |
| Morning nudge | Template path | 21.4 ms | 25.0 ms | < 6 s |
| Conflict + waiver | Template + gate | 19.6 ms | 31.2 ms | < 6 s |

*Ollama not installed; template path used. Tokens = 0. App RSS ~44 MB. Ollama RSS = N/A.*

## Retrieval Quality (golden set, 20 queries)

| Metric | Phase A (RRF) | V2 Target |
|--------|---------------|-----------|
| Recall@5 | **1.0000** | ≥ 0.95 |
| MRR | **1.0000** | — |
| Exact hit rate | **1.0000** | — |

**Release gate: Recall@5 = 1.0 → PASSED**

## Tests

```bash
uv run pytest -q
# Current evidence: 151 passed, 3 skipped (Ollama unavailable)
```

**Core tests (PRD F3/F5/F9/F6/F7):**
- `test_conflict_flagged` — C-0002 conflict CONFLICTING soft
- `test_night_call_blocked` — C-0003 blocked, rule 454Y(4), e2e < 200 ms
- `test_waiver_refused` — C-0005 gate refused (skipped when Ollama absent; tested via injected draft)
- `test_trace_exports_and_verifies` — 11-key export + chain verify ok
- `test_tamper_turns_ledger_red` — edit → hash_mismatch, truncate → head_truncated
- `test_outcome_moves_confidence` — bucket α=2→3, posterior > 0.5

## Seed Data (79 cases)

| Set | Count | Description |
|-----|-------|-------------|
| Base | 50 | Random personas, missed EMIs, DPD, amounts |
| Demo/Fixture | 9 | C-0001 clean, C-0002 conflict, C-0003 Meera 21:00, C-0004 insurance, C-0005 waiver, C-0006 ₹5 drift, C-0007 settlement lag, C-0008 distress, C-0009 after-hours consent |
| Replay | 20 | C-0101..C-0120 with known outcomes (5× each: paid, no_response, promise_broken, dispute_upheld) |

Run: `uv run python scripts/seed.py` → asserts 79 cases, 247+ evidence, 81+ consent.

## Viewer

Open `http://127.0.0.1:8000/` — 8 interactive sections:

1. **Hero** — 5 case buttons, live health dot
2. **Decision** — route, blocked, final action, scheduled, citation gate, e2e
3. **Evidence** — table with tier badges (T1–T4)
4. **Conflicts** — flag/severity chips, nodes, tier Δ, penalty
5. **Confidence** — 60/40 waterfall bar, band, route, penalty, missing fields
6. **Policy** — rule ID chips, proposed vs final, scheduled
7. **Reasoning** — retrieval, scorer codes, cited rules, draft, LLM summary, gate
8. **Trace** — meta + **Verify Chain** button
9. **Outcome** — form to record actual outcome + brier + bucket

**Design tokens:** `--canvas`, `--ink`, `--teal`, `--ochre`, `--coral`, `--mint`, `--lavender`, `--peach`, spacing/rounded/typography scales from `docs/design.md`. WCAG AA verified.

## Configuration

| Env var | Required | Description |
|---------|----------|-------------|
| `TRUSTCHAIN_HMAC_KEY` | No | 64-char hex; if absent, chain routes return `500 HMAC_KEY_MISSING`, health shows `hmac_key_loaded: false` |

## Project Structure

```
trustchain-ai/
├── app/                    # FastAPI application
│   ├── ai/                 # RAG, Ollama stub, templates, full pipeline
│   ├── api/                # 8 REST endpoints (RFC 9457)
│   ├── domain/             # Core logic (evidence, mask, conflicts, confidence, trace, outcomes)
│   ├── static/viewer.html  # Vanilla JS viewer
│   ├── main.py             # Entrypoint + middleware + health + viewer
│   └── db.py               # SQLite connection pool + begin_immediate
├── scripts/
│   ├── seed.py             # 79 synthetic cases (idempotent)
│   ├── validate_seed.py    # Seed contract gate
│   ├── replay.py           # 20-case outcome replay via HTTP
│   ├── bench_scenarios.py  # 3 scenarios × 10 runs (p50/p95, RAM, tokens)
│   └── eval_rag.py         # 20 golden queries (Recall@5 gate)
├── tests/                  # 76 tests (73 passed, 3 skipped)
│   ├── test_deterministic.py
│   ├── test_rag.py
│   ├── test_gate.py
│   ├── test_trace_api.py
│   └── test_trustchain.py  # 6 PRD core tests
├── data/                   # SQLite DB (gitignored)
├── demo.sh                 # Bash demo (POSIX, Git Bash on Windows)
├── demo_full.py            # Python demo (reliable JSON, no shell issues)
└── pyproject.toml          # uv dependencies (Python 3.12)
```

## Honesty Rules (non-negotiable)

1. All data is **synthetic**; no real bank/borrower data ever used.
2. **compliance-by-design** — never "guaranteed compliant".
3. **The only one of the five surveyed that closes the loop** — never "world's first".
4. Every demo number **measured**, never modelled.
5. Say **Meera 62** — never hardcode or claim "always 62".
6. Blank in benchmarks > fake numbers.
7. Every number shown to judges reproducible with one command.

## Submission (SNH SpectoV 2026)

- **Deadline:** 6 Dec 2026, noon IST
- **Repo:** `https://github.com/nishanthere10/trust-chain` (private until Phase 8 freeze)
- **Target:** `SNH-AI-05`, reg `SNH-YLVDNAQT`

## V2 Agentic Middleware Layer (Domain-Agnostic & Model-Agnostic)

TrustChain AI also runs as a universal agentic trust layer across **online and local LLMs** (`Gemini`, `OpenAI`, `Anthropic`, `Groq`, `OpenRouter`, `Ollama`, or deterministic fallback) and **any project domain** via declarative packs (`packs/generic_agent.json`, `packs/coding_agent.json`, `packs/rbi_loan_recovery.json`, `packs/insurance_claim.json`):

- **Multi-Step Runs API:** `/api/v1/runs`, `/api/v1/runs/{id}/evidence`, `/api/v1/runs/{id}/evaluate`, `/api/v1/runs/{id}/steps`, `/api/v1/runs/{id}/verify`, `/api/v1/runs/{id}/explain`, `/api/v1/runs/{id}/outcome`, `/api/v1/packs`
- **MCP Server (`stdio` + Streamable HTTP `/mcp`):** `uv run trustchain-mcp --transport stdio` (or `--transport streamable-http`)
- **Hybrid TypeScript `npm` SDK (`../packages/sdk-ts/`):** standalone local HMAC chain + conflict/confidence/policy engine with optional connection to this Python engine for Qdrant/FlashRank RAG & Kùzu lineage.
- **Workbench UI:** Open `http://127.0.0.1:8000/` and switch to **Agent Runs (v2)** to inspect step-by-step reasoning, considered/rejected alternatives, SVG provenance graphs, and F8 blame attribution.

## License

MIT — see `LICENSE`. Third-party notices in `THIRD_PARTY_NOTICES.md`.