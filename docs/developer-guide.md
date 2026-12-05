# Integration guide — add TrustChain to an AI app

**TrustChain is a passive trace layer.** Your application still calls its own retriever, model, tools, and policy code; you add explicit trace/span calls around work you already perform. TrustChain records those events for inspection and **read-only replay**. It does not auto-instrument frameworks, call providers, rerun work, evaluate answer quality, or change application decisions.

**Start here:** follow [Get started](getting-started.md) for local setup. The supported SDKs are **Python** and **TypeScript**. Read the [trace event contract](adr/0001-domain-agnostic-debug-traces.md) before relying on stored fields. The [isolated RAG chatbot](../apps/rbi-rag-chatbot/README.md) is compatibility evidence; the [linked decision example](../examples/rbi-decision-agent/README.md) shows the explicit caller-side correlation used for the featured synthetic decision journey.

## 1. Start a local TrustChain server

From the repository root, in one terminal:

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>. Generic traces do not require seeding the legacy examples. With no trace records, the viewer starts at **Connect an app**. Once the server has received trace events, the default route opens the most recently active project workspace; the project selector is populated from observed trace records and scopes generic trace queries. The connection check performs a real, read-only request to the trace API: a success confirms viewer read access, not SDK write credentials, capture completeness, or that your app has sent an event. Trace counts describe loaded API results; they are not hidden project-wide aggregates.

Decision, outcome, evaluation, source-provenance, and policy views remain unavailable for a generic project until it emits the required explicit, versioned semantic data. Generic span names and ordering are not interpreted as decisions, causal edges, evaluation scores, or policy rules. Existing domain-specific examples remain separate and visibly synthetic.

For non-loopback or reverse-proxy access, configure `TRUSTCHAIN_API_TOKEN`, restrict network access, and follow the auth guidance in the ADR. Use a secret generated locally through the environment; never put an HMAC key in source, trace metadata, or screenshots.

## 2. Install the SDK from this checkout

The SDKs are available in this repository. The last recorded check, `npm view trustchain-ai version` on 4 Dec 2026, returned 404. Recheck before relying on a public npm install. **PyPI publication has not been verified.** Use the checkout workflows below unless registry availability has been confirmed.

### Python

From the TrustChain repository root:

```powershell
pip install ./trustchain/packages/sdk-py
```

### TypeScript

Build the package in the checkout first:

```powershell
cd trustchain/packages/sdk-ts
npm ci
npm run build
npm pack
```

`npm pack` writes `trustchain-ai-0.2.0.tgz` in the SDK directory. Copy the archive into your application directory, then install it from there:

```powershell
npm install ./trustchain-ai-0.2.0.tgz
```

After registry publication is confirmed, the package's registry installation instructions can replace this local-checkout workflow.

## 3. Instrument existing work

### Python

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant",
    api_token=None,  # Set from an environment variable for protected/remote servers.
)
trace = traces.start_trace(metadata={"environment": "development"})

with trace.span(kind="retrieval", name="search", attributes={"method": "bm25"}):
    documents = search(query)

answer = generate(documents)
trace.finish()
```

`span()` measures elapsed wall-clock duration and re-raises an application exception. **Only wrapped work is traced.** Use `trace.record(...)` for an event whose duration or other fields you measured separately.

### TypeScript

```ts
import { createTrustChain } from "trustchain-ai";

const tc = createTrustChain({
  projectId: "my-app",
  debugTrace: {
    baseUrl: "http://127.0.0.1:8000",
    appName: "assistant",
    apiToken: process.env.TRUSTCHAIN_API_TOKEN,
  },
});

const trace = tc.startTrace({ environment: "development" });
const documents = await trace.span(
  { kind: "retrieval", name: "search", attributes: { method: "bm25" } },
  () => search(query),
);
const answer = await generate(documents);
const capture = await trace.finish();
console.log(capture.traceId, capture.captureStatus);
```

`span()` returns the wrapped result and rethrows the same application error. Network writes are buffered until `flush()` or `finish()`. Capture failures fail open by default; use strict capture only if your host application intentionally wants telemetry failure to fail the request.

## 4. Link application decision semantics explicitly

A generic SDK trace does not infer that an operation is a loan decision, policy result, or outcome. If your application needs those records joined, create the semantic link in application code and retain the identifiers separately. The [synthetic decision example](../examples/rbi-decision-agent/README.md) stores the actual decision ID in `legacy_decision_trace_id`; it is distinct from the generic SDK trace ID. This is a worked example, not automatic behavior for other apps.

The example's outcome label is explicitly synthetic. Its signed ledger verifies stored integrity, not whether an outcome is true, who reported it, or whether the underlying instrumentation is complete.

## 5. Add your own metrics safely

TrustChain's generic event contract has common telemetry fields, not a universal set of AI-evaluation scores. Record **custom, measured values** under `attributes`, with clear names and units:

```python
trace.record(
    kind="retrieval",
    name="rerank",
    duration_ms=measured_elapsed_ms,
    attributes={
        "candidate_count": len(candidates),
        "reranker": "flashrank",
        "score_name": "reranker_score",
        "score_unit": "unitless",
        "score_provenance": "local-cross-encoder",
    },
)
```

Guidelines:

- Durations from `span()` are measured by the SDK around the wrapped call. If you pass a duration to `record()`, measure it in your application.
- Token counts are optional. Populate them only from provider-reported usage or an explicitly named tokenizer measurement. TrustChain does not infer tokens from text.
- Counts, cache hits, queue depth, retry counts, and application-specific scores are user instrumentation. Include units/provenance where ambiguity is possible.
- Omit unavailable values; do not serialize a missing value as `0`. Numeric zero means the measurement was actually zero.
- Do not put prompts, retrieved passages, answers, credentials, or personal data in attributes. Metadata-only mode omits event `input`/`output`, but developer-provided attributes are still data you choose to send.

## 6. Metrics are not evaluations

The viewer can present event order, status, measured duration/token telemetry, provider/model identifiers, and custom attributes. It does **not** currently compute generic RAG or answer-quality scores.

For trustworthy RAG evaluation, build a versioned offline dataset with query-level relevance labels and expected answers/citations. Compute retrieval metrics such as Recall@k, MRR, or nDCG from the labels. Context precision/recall require relevant-context judgments. Faithfulness and answer relevance require a disclosed evaluator/judge plus human spot checks. Keep evaluator version, dataset version, sample count, and limitations with the result. Do not call similarity/reranker scores “precision”, “recall”, “faithfulness”, “confidence”, or “accuracy”. The legacy RBI golden-set script measures the legacy pipeline only; it is not a chatbot score.

If you want to make an evaluation run inspectable, record its run ID and aggregate results as explicitly named custom attributes/events. Keep the raw evaluation dataset and sensitive content outside TrustChain unless you have separately reviewed and opted into that data flow.

### Evaluation-platform references (not current TrustChain features)

LangSmith and Langfuse document useful evaluation workflows:

- [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation) separates offline experiments on datasets from online evaluation of live traces. Its documented loop is dataset → evaluators (human, code, judge, or pairwise) → experiment → comparison; production failures can be curated into future test data.
- [Langfuse evaluation overview](https://langfuse.com/docs/evaluation/overview) describes the broader trace → monitor/score → build datasets → experiment → evaluate loop, including online trace scoring, offline experiments, human/automated evaluators, and CI regression checks. See its [evaluation core concepts](https://langfuse.com/docs/evaluation/core-concepts) for the dataset/score/experiment model.

A practical metric set for an application is split by evidence type:

- **Operational telemetry:** end-to-end and per-stage latency, errors/timeouts, retries, cache hits, provider-reported tokens, and cost when the provider supplies a defensible value. These are measured or reported values, not quality scores.
- **Retrieval evaluation:** Recall@k, MRR, and nDCG require a versioned query-to-relevant-document set. Context precision/recall require relevance judgments for retrieved context.
- **Answer evaluation:** correctness, relevance, groundedness/faithfulness, citation quality, abstention, and safety need explicit criteria and references, human review, or a disclosed evaluator/judge. Calibrate judge outputs against human labels and retain sample size and evaluator/dataset versions.

Those platforms are references for a future evaluation workflow, not a feature-equivalence claim. TrustChain currently provides explicit trace capture, read-only replay, integrity verification, and developer-defined attributes; it does not provide their dataset management, experiment runner, online evaluators, judge, score analytics, or regression dashboard. Do not add a quality number to a trace unless its definition, provenance, and evaluation evidence are recorded.

## 7. Capture privacy, integrity, and replay

- **`metadata_only` is the default.** Content capture requires explicit `opt_in`; known secret-like keys and common bearer/API-key strings are redacted before persistence. This is not comprehensive PII detection.
- The SDK sends data only to the TrustChain endpoint you configure; it makes no LLM/provider calls.
- Trace verification checks signed stored records, sequence/parent consistency, and the signed head state. It does not prove telemetry truth, completeness of instrumentation, or correctness of your application.
- Playback is read-only and never reruns a model, tool, or policy.
- The service is a local/self-hosted, single-operator MVP, not a multi-tenant authorization boundary. See the [threat model](threat-model.md).

## 8. RBI RAG chatbot reference

The isolated [`apps/rbi-rag-chatbot/`](../apps/rbi-rag-chatbot/) app is an interactive local RAG showcase, not a required SDK dependency. It supports Groq cloud generation, local Ollama, or retrieval-only fallback (`RBI_CHATBOT_PROVIDER=auto|groq|ollama`). Its available stages can include BM25, optional FastEmbed dense retrieval, RRF, optional FlashRank reranking, context assembly, and generation. Optional stages are read from `retrieval_mode`, `stage_methods`, stage reasons, and nullable metrics—not inferred from the diagram. The app sends only stage metadata and measured values to the Python SDK; prompts, passage text, answers, and provider credentials are not sent to TrustChain by default.

When Groq is selected, the question, recent history, and retrieved public passages are sent to the external provider. Use synthetic inputs only. The latest isolated verification intentionally forced Ollama unavailable and Groq off, so it proved retrieval fallback, metadata-only traces, browser integration, and integrity—not a live model response or chatbot quality. Provider usage remains null unless returned by the provider. See the chatbot README and benchmark notes for setup and exact evidence.
