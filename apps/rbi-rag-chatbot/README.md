# RBI Field Notes — isolated local RAG chatbot

A fictional chat application that demonstrates a retrieval workflow over the repository's public RBI guideline text. The app and retrieval pipeline run locally; generation can use Groq (cloud), Ollama (local), or retrieval-only fallback. It lives outside the TrustChain server and does not import TrustChain server modules. Its only TrustChain integration is the public Python trace SDK, configured to send metadata-only events to the generic trace API.

- User prompts and answers are synthetic demo interactions; do not use borrower or customer data.
- The RBI rule text is sourced from the public corpus at `requirements/05-rbi-guidelines.json`; the app's bundled copy is checked byte-for-byte against it. The legal source text itself is **not synthetic**.
- Provider mode defaults to `auto`: Groq is preferred when `GROQ_API_KEY` is configured; otherwise Ollama is tried. If configured providers fail, the app returns a clearly labeled retrieval-only answer. You can force `groq` or `ollama`.
- Groq sends the question, recent conversation history, and retrieved public passages to the external provider. Use synthetic prompts only; never send borrower/customer data. API keys are read from the process environment and are not included in TrustChain traces or API responses.
- This is a retrieval demo, not legal or financial advice and not a compliance decision system.

## Run the two local processes

Use two terminals from the repository root.

### 1. Start TrustChain

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

The generic trace API and viewer are at `http://127.0.0.1:8000/`. The chatbot does not need a seeded decision database. The server reuses the existing local HMAC key and database during this folder transition; on a fresh install, the CLI creates a local development key under `.trustchain/`. Set `TRUSTCHAIN_DB_PATH` to choose a database explicitly.

### 2. Start the chatbot

```powershell
cd apps/rbi-rag-chatbot
uv sync
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8000"
# Optional cloud generation; set this in your shell, never in source or a trace:
$env:GROQ_API_KEY = "<your-key>"
$env:TRUSTCHAIN_CLOUD_MODEL = "qwen/qwen3.8-27b"
$env:RBI_CHATBOT_PROVIDER = "auto"
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

`RBI_CHATBOT_PROVIDER` accepts `auto`, `groq`, or `ollama`. `auto` tries Groq first when `GROQ_API_KEY` is present, then local Ollama if Groq is unavailable. Without a Groq key, `auto` uses Ollama. `groq` requires a key and uses `TRUSTCHAIN_CLOUD_MODEL` (default `qwen/qwen3.8-27b`); `ollama` uses `OLLAMA_URL` and `OLLAMA_MODEL`. A failed or unconfigured provider falls back to retrieved public text, not fabricated generation. The health response and UI show the selected mode/provider/model without exposing credentials.

Open `http://127.0.0.1:8090/`, ask a synthetic example question, then open TrustChain's **Traces** view. A captured trace is named `rbi-rag-chatbot` and records the available stages; dense retrieval, reranking, and generation can be skipped when their local models are unavailable. Read `retrieval_mode`, stage methods, and missing telemetry from the actual response rather than assuming every stage ran. Capture is passive: it does not change or gate the chatbot result.

To run the chatbot without TrustChain, leave `TRUSTCHAIN_TRACE_URL` unset. Chat responses still work and report capture as disabled. When the trace server is configured but unavailable, the SDK is fail-open and the answer is still returned.

## Generation providers and retrieval

Groq uses the OpenAI-compatible chat-completions endpoint, `GROQ_API_KEY`, and `TRUSTCHAIN_CLOUD_MODEL` (default `qwen/qwen3.8-27b`). Ollama uses `OLLAMA_URL` (default `http://127.0.0.1:11434`) and `OLLAMA_MODEL` (default `qwen2.5:1.5b`); install/start Ollama and pull the selected model separately. `RBI_CHATBOT_GROQ_TIMEOUT_SECONDS` and `OLLAMA_TIMEOUT_SECONDS` control provider timeouts.

When Groq is selected, the question, recent chat history, and retrieved passages leave the local machine for the configured external provider. Keep inputs synthetic. No prompts, answers, API keys, or provider request payloads are persisted in TrustChain's metadata-only trace. If no model is available, the response clearly identifies retrieval-only fallback; no provider/model/token values are invented.

Retrieval uses `bm25s` sparse search, FastEmbed dense search, reciprocal-rank fusion (`k=60`), then FlashRank cross-encoder reranking when its local model is available. Each optional stage can fall back independently; `/api/health` reports the active mode. First startup may need to download FastEmbed and FlashRank models. Set `RBI_CHATBOT_CACHE_DIR` to choose the model cache, or set `RBI_CHATBOT_DENSE=false` / `RBI_CHATBOT_RERANKER=false` to disable optional model stages. Model downloads require network access; do not describe a stage as active until health/runtime telemetry confirms it.

## Metrics and what they mean

The UI reports stage durations measured with `time.perf_counter()`, candidate counts from the actual retrieval run, and provider-reported token counts. `generation_ms` is shown only for one successful provider attempt; it is null when no model ran or auto mode required multiple provider attempts. `provider_attempt_ms` is locally measured elapsed time across provider attempts, including failed/fallback attempts—it is not provider inference time. The UI also shows provider/model, attempted providers, generation/fallback status, citation-check status, and why optional retrieval stages were skipped. `pipeline_ms` covers retrieval plus provider attempts; `trace_capture_ms` measures synchronous SDK record/flush/finalize work; `request_ms` is the full chat handler time. Missing stages/tokens are unavailable, not zero. `rank_score` is an ordering score, not confidence or answer quality. Live `context_precision` is intentionally `null`: it needs query-level relevance labels and is not inferred from similarity scores. Use a labeled offline evaluation set for Recall@k, MRR, nDCG, context precision/recall, or answer faithfulness.

TrustChain events contain an application-level `chat_request` parent and child stage events, with measured pipeline duration, retrieval mode, candidate counts, provider/model identifiers, provider attempts/fallback reason, and provider-reported token counts when available. Retrieval-only responses record `answer_generation` as skipped with an explicit reason; they are not model runs. The SDK's default `metadata_only` mode means prompts, passage text, and answers are not sent to TrustChain. Do not turn on content capture for real or sensitive data.

This chatbot's trace is generic RAG telemetry, not SNH-AI-05 F1–F12 decision evidence. The separate synthetic **Decision Inspector**, **Outcomes & Accuracy**, and related audit surfaces live in the TrustChain viewer under **Examples**. The chatbot links there when trace capture is available; decision/outcome fields are never fabricated in RAG events. TrustChain records telemetry supplied or measured by the app; it does not decide or evaluate chatbot answer quality.

Developers can add their own numeric or categorical telemetry as SDK event `attributes`; choose an explicit unit and provenance, and omit a value when it was not measured. For example, pass `attributes={"reranker": "flashrank", "candidate_count": len(candidates)}` to `trace.record(...)` around the relevant work. Do not call a similarity score a precision or accuracy metric. The current verified state and measured values are documented separately in [`../../docs/benchmark.md`](../../docs/benchmark.md); the one-query reranker probe is not a p50/p95 benchmark.

### Earlier integration baseline (5 Dec 2026; before provider-choice update)

The earlier isolated two-process check built the Python SDK wheel locally, installed it into a temporary target, and ran the Python 3.12 chatbot with that wheel rather than the editable SDK source. A synthetic request used BM25-only retrieval and fallback because Ollama was unavailable. TrustChain captured seven parent-linked `metadata_only` events and verified integrity. Headless Edge submitted a chat through the real UI, and disabled capture, incorrect bearer auth, and unavailable trace server left the answer unchanged. This is integration evidence, not a quality or latency benchmark.

### Provider-choice phase verification (5 Dec 2026)

The updated two-process verifier passed with `RBI_CHATBOT_PROVIDER=ollama`, an unreachable loopback Ollama endpoint, Groq credentials explicitly blanked, and chat submission gated until provider health is confirmed. It exercised the updated API/UI and a local Python SDK wheel: BM25/RRF ran, dense retrieval and reranking were disabled, generation honestly fell back to retrieved public text, and the seven-event metadata-only trace verified with no prompt/answer persisted. Headless Edge passed with 16 displayed metric rows and no browser exceptions. Chatbot tests passed with mocked Groq success/usage, selection, fallback, and citation rejection. No live Groq/Ollama request or answer-quality evaluation occurred. See [`../../docs/benchmark.md`](../../docs/benchmark.md) for the one-request smoke timings and limitations.

## API

- `GET /api/health` — active retrieval mode, corpus rule count, provider mode/preference/model, whether Groq is configured (boolean only), cloud-egress intent, trace toggle. It never returns the key.
- `POST /api/chat` — `{ "question": "...", "history": [{"role":"user|assistant", "content":"..."}] }`. If the pipeline fails after a partial trace is captured, the `500` response includes `X-TrustChain-Trace-ID` when available.
- `GET /` — local single-page chat and retrieval inspector.

History is held in the browser tab and sent to this local app for follow-up context; when Groq is selected, the recent history and current question are also sent to the external provider along with retrieved public passages. History is not persisted by the app. The TrustChain trace client sends metadata only and never receives the prompt/history/answer.

## Tests

```powershell
uv run pytest
```

Tests mock Groq/Ollama responses and TrustChain transport, exercise provider selection/fallback/citation rejection and retrieval against the bundled source, and never need a live Groq key, Ollama service, or model downloads.
