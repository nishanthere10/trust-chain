# TrustChain AI

TrustChain is a developer-first, domain-agnostic layer for explicitly recording AI application traces, inspecting recorded events, replaying them without re-running work, and verifying stored-record integrity. The SDK is passive: it does not choose, block, approve, score, or change an application's result.

**Submission target: 6 Dec 2026, noon IST.**

**Developer landing page:** [site source](index.html) · [local preview instructions](apps/trustchain-site/README.md). The page includes SDK quickstarts, installation status, and direct links to the Markdown documentation.

## Repository layout

- [`trustchain/server/`](trustchain/server/): self-hosted FastAPI trace service and viewer. Legacy decision, agent-run, MCP, CLI, and example routes remain available for compatibility.
- [`trustchain/packages/sdk-ts/`](trustchain/packages/sdk-ts/): TypeScript SDK.
- [`trustchain/packages/sdk-py/`](trustchain/packages/sdk-py/): Python SDK.
- [`apps/rbi-rag-chatbot/`](apps/rbi-rag-chatbot/): independent fictional local RAG chatbot demonstrating retrieval, reranking, generation, and optional metadata-only TrustChain capture.
- [`requirements/05-rbi-guidelines.json`](requirements/05-rbi-guidelines.json): canonical public RBI source text. The chatbot's bundled runtime copy is checked byte-for-byte against it.
- [`docs/README.md`](docs/README.md): documentation source-of-truth hierarchy.

For the SNH-AI-05 demonstration, [`examples/rbi-decision-agent/`](examples/rbi-decision-agent/) connects the synthetic decision/outcome workflow to a generic Python SDK trace using an explicit correlation ID. The SDK stays domain-agnostic and does not infer decision semantics; this is a verified example integration, not universal auto-instrumentation. The isolated RBI Q&A chatbot remains separate SDK-compatibility evidence and does not make loan decisions.

## Run the TrustChain server

From the repository root, in PowerShell:

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>. Generic traces work without seeding legacy cases. The CLI reuses the existing local database/key during the folder transition, or creates a local development key for a fresh install. Set `TRUSTCHAIN_DB_PATH` to choose a database explicitly. The SDK quickstarts are shown under **Connect an app**.

## SNH-AI-05 walkthrough

The linked decision example shows evidence/provenance, reasoning, uncertainty, conflicts, policy, the saved decision, an explicitly synthetic outcome, and a verified calibration sample-count change in one viewer journey. It preserves distinct SDK-trace and legacy-decision IDs, and navigation is read-only. Start with the [demo guide](examples/rbi-decision-agent/README.md); the [isolated RAG chatbot guide](apps/rbi-rag-chatbot/README.md) covers the separate compatibility test.

## Use the SDKs

Python SDK from a repository checkout:

```powershell
pip install ./trustchain/packages/sdk-py
```

Then instrument only the work you want recorded:

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant",
)
trace = traces.start_trace(metadata={"environment": "development"})
with trace.span(kind="model", name="answer", provider="ollama", model="qwen2.5:1.5b"):
    answer = call_your_model()
result = trace.finish()
```

TypeScript installation and quickstart: [`trustchain/packages/sdk-ts/README.md`](trustchain/packages/sdk-ts/README.md). As checked on 4 Dec 2026, the public npm registry returned 404 for `trustchain-ai`; use the local build/pack instructions until publication is confirmed. Both SDKs default to metadata-only capture. Trace integrity verifies stored bytes; it does not prove telemetry is truthful or that every application step was instrumented.

## Verify

```powershell
cd trustchain/server
uv run pytest -q
```

SDK test and build commands are documented in each package README. Demo prompts and borrower/case fixtures are synthetic; public RBI source text is real public text, not synthetic data. No real borrower or bank records are included.
