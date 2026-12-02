# TrustChain AI

Self-auditing AI decision engine — **SNH SpectoV 2026**, AI track, **SNH-AI-05**.

Every decision carries the evidence used, the conflicts found, a calibrated confidence, the RBI rule that blocked it, a citation-gated draft, and a tamper-evident audit record — then learns from what actually happened.

**The application lives in [`trustchain-ai/`](trustchain-ai/).**

---

## Run it

```bash
git clone https://github.com/nishanthere10/trust-chain
cd trust-chain/trustchain-ai
uv sync --frozen
bash demo.sh
```

`demo.sh` seeds 79 synthetic cases, runs the three demo beats (21:00 block, conflict, waiver refusal), records an outcome, verifies the chain, then tampers with one row to show the ledger turn red.

## See it

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
# http://127.0.0.1:8000
```

## Test it

```bash
uv run pytest -q
```

---

## What is in this repo

| Path | What |
|---|---|
| `trustchain-ai/` | The application: FastAPI, SQLite, RAG, Ollama, viewer, tests, `demo.sh` |
| `trustchain-ai/phases/` | The 11 phase execution plans used to build it |
| `docs/` | Normative design docs — schema, API, UI, rubric coverage, submission checklist |
| `requirements/` | PRD, the 26-rule RBI corpus, SNH rules and problem statement |
| `current-update.md` | Live build state and evidence log |
| `AGENTS.md` | Agent operating rules (Forge, Graphify, UI loop, git protocol) |

Start with [`docs/README.md`](docs/README.md) for the source-of-truth hierarchy.

---

## How it works

```
evidence graph → 4 deterministic conflict checks → confidence
(rule prior + Beta-Binomial posterior) → RBI policy mask →
hybrid RAG (bm25s + FastEmbed + RRF) → Ollama draft behind a
deterministic citation gate → HMAC-SHA256 trace with a __head__
anchor → outcome feedback into calibration buckets
```

- **The LLM writes text only.** It never decides, blocks, approves, or scores.
- **Deterministic Python decides.** Same inputs and `context_time` produce the same decision.
- **The audit chain is authoritative.** Verification hashes the stored payload bytes and checks a `__head__` anchor, so an in-place edit or a deleted trailing row both fail.

## Honest claims

- **100 % synthetic data**, labelled `SYNTHETIC` everywhere. No real bank or borrower data.
- **Compliance-by-design** — not "guaranteed compliant". The rule corpus is a curated, verbatim subset of `RBI/2026-27/223`.
- **The only one of the five surveyed repos that closes the loop** on evidence → conflict → confidence → mask → citation-gated LLM → audit chain → outcome feedback.
- **Every number is measured**, never modelled — see `docs/benchmark.md`.
- **Built 2–6 Dec 2026 in this repository.** Fresh slate; no earlier codebase reused. AI coding tools disclosed on the PPT's AI checklist.
- **Local-first & model-agnostic**: deterministic engine runs 100 % offline with zero API keys; optional online providers (Gemini, OpenAI, Anthropic, Groq, OpenRouter) or local Ollama can be plugged in without changing the deterministic decision core.

## Stack

Python 3.12 · uv · FastAPI · SQLite (WAL) · Qdrant · bm25s · FastEmbed (BAAI/bge-small-en-v1.5) · FlashRank · Kùzu · MCP · TypeScript SDK (`trustchain-ai`) · vanilla HTML/JS · pytest · Vitest

## Roadmap (post-hackathon)

`trustchain proxy` zero-code HTTP gateway · OpenTelemetry GenAI exporter · PostgreSQL + Alembic · CI/CD policy gates. See `docs/trustchain-ai-updated-tech-stack.md`.

## License

MIT — see [LICENSE](LICENSE). Third-party attributions in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
