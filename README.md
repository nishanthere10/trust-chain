# Docket

**See the exact path behind your AI app.** Docket is a lightweight, self-hosted tracing, read-only replay, and integrity-verification platform powered by the **TrustChain** cryptographic protocol and SDKs (`trustchain-ai` for TypeScript, `trustchain_debug` for Python).

Your application keeps full control of its models, retrievers, tools, and decisions. Docket's SDKs capture the spans you instrument—with **built-in PII redaction and configurable payload capture**—and verify every stored record with an **HMAC-SHA256 hash chain**.

> **Demo Data Notice:** All demo cases, decisions, and outcomes are synthetic. The RBI circular text in `data/rbi_guidelines.json` is public regulatory source material used for the sample RAG and decision apps.

---

## Architecture

```mermaid
flowchart LR
    subgraph App["Your AI Application"]
        RAG["RAG / LLM / Tool Calls"]
        SDK["Docket SDK (TypeScript / Python)"]
        RAG -->|"trace.span(...)"| SDK
    end

    subgraph Server["Docket Server (FastAPI)"]
        API["Trace & Verification API (/api/v1)"]
        HMAC["HMAC-SHA256 Hash Chain"]
        DB[("SQLite Store")]
        API --> HMAC --> DB
    end

    subgraph UI["Developer & Governance Surfaces"]
        LAND["Landing & Docs (/, /docs/)"]
        TRACES["Trace Debugger & Flow Canvas (/traces)"]
        GOV["Decisions, Agent Runs & Calibration"]
    end

    SDK -->|"Signed spans (redacted, fail-open)"| API
    DB --> TRACES
    DB --> GOV
```

## Trace & Verification Flow

```mermaid
sequenceDiagram
    participant App as AI App + SDK
    participant API as Docket API
    participant Store as SQLite + HMAC Chain
    participant UI as Trace Debugger UI

    App->>App: Execute retrieval / model / tool step
    App->>API: POST span metadata (start/finish, latency, attributes)
    API->>Store: Append event & sign HMAC-SHA256 chain link
    UI->>API: Load trace & open interactive Flow Canvas
    UI->>UI: Read-only step playback (never reruns models/tools)
    UI->>API: Verify integrity
    API-->>UI: Hash-chain verification status (verified / tampered)
```

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Backend API** | Python 3.12, FastAPI, Uvicorn, `uv` |
| **Storage & Integrity** | SQLite (WAL mode), HMAC-SHA256 chained event records |
| **Developer SDKs** | Python (`trustchain-debug`), TypeScript (`trustchain-ai`) |
| **Workbench & Docs UI** | Vanilla HTML/CSS/JS, interactive SVG Flow Canvas, Chart.js, Marked + DOMPurify |
| **Sample RAG App** | FastAPI, BM25S sparse search + optional FlashRank / Groq / Ollama (`apps/rbi-rag-chatbot`) |

---

## Key Features

- **Explicit, Passive Instrumentation:** Wrap only the retrieval, model, tool, or policy spans you care about in Python or TypeScript. Transport failures fail open by default so your app never breaks.
- **Privacy & PII Redaction by Default:** Sensitive fields are redacted automatically before persistence, with opt-in payload capture when deep debugging is needed.
- **Interactive Flow Canvas & Read-Only Replay:** Inspect step order, measured latency, and attributes step-by-step without re-executing external models or tools.
- **Cryptographic Integrity Verification:** Every trace and outcome chain is signed with HMAC-SHA256 so post-capture tampering is immediately detected (*integrity verifies stored bytes, not ground truth*).
- **Caller-Linked Decisions & Calibration:** Explicitly correlate SDK traces with signed decisions and outcomes (`examples/rbi-decision-agent/`) and compute calibration strictly from verified records.
- **Policy-Gated Agent Runs:** Inspect multi-step tool executions with rule packs and human approve/reject scoped leases.

---

## Quickstart

### 1. Start the Docket Server

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8010 --seed-demo
```

Open:
- **Landing Page:** <http://127.0.0.1:8010/>
- **Workbench UI:** <http://127.0.0.1:8010/workbench>
- **Developer Docs Portal:** <http://127.0.0.1:8010/docs/>

### 2. Install an SDK from Source

**Python:**
```powershell
pip install ./trustchain/packages/sdk-py
```

**TypeScript:**
```powershell
cd trustchain/packages/sdk-ts
npm ci
npm run build
npm pack
# Install the generated trustchain-ai-0.2.0.tgz in your app
```

### 3. Instrument Your App

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8010",
    project_id="my-app",
    app_name="assistant",
)
trace = traces.start_trace(metadata={"environment": "development"})

try:
    with trace.span(kind="model", name="answer"):
        answer = call_your_model()
finally:
    capture = trace.finish()

print(capture.trace_id, capture.capture_status)
```

See the [TypeScript SDK README](trustchain/packages/sdk-ts/README.md) for the async TypeScript equivalent.

### 4. Run the Sample RAG App (Optional)

```powershell
cd apps/rbi-rag-chatbot
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8010"
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Open <http://127.0.0.1:8090/>, ask a question, and click **Open trace in Docket**.

---

## Documentation

| Guide | Description |
|---|---|
| [Getting Started](docs/getting-started.md) | Local server setup and first trace capture |
| [Developer Guide](docs/developer-guide.md) | Safe instrumentation, attributes, and redaction |
| [Trace API Reference](docs/api-design.md) | HTTP routes, payloads, tokens, and limits |
| [Storage Schema](docs/schema.md) | SQLite schema and HMAC chain structure |
| [Security & Privacy](docs/threat-model.md) | Threat model, redaction, and deployment boundaries |
| [Agents & MCP](docs/agent-guide.md) | MCP resource (`trustchain://docs/agent-guide`) and agent setup |
| [Video Recording Script](docs/video-script.md) | Shot-by-shot demo script with exact routes & clicks |

---

## Repository Map

| Path | Purpose |
|---|---|
| [`trustchain/server/`](trustchain/server/) | FastAPI server, SQLite/HMAC storage, and Trace Workbench UI |
| [`trustchain/packages/sdk-py/`](trustchain/packages/sdk-py/) | Python passive tracing SDK |
| [`trustchain/packages/sdk-ts/`](trustchain/packages/sdk-ts/) | TypeScript passive tracing SDK & CLI |
| [`apps/rbi-rag-chatbot/`](apps/rbi-rag-chatbot/) | Reference RAG app instrumented with the TrustChain Python SDK |
| [`examples/rbi-decision-agent/`](examples/rbi-decision-agent/) | Reference linked decision-to-outcome walkthrough (synthetic demo) |
| [`apps/trustchain-site/`](apps/trustchain-site/) | Landing page and docs portal assets |
| [`docs/`](docs/) | Markdown documentation and portal |

---

## Verification

```powershell
cd trustchain/server; uv run pytest -q
cd ../../apps/rbi-rag-chatbot; uv run pytest -q
cd ../../examples/rbi-decision-agent; uv run pytest -q
cd ../../trustchain/packages/sdk-ts; npm test
```
