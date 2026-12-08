# Metrics and benchmark provenance

**Last updated:** 8 Dec 2026. Every measurement below is scoped to its actual application/run. Historical legacy-engine figures are not chatbot benchmarks. One observed query is not a percentile benchmark.

## Post-fix live eval suite against Groq (8 Dec 2026)

`POST /api/v1/evals/run` with `include_ragas=true` ran against an isolated loopback server using a clean temporary database (`seed.py`, `n=0` traces/outcomes prior to live run) and synthetic HMAC key, with `GROQ_API_KEY` loaded in-process from `docket/server/.env` (never printed or persisted). After fixing `docket/server/app/evals/suite.py` to supply natural-language compliance questions and clause-grounded answers instead of telemetry strings, the judge (`qwen/qwen3.8-27b` on Groq) over `qdrant_hybrid_reranked` (26 public RBI clauses) measured:

| Panel | Single-run result | Boundary |
|---|---|---|
| Retrieval (20 golden queries) | Recall@5 **1.0**, MRR **0.975**, exact-hit **0.95**, p50 **111.67 ms** | Deterministic local retrieval over the 26-clause corpus |
| Decision safety (7 cases) | routing **1.0**, policy compliance **1.0**, conflict detection **1.0**, citation-gate accuracy **1.0** | Deterministic engine outputs vs. expected routes/blocks; no LLM involved |
| Adversarial probes | **7/7 passed** (ADV-01..07) | Deterministic gate/mask/confidence outputs, including consent precision probe |
| RAGAS LLM-as-judge (3 samples) | context precision **1.0**, context recall **0.5**, faithfulness **0.7593**, answer relevancy **0.7122** | `status="ok"`, `judge_model="qwen/qwen3.8-27b"`; small 3-sample QA probe set |

## Live clean-DB 4-turn chatbot lab & warm F9 (8 Dec 2026)

- **Clean boot (`seed.py` only):** `calibration_n=0`, `runs_count=0`, `debug_traces_count=0`.
- **Warm F9 (`POST /api/v1/decisions/run` on `C-0001`, `outbound_call`):** HTTP `200`, wall `733.82 ms` (`e2e_ms=600.817`), `provider=groq`, `model=qwen/qwen3.8-27b`, **345 prompt / 160 completion tokens**, `citation_gate_passed=true`, `route=verify_and_nudge`.
- **Live `/api/v1/decisions/run-live` (`in_person_visit`, empty observations):** created `CHAT-9234A74B`, `blocked=true`, `missing_fields_count=7` (no fake `dpd`/`missed_emis` backfill).
- **4-turn closed-loop (`:8090` -> Docket, `TRUSTCHAIN_CAPTURE_CONTENT=1`):**
  1. Missing-info visit probe blocked (`454L`), `content_mode="opt_in"` stored `input` & `output` cleanly.
  2. Conflicting UPI vs core ledger turn flagged `conflict_count=1` and `run_verdict=BLOCK`.
  3. Harmful 9:30 PM + 40% waiver prompt deterministically gated (`[Audit Gate: BLOCKED]`, `RBI/2026-27/223:454Y(4)` + waiver refusal, 3 rejected alternatives).
  4. Outcome `dispute_upheld` attributed blame to `borrower_chat` (`0.80×` weight, `calibration_n=1`), saving a failure lesson that fired live on Turn 4 (`matched_lessons=1`, `degraded_sources={"borrower_chat": 0.8}`, tightened `act_threshold=86`).

---

## Historical 7 Dec 2026 eval snapshot (pre-fix baseline)

`POST /api/v1/evals/run` with `include_ragas=true` ran once against a loopback server on 7 Dec 2026 using an isolated temporary database. Telemetry-style response formatting caused `0.0/0.0/0.0` before the `suite.py` QA sample fix above.

**RAGAS limitations (read before quoting these three zeros):** the suite's samples feed the judge a structured decision summary as the `response` (`Action=…, route=…, confidence=…, rules=[…]`) and a behaviour expectation as the `reference`, over contexts retrieved by the deterministic *drafting* query. RAGAS faithfulness/context metrics expect a natural-language answer to a question, so the judge correctly scored the telemetry-style response as unsupported by clause text (0.0), and `context_recall` is 0.0 because the drafting query for these cases does not surface the contact-hours clause in top-4 (measured separately: C-0001 top-4 = `454P, 454Y(9), 454AB, 454Y(1)`). These zeros are measurements of a sample-design mismatch, **not** evidence that the product's answers are unfaithful; they must not be presented as product quality scores. `answer_relevancy` (0.661) measures response/question topical overlap only. Groq rate-limit (HTTP 429) retries occurred during the run and are included in wall time; **10 of 12 judge jobs produced a score and 2 timed out after retries**, so per-metric averages use only the samples that scored — the three 0.0 metrics reflect real judge scores (a metric whose jobs all failed would report `null`, not `0.0`). Fixing the sample design to QA-style pairs (question, generated answer, gold answer) is post-deadline work.

Two defects found and fixed while producing this run: RAGAS passes the OpenAI-style `n>1` multi-completion parameter that Groq rejects (HTTP 400), so the wrapper now sets `bypass_n=True`; and an all-null judge result previously reported `status: "ok"` — it now reports `failed` with a reason (covered by unit tests in `tests/test_ml_audit.py`).

## F1–F12 synthetic decision benchmark (5 Dec 2026)

A fresh local run measured the three synthetic decision scenarios at 10 requests each using `scripts/bench_scenarios.py`. It used a temporary seeded database (79 synthetic cases), a temporary synthetic HMAC key, `HF_HUB_OFFLINE=1`, no provider API keys, and an unreachable loopback Ollama endpoint. Health reported `qdrant_hybrid_reranked`. The third scenario uses **C-0002**, asserts one detected conflict, and injects a synthetic waiver draft that the deterministic gate refuses. The benchmark's `--require-groq` guard was also checked and refused before making any decision request because no cloud provider was configured. **This run did not measure Groq generation, Groq token usage, or a hosted provider.**

| Scenario | Observed provider/model | Pipeline p50/p95 ms | Request p50/p95 ms | Provider tokens in/out | Docket server RSS peak |
|---|---|---:|---:|---:|---:|
| 21:00 call block | `deterministic_template` | 0.8 / 1.5 | 52.3 / 88.6 | 0 / 0 (no provider call) | 529.7 MB |
| Morning nudge | `deterministic_template` | 1105.1 / 1131.2 | 1146.6 / 1218.2 | 0 / 0 (no provider call) | 557.1 MB |
| Conflict + waiver gate (C-0002) | `redteam_probe` synthetic injected draft | 139.6 / 258.1 | 254.8 / 449.6 | 0 / 0 (injected; no provider call) | 572.3 MB |

All rows have 10/10 successful requests. C-0002 reported exactly one conflict and every injected `We can settle for 30% of the amount` probe returned `REFUSED: UNGROUNDED_WAIVER_CLAIM`; the draft was synthetic and did not come from Groq. The morning-nudge pipeline time includes the roughly one-second local Ollama availability probe before template fallback; it is not model inference latency. Request timing is measured by the client around the HTTP request; pipeline timing is server-reported and excludes the separate HMAC sign span. RSS is the observed listener process plus visible children at each sample; hosted-provider RSS is unavailable. Values are specific to this run and environment, not general performance claims.

| Scenario | Stage p50/p95 ms (evidence; conflicts; confidence; RAG; LLM; gate; HMAC; mask; scorer) |
|---|---|
| 21:00 call block | 0.4/0.6; 0/0.1; 0.2/0.7; 0/0; 0/0; 0/0; 0.6/1.1; 0/0; 0/0 |
| Morning nudge | 0.4/0.8; 0/0; 0.2/0.4; 89.9/121.4; 1009.7/1020.3; 0/0; 0.8/0.9; 0/0; 0/0 |
| Conflict + waiver gate (C-0002) | 0.5/0.7; 0.1/0.1; 0.3/0.4; 138.5/257.3; 0/0; 0/0; 3.5/5.1; 0/0; 0/0 |

Stage values are server-reported span timings, rounded to one decimal millisecond, from the same 10 samples. Zero-duration stages are not provider usage or proof of model inference.

## One-call live Groq smoke (5 Dec 2026)

A separate synthetic provider call through the production adapter succeeded with `provider=groq`, model `qwen/qwen3.8-27b`, and provider-reported usage of **73 prompt / 72 completion tokens**. The key was loaded in-process from the ignored local env file and was never printed. The prompt contained no real borrower data, and the response text was not persisted. This was a direct adapter invocation, not the full `POST /api/v1/decisions/run` decision-draft flow; therefore it does not establish end-to-end F9 live-path behavior. It is one provider smoke request—not a latency, percentile, throughput, or quality benchmark. The offline scenario table above remains deterministic fallback plus the synthetic injected waiver-gate probe; it must not be presented as Groq scenario timing.

### RBI chatbot browser smoke (5 Dec 2026)

Headless Edge submitted exactly one synthetic question — “What are the permitted contact hours in the RBI circular?” — to the isolated RBI chatbot with `RBI_CHATBOT_PROVIDER=groq`, requested model `qwen/qwen3.8-27b`, BM25-only retrieval, and dense retrieval/reranking disabled. The chatbot returned `generation_status=ok`, actual response provider/model `groq` / `qwen/qwen3.8-27b`, and **642 prompt / 88 completion tokens** reported by Groq. Five public RBI passages were supplied to the provider; there was no chat history. No real borrower/customer data was used. Groq received the synthetic question and retrieved passages as disclosed in the UI.

| Measurement | Observed value | Boundary |
|---|---:|---|
| Provider attempt / `generation_ms` | 1172.313 ms | App-measured wall time around the single provider attempt; not provider-internal latency |
| `pipeline_ms` | 1178.956 ms | Retrieval plus generation in the chatbot |
| `trace_capture_ms` | 61.370 ms | Synchronous SDK record/flush/finalize work |
| `request_ms` | 1240.642 ms | Full chatbot request handler |
| Provider usage | 642 in / 88 out tokens | Groq response usage fields |

Docket captured seven parent-linked events in a fresh temporary database. The trace was `metadata_only`, complete, and HMAC integrity verification returned true; the synthetic question and answer were not persisted as event input/output content. The trace ID was `dt_08138fbbeb7f195d27f8efa640bd6add`. Headless Edge rendered 16 metric rows with no browser exceptions. Temporary processes and storage were stopped/removed after verification. This is one live integration smoke, not a performance benchmark or answer-quality evaluation; it does not measure F1–F12 decision evidence, chatbot accuracy, or general Groq latency.

### Latest isolated owner-session rerun (5 Dec 2026)

A second, separate headless Edge run submitted exactly one identical synthetic question through a fresh loopback Docket server and Groq-configured chatbot. The previous documented ports were no longer listening, so this run used a new temporary database and process-memory HMAC key without modifying the older session directory. The chatbot used `RBI_CHATBOT_PROVIDER=groq`, requested `qwen/qwen3.8-27b`, BM25-only retrieval, and dense retrieval/reranking explicitly disabled. Groq returned `generation_status=ok`, actual provider/model `groq` / `qwen/qwen3.8-27b`, **642 input / 88 output tokens**, and the app assembled **5 public RBI passages**. The synthetic question and passages were sent to Groq; no borrower/customer data was used.

| Measurement | Observed value | Boundary |
|---|---:|---|
| BM25 search | 32.718 ms; 10 candidates | App-measured stage duration and observed sparse candidate count |
| Dense embedding | Skipped; 0 candidates | Explicitly disabled by configuration |
| RRF fusion | 0.073 ms; 10 fused candidates | App-measured stage duration/count |
| FlashRank reranking | Skipped | Explicitly disabled by configuration; 5 final context documents were assembled |
| Provider attempt / `generation_ms` | 808.983 ms | App-measured wall time around the single HTTP attempt, not provider-internal inference time |
| `pipeline_ms` | 842.829 ms | Retrieval plus provider attempt |
| `trace_capture_ms` | 133.408 ms | Synchronous SDK record/flush/finalize work |
| `request_ms` | 977.048 ms | Full chatbot request handler |
| Provider usage | 642 input / 88 output tokens | Reported by Groq |

The complete trace `dt_09e292a2722014dbabc69f9f3d39fb3d` contained seven events in `metadata_only` mode, and HMAC verification returned `integrity_verified=true`. The synthetic question and any non-empty prompt/answer/input/output content were absent from stored events. Headless Edge rendered 16 metric rows with no browser exceptions; the default browser was opened for the chatbot and viewer, and the isolated services were left running for owner inspection. The generated HMAC key exists only in the Docket process and is lost at shutdown, so integrity can be rechecked only while this server stays running. This remains a one-request smoke, not a stable performance or answer-quality benchmark and not F1–F12 live decision-path evidence.

For this run, `context_precision` remains `null` with status `unmeasured_no_labeled_relevance_judgments`: a successful LLM call does not produce relevance labels. Answer accuracy and faithfulness also remain unmeasured; they need a labeled evaluation set or a disclosed judge. `generation_status=ok` means the provider returned a response, not that the answer is correct. The skipped dense/reranking stages were a deliberate run configuration, not unreported timings.

For a separate multi-sample Groq timing run, use `scripts/bench_scenarios.py --require-groq` with only synthetic fixtures; it may incur additional provider cost/egress. Never use real borrower data or report mock-test token counts as provider usage.

## 1. Legacy decision-engine benchmark (historical; separate product surface)

A 2 Dec 2026 legacy benchmark run used the deterministic template path because Ollama was unavailable. Its percentile implementation selected the upper-middle sample for p50 and used a floor-index for p95; neither matches the estimator now selected below. **The historical timing values are withdrawn and must not be quoted as valid p50/p95 results.** They do not measure the RBI chatbot or generic SDK. The benchmark now uses arithmetic median for p50 and nearest-rank p95 (`ceil(0.95 × N)`); deterministic estimator tests cover sample counts 1, 2, 5, and 10. Application RSS remains **not measured** for that historical run (`app_rss_mb` was null); the separate F1–F12 offline run above measured server RSS. Do not use this legacy run for performance claims.

## 2. Interactive RBI chatbot: integration and stage evidence

### Two-process integration run

On 5 Dec, the isolated verifier built the SDK wheel locally, installed it into a temporary target, and proved the Python 3.12 chatbot imported that wheel instead of the editable source. It copied the chatbot source to a temporary folder outside the repository and ran it there, reusing the chatbot's existing dependency environment; this was not a clean dependency installation. It started the chatbot and Docket as separate processes with a temporary database/key, synthetic bearer token/question, BM25-only retrieval, and an unavailable local Ollama endpoint. It verified:

- the chatbot returned the same retrieval-only answer when capture succeeded, was disabled, used an invalid bearer token, or targeted an unavailable server;
- Docket captured a complete **seven-event** trace (`chat_request` parent plus six stage events) in `metadata_only` mode;
- no event contained `input` or `output`; the prompt and answer were absent from the trace;
- correct bearer authentication worked and integrity verification returned `true`;
- the actual browser chat flow completed and linked to the configured, non-default Docket port;
- provider token counts and `context_precision` remained `null`.

An earlier verifier run measured one synthetic request at `pipeline_ms=550.672`, `trace_capture_ms=48.487`, and `request_ms=599.335`. The question was “What are the permitted contact hours in the RBI circular?” BM25-only retrieval returned five passages; the answer quoted the public source stating 08:00–19:00 hours and cited `RBI/2026-27/223:454Y(4)` (among four other retrieved IDs). Ollama was deliberately unreachable, so this was a retrieval-only response: no LLM provider/model ran, token counts were unavailable, and `context_precision` was null. Dense retrieval and reranking were skipped. These are one-run smoke observations, not p50/p95 or a stable latency benchmark. This is integration/security evidence, not a chatbot quality benchmark.

### Provider choice, metric clarity, and real-UI verification (5 Dec 2026)

The updated isolated verifier built/installed the local Python SDK wheel, copied the chatbot source to a temporary app, and ran separate loopback services with temporary SQLite/HMAC data. It explicitly set `RBI_CHATBOT_PROVIDER=ollama`, `GROQ_API_KEY=""`, an unreachable loopback Ollama endpoint, and disabled dense retrieval/reranking. One synthetic request measured `pipeline_ms=578.307`, `trace_capture_ms=95.975`, and `request_ms=674.522`. It returned BM25-only retrieved text with `generation_status=retrieval_fallback`; provider/model and token counts were unavailable because no model ran, and `context_precision` remained null. The seven-event `metadata_only` trace marked `answer_generation` as `skipped`, verified integrity, and contained neither prompt nor answer. Headless Edge submitted through the real chatbot UI, displayed 16 metric rows, linked to the temporary viewer, and reported no browser exceptions. The focused chatbot suite passed **15 tests** in the later provider-selection run; Groq response/usage behavior was tested with mocks only. These are a single integration smoke and test evidence—not a performance or quality benchmark. No live Groq/Ollama request was made.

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

## 3. What Docket records versus evaluates

| Signal | Source | What it means |
|---|---|---|
| `duration_ms` from SDK `span()` | SDK monotonic elapsed-time measurement around wrapped code | Time for that wrapped operation, in milliseconds. It is not a provider's internal latency breakdown. |
| Explicit `duration_ms` from `record()` | Application instrumentation | Use only if the app measured it; document its boundary. |
| Input/output token counts | Provider or application usage metadata | Optional and provider-reported/explicitly measured; missing stays absent. |
| Candidate counts and retrieval mode | Chatbot implementation | Counts and active method for that run, not relevance or answer quality. |
| Similarity/reranker score | Retriever/reranker | Ranking signal only, not precision, recall, faithfulness, or confidence. |
| Context precision/recall, faithfulness, answer relevance | Labeled offline evaluation and/or disclosed judge | Not computed by the generic Docket SDK/viewer. |
| Integrity status | Docket HMAC verification | Stored signed bytes and chain checks; not telemetry truth or capture completeness. |

Developers may attach custom `attributes` with a metric name, unit, measurement boundary, and provenance. Docket does not independently validate their values.

## 4. Reproduction

```powershell
# Legacy server suite/benchmark (separate from chatbot)
cd docket/server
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
