# TrustChain AI — Benchmark Template (Phase A)

**Status:** template. **Every number below must be measured on the build machine.** Leave a cell blank if it has not been measured; never model, estimate, or copy a number from a source other than the scripts below.

**Measured by**

- `uv run python scripts/bench_scenarios.py` — latency, tokens, RAM
- `uv run python scripts/eval_rag.py` — retrieval quality and optional RAGAS metrics

---

## 1. Runtime scenarios (PRD F12)

| Scenario | Path | Expectation | Measured p50 (ms) | Measured p95 (ms) | Input tokens | Output tokens | App RSS (MB) | Ollama RSS (MB) |
|---|---|---|---|---|---|---|---|---|
| 21:00 call block | mask hit, no LLM | < 200 ms | | | 0 | 0 | | |
| Morning nudge | full LLM path | < 6 s | | | | | | |
| Conflict + waiver | conflict + citation gate | < 6 s | | | | | | |

- Tokens come from Ollama `prompt_eval_count` and `eval_count`, never estimated.
- RSS comes from `psutil.Process().memory_info().rss`; report app and Ollama separately.
- CPU-only, no GPU. State that explicitly.

---

## 2. Retrieval quality (golden set) — Phase A: RRF only

Golden set: 20 synthetic queries with expected rule IDs from `requirements/05-rbi-guidelines.json`.

| Metric | Dense-only baseline | Hybrid + RRF (Phase A) | V2: Hybrid + FlashRank + policy reranker |
|---|---|---|---|
| Recall@5 | | | |
| MRR | | | |
| Exact rule-ID hit rate | | | |

Release gate (Phase A): every expected rule ID appears in the top 5 from RRF.

---

## 3. RAGAS metrics (dev-only)

RAGAS runs only in `scripts/eval_rag.py` and never touches the decision path. Use a local Ollama judge; if the judge is unreliable, leave these blank and rely on the deterministic metrics above.

| Metric | Score |
|---|---|
| Context Precision | |
| Context Recall | |
| Faithfulness | |

---

## 4. Honesty rules

1. No modelled, guessed, or copied numbers survive into the PPT, README, or video.
2. Blank is better than fake.
3. Any number shown to judges must be reproducible with one command.
4. If a benchmark fails, record the failure; do not hide it.
