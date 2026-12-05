# RBI Field Notes — isolated local RAG chatbot

A fictional, local-only chat application that demonstrates a retrieval workflow over the repository's public RBI guideline text. It lives outside the TrustChain server and does not import TrustChain server modules. Its only TrustChain integration is the public Python trace SDK, configured to send metadata-only events to the generic trace API.

- User prompts and answers are synthetic demo interactions; do not use borrower or customer data.
- The RBI rule text is sourced from the public corpus at `requirements/05-rbi-guidelines.json`; the app's bundled copy is checked byte-for-byte against it. The legal source text itself is **not synthetic**.
- Local Ollama generation is optional. If unavailable, the app returns a clearly labeled retrieval-only answer.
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
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Open `http://127.0.0.1:8090/`, ask a synthetic example question, then open TrustChain's **Traces** view. A captured trace is named `rbi-rag-chatbot` and records the available stages; dense retrieval, reranking, and generation can be skipped when their local models are unavailable. Read `retrieval_mode`, stage methods, and missing telemetry from the actual response rather than assuming every stage ran. Capture is passive: it does not change or gate the chatbot result.

To run the chatbot without TrustChain, leave `TRUSTCHAIN_TRACE_URL` unset. Chat responses still work and report capture as disabled. When the trace server is configured but unavailable, the SDK is fail-open and the answer is still returned.

## Local model and retrieval

The app calls only local Ollama using `OLLAMA_URL` (default `http://127.0.0.1:11434`) and `OLLAMA_MODEL` (default `qwen2.5:1.5b`). Install/start Ollama and pull the selected model separately if you want generated answers. If Ollama is unavailable, the app returns relevant public passages without pretending generation or token telemetry occurred.

Retrieval uses `bm25s` sparse search, FastEmbed dense search, reciprocal-rank fusion (`k=60`), then FlashRank cross-encoder reranking when its local model is available. Each optional stage can fall back independently; `/api/health` reports the active mode. First startup may need to download FastEmbed and FlashRank models. Set `RBI_CHATBOT_CACHE_DIR` to choose the model cache, or set `RBI_CHATBOT_DENSE=false` / `RBI_CHATBOT_RERANKER=false` to disable optional model stages. Model downloads require network access; do not describe a stage as active until health/runtime telemetry confirms it.

## Metrics and what they mean

The UI reports stage durations measured with `time.perf_counter()`, candidate counts from the actual retrieval run, and generation duration/token counts only when Ollama returns them. `pipeline_ms` covers retrieval plus generation; `trace_capture_ms` measures the synchronous SDK record/flush/finalize work; `request_ms` is the full chat handler time. A missing stage or token count is shown as **Not reported**, not zero. `rank_score` is an ordering score, not confidence or answer quality. Live context precision is intentionally `null`: it needs query-level relevance labels and is not inferred from similarity scores. Use a labeled offline evaluation set for Recall@k, MRR, nDCG, context precision/recall, or answer faithfulness.

TrustChain events contain an application-level `chat_request` parent and child stage events, with measured pipeline duration, retrieval mode, candidate counts, provider/model identifiers, and provider-reported token counts. The SDK's default `metadata_only` mode means prompts, passage text, and answers are not sent to TrustChain. Do not turn on content capture for real or sensitive data.

Developers can add their own numeric or categorical telemetry as SDK event `attributes`; choose an explicit unit and provenance, and omit a value when it was not measured. For example, pass `attributes={"reranker": "flashrank", "candidate_count": len(candidates)}` to `trace.record(...)` around the relevant work. Do not call a similarity score a precision or accuracy metric. The current verified state and measured values are documented separately in [`../../docs/benchmark.md`](../../docs/benchmark.md); the one-query reranker probe is not a p50/p95 benchmark.

### Verification state (5 Dec 2026)

The isolated two-process check built the Python SDK wheel locally, installed it into a temporary target, and ran the Python 3.12 chatbot with that wheel rather than the editable SDK source. A synthetic request used BM25-only retrieval and the retrieval fallback because Ollama was unavailable. TrustChain captured seven parent-linked `metadata_only` events and verified integrity. Headless Edge submitted a chat through the real UI, and the trace link used the configured server URL. Disabled capture, an incorrect bearer token, and an unavailable server all returned the same answer. This is integration evidence, not a quality or latency benchmark. See [`../../docs/benchmark.md`](../../docs/benchmark.md) for the single-run timings, null metrics, and limitations.

## API

- `GET /api/health` — active retrieval mode, corpus rule count, configured model, trace toggle.
- `POST /api/chat` — `{ "question": "...", "history": [{"role":"user|assistant", "content":"..."}] }`. If the pipeline fails after a partial trace is captured, the `500` response includes `X-TrustChain-Trace-ID` when available.
- `GET /` — local single-page chat and retrieval inspector.

History is held in the browser tab and sent only to this local app for follow-up context. It is not persisted. The trace client sends metadata only.

## Tests

```powershell
uv run pytest
```

Tests use fakes for generation and TrustChain transport, exercise retrieval against the bundled source, and never need Ollama or model downloads.
