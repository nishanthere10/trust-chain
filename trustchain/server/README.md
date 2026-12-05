# TrustChain AI

Developer-first, domain-agnostic AI trace debugger — **SNH SpectoV 2026**, problem `SNH-AI-05`, registration `SNH-YLVDNAQT`.

TrustChain provides generic TypeScript and Python trace capture plus a self-hosted viewer for inspecting recorded AI events and verifying stored integrity. Capture is metadata-only by default; content is opt-in and redacted. For SNH-AI-05, the featured demonstration is a synthetic decision → signed outcome → verified calibration journey linked to a generic SDK trace by an explicit caller-side correlation ID. The SDK remains domain-agnostic: it does not infer decision semantics or make decisions.

- All demo data is **synthetic**. No real bank or borrower data.
- The legacy example is **compliance-by-design** — not a guarantee of compliance.
- The only one of the five surveyed that closes the loop (evidence → conflict → confidence → mask → retrieval → gate → trace → outcome).
- Submission target: **6 Dec 2026, noon IST**.

## Quickstart

Run from `trustchain/server/`:

```bash
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000/>. With no generic traces, the viewer opens **Connect an app**; after real SDK events arrive, it opens the latest recorded project workspace. The connection check is a real, read-only trace API request: it confirms viewer read access, not SDK write credentials or app instrumentation. Check <http://127.0.0.1:8000/api/v1/health> for server status. Domain-specific synthetic examples remain under **Examples** and are not mixed into connected project data. The CLI reuses the pre-move database and HMAC key when present; set `TRUSTCHAIN_DB_PATH` to choose a database explicitly. A fresh install stores its development key under `.trustchain/`.

```bash
uv run python scripts/validate_seed.py   # seed-contract gate, exit 0
uv run pytest -q                         # latest local evidence: 198 passed, 3 skipped
```

## Full Demo (one command)

```bash
export TRUSTCHAIN_HMAC_KEY="$(python -c 'import secrets;print(secrets.token_hex(32))')"
bash demo.sh
```

The script uses synthetic fixtures. Use a disposable database and a test-only HMAC key; do not run it against production or real customer data.

**The demo runs the synthetic golden path:**
1. Seeds the synthetic fixtures
2. Validates the seed contract
3. Starts the local server with an HMAC-SHA256 audit chain
4. Runs the clean, conflict, contact-hours, insurance, and waiver examples
5. Verifies a saved decision trace
6. Records a synthetic outcome and checks calibration
7. Performs a tamper-detection check

## F9 provider configuration for the synthetic decision example

Groq is the default online provider for message drafting. Set `GROQ_API_KEY` in the server process environment; optionally set `TRUSTCHAIN_CLOUD_MODEL` to select the Groq model and `TRUSTCHAIN_LLM_PROVIDER` to select another supported provider (including local `ollama`). If Groq is not configured, the server uses local Ollama when reachable, then a deterministic template. A configured provider failure does not silently switch providers: it uses the template and records unavailable token usage as `null`. A policy block makes no provider call and records zero tokens.

Online requests send the **synthetic case summary** and retrieved public RBI rule text to the selected external provider, which may incur cost and data egress. Use synthetic fixtures only; never send real borrower data. The deterministic citation/commitment gate remains authoritative, and the model only drafts text. Provider/model and provider-reported tokens are available in the run response and signed trace; the linked Python SDK example captures these metadata fields without capturing the prompt or draft content.

## Existing decision API (legacy compatibility surface)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/health` | Health + schema + HMAC + selected cloud/local providers + RAG mode |
| `POST` | `/api/v1/decisions/run` | Run stages 1–6, append trace block, return `trace_id` |
| `GET` | `/api/v1/trace/{id}.json` | Export trace (11 keys: evidence, conflicts, confidence, policy, reasoning, outcome, telemetry, integrity) |
| `GET` | `/api/v1/trace/{id}/verify` | Verify HMAC chain + `__head__` anchor |
| `POST` | `/api/v1/outcomes` | Record outcome (paid/no_response/promise_broken/dispute_upheld), Brier score, update calibration buckets |
| `GET` | `/api/v1/calibration` | 3-bin reliability table + persona/action Beta buckets |
| `GET` | `/api/v1/cases/{id}` | Case master + evidence + consent + latest trace/outcome |
| `GET` | `/` | Static viewer (same-origin) |

Generic passive trace routes are additive under `/api/v1/debug/traces`: create, append events, complete, list, detail/export, verify, and delete. See [`../../docs/api-design.md`](../../docs/api-design.md) and [`../../docs/adr/0001-domain-agnostic-debug-traces.md`](../../docs/adr/0001-domain-agnostic-debug-traces.md) for auth, limits, and exact contracts.

TypeScript SDK: [`../packages/sdk-ts/README.md`](../packages/sdk-ts/README.md) · Python SDK: [`../packages/sdk-py/README.md`](../packages/sdk-py/README.md).

## Architecture

```
app/
├── app/
│   ├── main.py              # FastAPI entrypoint and middleware
│   ├── api/                 # Legacy decision routes and generic trace routes
│   ├── db.py                # SQLite connection and schema initialization
│   ├── domain/              # Evidence, conflicts, policy, confidence, decisions,
│   │                        # generic traces, signed outcomes, agent runs
│   ├── ai/                  # Decision pipeline, retrieval, providers, templates
│   ├── mcp/                 # MCP server and agent guide
│   └── static/viewer.html   # Generic trace viewer and synthetic example surfaces
```

## Key Features

| Feature | Implementation |
|---------|----------------|
| **Deterministic core** | Evidence → Scorer (D19) → Conflicts (D2) → Mask (D2) → Confidence (60/40 blend) |
| **Citation gate (F9)** | Deterministic rule-subset check + unauthorized-commitment refusal + Tier-1 token bypass; measured gate duration |
| **Retrieval** | Optional sparse/dense retrieval and reranking; report the mode actually used. No current chatbot answer-quality score is claimed. |
| **Audit chain** | HMAC-SHA256 per block + `__head__` anchor (`HMAC(key, "HEAD:" + head_hash)`) |
| **Tamper detection** | Edit → `hash_mismatch`; Truncate → `head_truncated`; Gap → `seq_gap`; Swap → `hash_mismatch`; Wrong key → `hash_mismatch` |
| **Outcomes** | One-shot, Brier `(p - y)²`, Beta-binomial buckets (α₀=β₀=2), 3-bin reliability table |
| **Concurrency** | `BEGIN IMMEDIATE` + retry on `seq` race; 4 parallel appends → unique seqs |

## Metrics and evaluation status

Historical legacy-engine timing values and retrieval scores remain withdrawn. A 5 Dec offline benchmark measured three synthetic scenarios at 10 requests each, with deterministic-template fallback and a synthetic injected waiver-gate probe, including request/stage timing and visible TrustChain server RSS; it did not measure hosted-provider generation. A separate direct Groq adapter smoke and one chatbot Groq turn are documented independently; neither verifies the complete F9 decision-draft endpoint. Labeled chatbot answer-quality evaluation remains unverified and no quality score is claimed. See [`../../docs/benchmark.md`](../../docs/benchmark.md) for exact conditions; do not combine or generalize these measurements.

## Tests

```bash
uv run pytest -q
# Latest local suite evidence is recorded in docs/verification.md; provider-live tests may skip when their local service is unavailable
```

**Core tests (PRD F3/F5/F9/F6/F7):**
- `test_conflict_flagged` — C-0002 conflict CONFLICTING soft
- `test_night_call_blocked` — C-0003 blocked, rule 454Y(4), e2e < 200 ms
- `test_waiver_refused` — C-0005 gate refused; deterministic injected drafts cover the refusal/fallback path without external calls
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

## Viewer and SNH-AI-05 linked demo

Open `http://127.0.0.1:8000/` to inspect recorded AI traces. Select a trace to inspect stored events and verify integrity; playback is read-only. Choose **Connect an app** for the supported SDK quickstarts.

The caller-side demo in [`../../examples/rbi-decision-agent/README.md`](../../examples/rbi-decision-agent/README.md) uses the existing generic Python SDK with the synthetic decision/outcome APIs. It links the actual SDK trace to the separately signed decision record, then to its verified synthetic outcome and calibration update. The viewer navigates between those saved records without rerunning a decision. This is one explicit integration example—not universal auto-instrumentation. Attribution remains partial/heuristic; no generalized accuracy, real-world outcome truth, or compliance guarantee is claimed.

**Design tokens:** the single-file viewer uses the warm canvas, ink, restrained teal, status accents, spacing, radii, and typography from `docs/frontend-design.md` and `docs/DESIGN.md`. The latter is a visual reference only.

## Configuration

| Env var | Required | Description |
|---------|----------|-------------|
- `TRUSTCHAIN_HMAC_KEY` | No | 64-char hex; the CLI reuses a local key or creates one under `.trustchain/` if absent |
- `TRUSTCHAIN_DB_PATH` | No | Explicit SQLite path; when unset, the server preserves the pre-move database if present |
- `GROQ_API_KEY` | No | Enables the default Groq online draft provider; keep it in the process environment, never in source or logs |
- `TRUSTCHAIN_LLM_PROVIDER` | No | Provider selection; defaults to `groq`, with optional `ollama` or another supported provider |
- `TRUSTCHAIN_CLOUD_MODEL` | No | Optional online provider model override; report the actual model from health/trace telemetry |

## Project Structure

```
trustchain/server/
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
├── tests/                  # 201 collected (198 passed, 3 skipped on latest local run)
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
3. Use “the only one of the five surveyed that closes the loop” only when explicitly scoped to the dated five-repository legacy decision-engine survey; never say “world's first” or generalize the comparison to observability platforms.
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