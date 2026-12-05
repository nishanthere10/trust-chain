# Metrics and benchmark provenance

**Last updated:** 5 Dec 2026. Every measurement below is scoped to its actual application/run. Historical legacy-engine figures are not chatbot benchmarks. One observed query is not a percentile benchmark.

## 1. Legacy decision-engine benchmark (historical; separate product surface)

A 2 Dec 2026 legacy benchmark run used the deterministic template path because Ollama was unavailable. Its percentile implementation selected the upper-middle sample for p50 and used a floor-index for p95; neither matches the estimator now selected below. **The historical timing values are withdrawn and must not be quoted as valid p50/p95 results.** They do not measure the RBI chatbot or generic SDK. The benchmark now uses arithmetic median for p50 and nearest-rank p95 (`ceil(0.95 × N)`); deterministic estimator tests cover sample counts 1, 2, 5, and 10. Application RSS remains **not measured** (`app_rss_mb` is null); Ollama RSS is a separate process measurement. A new benchmark run is still required before reporting any values.

## 2. Fictional RBI chatbot: integration and stage evidence

### Two-process integration run

On 5 Dec, the isolated verifier built the SDK wheel locally, installed it into a temporary target, and proved the Python 3.12 chatbot imported that wheel instead of the editable source. It copied the chatbot source to a temporary folder outside the repository and ran it there, reusing the chatbot's existing dependency environment; this was not a clean dependency installation. It started the chatbot and TrustChain as separate processes with a temporary database/key, synthetic bearer token/question, BM25-only retrieval, and an unavailable local Ollama endpoint. It verified:

- the chatbot returned the same retrieval-only answer when capture succeeded, was disabled, used an invalid bearer token, or targeted an unavailable server;
- TrustChain captured a complete **seven-event** trace (`chat_request` parent plus six stage events) in `metadata_only` mode;
- no event contained `input` or `output`; the prompt and answer were absent from the trace;
- correct bearer authentication worked and integrity verification returned `true`;
- the actual browser chat flow completed and linked to the configured, non-default TrustChain port;
- provider token counts and `context_precision` remained `null`.

The latest verifier rerun measured one synthetic request at `pipeline_ms=548.448`, `trace_capture_ms=97.326`, and `request_ms=645.966`. It used an unavailable local Ollama URL with a 0.5-second timeout; these are one-run smoke observations, not p50/p95 or a stable latency benchmark. This is integration/security evidence, not a chatbot quality benchmark.

### One-query optional reranker probe

On 4 Dec, an isolated offline-cache probe ran BM25 plus FlashRank over the 26-rule corpus. The FlashRank model was not in the chatbot's cache; the library fetched a 3.26 MiB model into a temporary cache during the probe. FastEmbed's BGE-small model was not available in that isolated cache, so dense retrieval did not run.

| Stage | One observed warm-query duration | Candidates/result |
|---|---:|---:|
| BM25 (`bm25s`) | 4.038 ms | 10 sparse candidates |
| Dense (`BAAI/bge-small-en-v1.5`) | Not reported | 0; model unavailable |
| RRF | 0.023 ms | 10 fused candidates |
| FlashRank (`ms-marco-TinyBERT-L-2-v2`) | 42.576 ms | 5 reranked results |
| Total retrieval | 46.658 ms | mode `bm25_reranked` |

These are one query's in-process timings after model initialization. They exclude model download/startup and are **not** p50/p95 or a stable benchmark. Do not put them in the PPT/video as general performance claims.

### Generation and quality metrics

- `ollama list` returned `command not found` on the verification machine. Live Ollama generation was not measured; the integration used retrieval-only fallback.
- Input/output tokens are `null` because the app did not receive provider usage. They are not zero-token inference.
- `context_precision` is `null`. No labeled query-document dataset, expected answer set, or disclosed judge was used for chatbot evaluation.
- No chatbot Recall@k, MRR, nDCG, faithfulness, answer relevance, or accuracy score is claimed. The legacy server's golden set is not a substitute for an evaluation of this chatbot.

## 3. What TrustChain records versus evaluates

| Signal | Source | What it means |
|---|---|---|
| `duration_ms` from SDK `span()` | SDK monotonic elapsed-time measurement around wrapped code | Time for that wrapped operation, in milliseconds. It is not a provider's internal latency breakdown. |
| Explicit `duration_ms` from `record()` | Application instrumentation | Use only if the app measured it; document its boundary. |
| Input/output token counts | Provider or application usage metadata | Optional and provider-reported/explicitly measured; missing stays absent. |
| Candidate counts and retrieval mode | Chatbot implementation | Counts and active method for that run, not relevance or answer quality. |
| Similarity/reranker score | Retriever/reranker | Ranking signal only, not precision, recall, faithfulness, or confidence. |
| Context precision/recall, faithfulness, answer relevance | Labeled offline evaluation and/or disclosed judge | Not computed by the generic TrustChain SDK/viewer. |
| Integrity status | TrustChain HMAC verification | Stored signed bytes and chain checks; not telemetry truth or capture completeness. |

Developers may attach custom `attributes` with a metric name, unit, measurement boundary, and provenance. TrustChain does not independently validate their values.

## 4. Reproduction

```powershell
# Legacy server suite/benchmark (separate from chatbot)
cd trustchain/server
uv run pytest -q
uv run python scripts/bench_scenarios.py

# Chatbot tests
cd ../../apps/rbi-rag-chatbot
uv run pytest -q
```

A FlashRank stage may require downloading its public model into the configured cache. Do not run model downloads in a restricted/offline environment. The one-query values above were collected in an isolated temporary cache, not written into repository artifacts.

## Reporting rules

1. Label which application, dataset, model, mode, run, and sample count produced each number.
2. Do not convert missing to zero or infer a quality metric from ranking scores.
3. Keep one-shot smoke observations separate from percentiles and offline evaluation scores.
4. Reproduce any number shown to judges from a command and retain the conditions.
