# TrustChain AI — Exact Tech Stack (Phase A: Hackathon 2–6 Dec 2026)

**Status:** This document records the legacy Phase A implementation stack. Current F9 provider selection is Groq online by default, with optional local Ollama and deterministic fallback; see the PRD §§6.9–7 and the current configuration below. The generic debugger is an additive local/self-hosted extension; see `adr/0001-domain-agnostic-debug-traces.md`.

**Authority:** Implements `../requirements/01-prd.md` §7 and `../requirements/02-agent-prompt.md` "Stack". PRD wins on conflict.

**Companions:** `schema.md` (storage) · `api-design.md` (HTTP) · `frontend-design.md` (viewer) · `DESIGN.md` (visual language) · `../requirements/design.md` (behaviour; D2/D9/D19/D20 locked).

---

## 1. The stack in one table

| Layer | Exact choice | Constraint / note |
|---|---|---|
| OS | Windows 11 (primary dev), Linux/macOS compatible | No Docker, no WSL-only code paths. `demo.sh` needs bash (Git Bash or WSL). |
| Language | **Python 3.12.x** | Pinned via `.python-version`; uv downloads it. **Not 3.13**, even if the host has it. |
| Package manager | **uv** (local: 0.11.26) | `uv sync`, `uv run`. `uv.lock` is committed; it is the real version pin. |
| Web framework | **FastAPI** | One ASGI app in `app/main.py`. No Flask/Django/Litestar. |
| ASGI server | **uvicorn[standard]** | `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000`. |
| Validation | **Pydantic v2** (transitive via FastAPI) | Request/response models only. No separate schema library. |
| Database | **SQLite 3, stdlib `sqlite3`** | WAL mode. No ORM, no Alembic, no Postgres, no `aiosqlite`. |
| Scorer | **Rule-based Python** (`app/domain/scorer.py`) | No ML, no training, no model artifact. |
| Policy mask | **Deterministic Python** (`app/domain/mask.py`) | Pure functions + DB reads. No LLM. |
| Audit ledgers | Legacy HMAC-SHA256 decision/agent chains plus isolated generic debug-trace chain (`app/domain/debug_trace.py`) | Key from `TRUSTCHAIN_HMAC_KEY`; generic trace uses a separate schema/domain tag and state-bound head anchor. |
| Retrieval / RAG | **FastEmbed + bm25s + NumPy cosine + RRF** | Dense: `BAAI/bge-small-en-v1.5` (384-d). Sparse: `bm25s.BM25`. Fusion: RRF k=60. **FlashRank + policy reranker are V2 (deferred).** |
| LLM runtime | **Groq online provider selected by default**; optional local Ollama; deterministic template fallback | F9 is text drafting only. `TRUSTCHAIN_LLM_PROVIDER` selects the provider and `TRUSTCHAIN_CLOUD_MODEL` overrides the online model. Groq sends synthetic case summaries and retrieved public rule text externally; never use real borrower data. |
| LLM HTTP client | **stdlib `urllib.request`** | Keeps runtime deps to the PRD list; `httpx` is dev-only. |
| Frontend | **One static HTML file** (`app/static/viewer.html`) | Vanilla JS + inline CSS. No React/Vue/Svelte, no build step, no CDN. Visual system: `DESIGN.md`, adapted in `frontend-design.md`. |
| Tests | **pytest** + FastAPI `TestClient` | One file `tests/test_trustchain.py`. 6 core tests + retrieval tests. |
| Benchmarks | **`scripts/bench_scenarios.py`** | `time.perf_counter()` per stage, `psutil` RSS, Ollama token counts. |
| RAG eval | **`scripts/eval_rag.py`** | Golden set recall@5, MRR; RAGAS dev-only (never in `app/`). |

---

## 2. Python dependencies (exact)

Declared in `pyproject.toml`; resolved versions frozen in `uv.lock`.

### Runtime

| Package | Import | Declared constraint | Why |
|---|---|---|---|
| `fastapi` | `fastapi` | `>=0.115,<1.0` | API + static serving. |
| `uvicorn[standard]` | `uvicorn` | `>=0.32,<1.0` | ASGI server. |
| `fastembed` | `fastembed` | `>=0.4,<1.0` | ONNX embeddings, CPU-only. Pulls `onnxruntime` + `tokenizers`. |
| `bm25s` | `bm25s` | `>=0.2,<1.0` | Sparse BM25 retrieval. Pure Python + NumPy; no Java, no Torch. |
| `numpy` | `numpy` | `>=1.26,<3.0` | Cosine similarity over embedding matrix. FastEmbed 0.9.x on Python 3.12 requires `>=1.26`. |
| `psutil` | `psutil` | `>=6.0,<8.0` | Process RSS in `bench_scenarios.py`. |

### Dev / test

| Package | Declared constraint | Why |
|---|---|---|
| `pytest` | `>=8.3,<10.0` | The 6 tests. pytest 9.x is current; no plugins needed. |
| `httpx` | `>=0.27,<1.0` | `fastapi.testclient.TestClient` transport. **Not** a runtime dep. |
| `ragas` | `>=0.3,<1.0` | RAG evaluation metrics for `scripts/eval_rag.py`. **Dev/evaluation only; never imported by `app/`.** |

### Explicitly forbidden (do not add without asking)

`sqlalchemy`, `alembic`, `psycopg`, `asyncpg`, `redis`, `celery`, `pandas`, `scikit-learn`, `lightgbm`, `xgboost`, `shap`, `langchain`, `llama-index`, `chromadb`, `faiss`, `sentence-transformers`, `torch`, `transformers`, `requests`, `python-dotenv`, `pydantic-settings`, `loguru`, `rich`, `typer`, `click`, `jinja2`, `aiohttp`, `websockets`, `pytest-asyncio`, any JS framework, any CDN asset, **LangGraph**, **Qdrant**, **PostgreSQL client**, **Langfuse**, **Promptfoo**.

Rationale: every one of these either duplicates a stdlib/FastAPI capability, adds a second source of truth, or drags in a model/toolchain the 4-day budget cannot absorb.

> Transitive exception: `uvicorn[standard]` pulls `python-dotenv` and `pyyaml`. They may appear in `uv.lock` but are **not** imported by TrustChain code. The app reads `os.environ` only; `demo.sh` sources `.env` before launching. `ragas` may pull `pandas`, `datasets`, and an LLM-client helper. They may appear in `uv.lock` but are **not** imported by TrustChain runtime code. `ragas` is imported only by `scripts/eval_rag.py`.

---

## 3. Retrieval / RAG (Phase A)

| Item | Value |
|---|---|
| Dense model | `BAAI/bge-small-en-v1.5` (384 dimensions) — the FastEmbed default |
| Sparse index | `bm25s.BM25` over the same 26 rule texts; tokenise with `bm25s.tokenize` |
| Corpus | `data/rbi_guidelines.json` — 26 rules, **only** corpus |
| Candidate pool | BM25 top-10 + dense top-10 |
| Fusion | reciprocal rank fusion, `score = Σ 1 / (60 + rank)`, deterministic tie-break by rule ID |
| **Phase A output** | Top 5 rule IDs by RRF score to the prompt and citation gate |
| **V2 deferred** | FlashRank `ms-marco-TinyBERT-L-2-v2` neural reranker + deterministic policy reranker (exact_id 1.0, clause_family 0.5, domain 0.25, modal_obligation 0.1, generic_only -0.2) |
| Cache | `.cache/fastembed/` and `.cache/bm25s/` (gitignored) |
| Fallback | If dense download fails, keep BM25 top-10 and log `rag_mode = "bm25_only"`; if both fail, keyword overlap and log `rag_mode = "keyword_only"` |
| Index lifetime | Built once at process start (or seed), held in memory |
| Warm-up | `scripts/seed.py` builds both indexes so the first demo request is not a model download |

### RAG evaluation (dev-only)

| Item | Value |
|---|---|
| Tool | `ragas` — **dev/evaluation only**, imported only by `scripts/eval_rag.py` |
| Metrics | `ContextPrecision`, `ContextRecall`, `Faithfulness` (RAGAS standard set) |
| Golden set | 20 synthetic queries with expected rule IDs; deterministic recall@5 and MRR are the release gate |
| Judge | local Ollama only; never a cloud judge. If the local judge is too weak, report deterministic metrics and leave RAGAS columns blank |
| Output | `data/rag_eval.json` + a table copied into `docs/benchmark.md` |

---

## 4. LLM configuration

| Item | Value |
|---|---|
| Runtime | Groq online by default when configured; local Ollama is optional |
| Model | Selected from provider configuration; the observed Groq smoke used `qwen/qwen3.8-27b`. Deterministic template fallback remains available. |
| Mode | JSON mode (`format: "json"`), schema derived from Pydantic `CitationGateOutput` |
| Deterministic options | `temperature=0`, `seed=42`, `num_predict=80`, `top_p=0.9` |
| Timeout | 20 s connect + 20 s read |
| Output contract | exactly `{"message_text": str, "cited_rule_ids": [str], "reasoning_summary": str}` |
| Citation gate | (1) every `cited_rule_id` ∈ retrieved rule IDs for this turn; (2) regex `waive|waiver|forgive|zero interest|settle for \d+%` refused unless Tier-1 `approved_waiver_token` in evidence |
| Fallback | Deterministic template if the selected provider fails or the citation/commitment gate refuses |

---

## 5. Database

| Item | Value |
|---|---|
| Engine | SQLite 3 via stdlib `sqlite3` |
| Mode | WAL (`PRAGMA journal_mode = WAL`) |
| File | `data/trustchain.db` (gitignored) |
| Tables | Six core decision tables, existing agent-run tables, and additive `debug_traces` / `debug_events` |
| Money | Integer paise (`₹1 = 100`) |
| Timestamps | ISO 8601 with `+05:30` (IST) |
| Booleans | `INTEGER 0/1` with `CHECK` constraints |
| DDL | `app/schema.sql` (idempotent `CREATE ... IF NOT EXISTS`) |
| Migrations | Additive `CREATE TABLE/INDEX IF NOT EXISTS`; do not rewrite or delete legacy rows for generic trace support |

---

## 6. Trace / HMAC

| Item | Value |
|---|---|
| Algorithm | HMAC-SHA256 |
| Key | `TRUSTCHAIN_HMAC_KEY` from environment (32 bytes hex). Never in repo, logs, or responses. |
| Chain | `block_hash = HMAC(key, prev_hash + "\n" + canonical_payload)` |
| Anchor | `__head__` row (`seq=0`, `trace_id="__head__"`) holds `HMAC(key, "HEAD:" + head_hash)` |
| Payload | 11-key trace **minus** `integrity` and `outcome` |
| Canonicalisation | `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")` |
| Verification | Hash **stored** `payload_json` bytes (float re-serialisation would break valid chain) |

---

## 7. Secrets & env

| Variable | Source | Required for |
|---|---|---|
| `TRUSTCHAIN_HMAC_KEY` | Environment / `.env` (gitignored) | Any signed decision/run/debug-trace call. App starts without it; `/health` reports `hmac_key_loaded: false`. Missing → `500 HMAC_KEY_MISSING`. |
| `TRUSTCHAIN_API_TOKEN` | Environment / `.env` (gitignored), optional for loopback | Bearer auth for protected APIs and every generic debug-trace route; required for non-loopback/reverse-proxy deployments. Never persist it in SDK config or traces. |
| `.env` | Created by `demo.sh` if absent | `python -c "import secrets; print(secrets.token_hex(32))"` |

---

## 8. Performance budgets (exact)

| Path | Budget | Enforcement |
|---|---|---|
| Mask hit (e.g. 21:00 call) | **< 200 ms**, zero LLM calls | `time.perf_counter()` around the pipeline; benchmark asserts no Ollama call. |
| Full LLM decision | **< 6 s** worst case | `num_predict=80`, timeout 20 s, benchmark recorded. |
| Hybrid retrieval (BM25 + dense + RRF) | < 50 ms warm | Both indexes in memory. |
| FastEmbed query | < 50 ms warm | Index in memory. |
| Conflict + confidence + mask | < 10 ms | Pure Python over ≤ 20 evidence nodes. |
| Python app RSS | ~250–450 MB | `psutil.Process().memory_info().rss` for the uvicorn process |
| Ollama RSS | ~1.2–1.8 GB | Separate process; measure with `psutil` by process name |
| Total RAM | **1.6–2.2 GB** | Sum of the two above; report both, never just the total |

All numbers in PPT/README are **measured** by `scripts/bench_scenarios.py` on the build machine. Blank if not measured.

---

## 9. Reproducibility (exact commands)

```bash
uv sync --frozen          # install exactly uv.lock
uv run pytest             # core + retrieval tests
uv run python scripts/eval_rag.py   # golden retrieval set + optional RAGAS
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
bash demo.sh              # seed → clean → conflict → 21:00 block → tamper → outcome → verify
```

- `.python-version` → `3.12`
- `uv.lock` committed, `uv lock --check` is a release gate.
- `data/trustchain.db`, `.cache/`, `.env` are gitignored and rebuilt by `demo.sh`.
- No Docker, no compose, no system services.

---

## 10. Resolved stack decisions (override here if you disagree)

| ID | Decision | Why |
|---|---|---|
| T1 | Python **3.12**, not the host's 3.13 | PRD pins 3.12; avoids pre-release typing/`asyncio` drift. |
| T2 | `sqlite3` stdlib, no ORM | 6 tables; an ORM costs more than it saves. |
| T3 | Provider HTTP calls use stdlib `urllib`; Ollama remains an optional local provider | Keeps runtime dependencies minimal while supporting configured online and local providers. |
| T4 | `httpx` dev-only | Required by `TestClient`, must not leak into runtime. |
| T5 | No CDN / external assets in the viewer | The "nothing leaves the laptop" claim must be literally true. |
| T6 | Deterministic LLM options (`temperature=0`, `seed=42`) | Reproducible demos; the gate, not sampling, is the safety layer. |
| T7 | `BAAI/bge-small-en-v1.5` as the FastEmbed model | Smallest strong English model; CPU-friendly; 384-d. |
| T8 | `demo.sh` is bash; Windows runs it via Git Bash/WSL | One command as the PRD requires; document the shell in README. |
| T9 | Borrow `DESIGN.md` tokens, **not** Clay brand/assets | `DESIGN.md` is a third-party design analysis. No Clay logo, name, mascots, or commissioned 3D claymation; no flat-vector imitation. Cream/saturated-card language only. |
| T10 | Provider response is validated against the structured draft schema; Ollama uses JSON mode | The deterministic citation/commitment gate remains authoritative regardless of provider. |
| T11 | Verify the HMAC over the **stored** `payload_json` bytes | Re-serialising floats (`e2e_ms`) on read can change the bytes and break a valid chain. Hash what was written. |
| T12 | Hybrid retrieval: `bm25s` + FastEmbed + RRF (Phase A); FlashRank + policy reranker (V2) | 26 rules need exact clause recall and semantic recall. Phase A ships RRF; V2 adds reranker after benchmark comparison. |
| T13 | RAGAS is **dev-only** | Standard RAG metrics are useful evidence, but LLM-as-judge must never touch the decision path or the demo runtime. |
| T14 | No LangGraph, Qdrant, PostgreSQL, Next.js, Langfuse in Phase A | Explicitly forbidden by V2 migration plan Stage 0. |