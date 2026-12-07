# Docket — Domain-Agnostic AI Tracing & Agent Control Platform

**Docket is a lightweight, self-hosted platform for tracing AI applications and enabling coding agents to self-audit before committing code.**

## What is Docket?

Docket provides two core capabilities:

### 1. **Passive Tracing for AI Applications**
Instrument your AI app (RAG, LLM, agents, tools) with our Python or TypeScript SDKs. Docket captures:
- Span metadata (latency, tokens, attributes)
- Multi-stage pipeline flows
- Provider-reported metrics
- HMAC-signed integrity verification

**Domain-agnostic:** Works with any AI application — chatbots, coding assistants, decision engines, search systems, etc.

### 2. **Agent Control Plane (MCP Tools)**
Provide coding agents (Claude, Cursor, Devin) with pre-execution policy gates:
- `evaluate_action` — Catch auth bugs, SQL injection, secrets before commit
- `read_trace` — Identify performance bottlenecks from completed traces
- `explain_decision` — Understand why agent chose library X over Y

**Self-auditing agents:** Agents call Docket's MCP tools to check their own work before executing.

---

## Repository Structure

```
docket/
├── server/              # Docket trace server + MCP tools
│   ├── app/            # FastAPI application
│   │   ├── api/       # REST API routes
│   │   ├── domain/    # Core logic (traces, packs, agent runs)
│   │   └── mcp/       # MCP server + agent tools
│   ├── tests/         # Server tests
│   └── pyproject.toml
│
└── packages/           # SDKs for client instrumentation
    ├── sdk-py/        # Python SDK (trustchain_debug)
    └── sdk-ts/        # TypeScript SDK (trustchain-ai)
```

---

## Quickstart

### 1. Start the Docket Server

```powershell
cd docket/server
uv sync
uv run docket serve --host 127.0.0.1 --port 8000
```

Open:
- Trace Viewer: `http://127.0.0.1:8000/traces`
- API Docs: `http://127.0.0.1:8000/docs`

### 2. Install an SDK

**Python:**
```powershell
cd docket/packages/sdk-py
uv build
uv pip install dist/trustchain_debug-*.whl
```

**TypeScript:**
```powershell
cd docket/packages/sdk-ts
npm ci
npm run build
npm pack
# Install trustchain-ai-*.tgz in your app
```

### 3. Instrument Your App

**Python Example:**
```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant"
)
trace = traces.start_trace(metadata={"user_id": "user_123"})

with trace.span(kind="model", name="answer"):
    answer = call_your_model()

capture = trace.finish()
print(f"Trace ID: {capture.trace_id}")
```

**TypeScript Example:**
```typescript
import { DebugTraceClient } from 'trustchain-ai';

const client = new DebugTraceClient({
  baseUrl: 'http://127.0.0.1:8000',
  projectId: 'my-app',
  appName: 'assistant'
});

const trace = client.startTrace({ metadata: { userId: 'user_123' } });
await trace.span('model', 'answer', async () => {
  return await callYourModel();
});

const capture = await trace.finish();
console.log('Trace ID:', capture.traceId);
```

---

## MCP Agent Control Plane

### Setup for Claude Desktop

1. Create `.mcp-config.json` in your project:

```json
{
  "mcpServers": {
    "docket": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "/absolute/path/to/docket/server",
        "docket-mcp",
        "--transport",
        "stdio"
      ],
      "env": {
        "TRUSTCHAIN_HMAC_KEY": "dev-key-replace-in-production"
      }
    }
  }
}
```

2. Add to Claude Desktop's MCP configuration
3. Claude can now call Docket's agent tools

### Available Agent Tools

- **`evaluate_action`** — Pre-execution policy gate
  - Checks code against security rules (AUTH_REQUIRED, SQL_INJECTION, etc.)
  - Returns violations + fix recommendations
  - Agent self-corrects before committing

- **`read_trace`** — Performance debugging
  - Reads completed trace from Docket API
  - Identifies bottlenecks (slowest spans)
  - Provides optimization recommendations

- **`explain_decision`** — Decision rationale
  - Explains why agent chose option X over Y
  - Scores alternatives against constraints
  - Returns confidence + attribution

### Policy Packs

Create `.trustchain/packs/coding-safety.json`:

```json
{
  "id": "coding-safety",
  "version": "1.0.0",
  "rules": [
    {
      "id": "AUTH_REQUIRED",
      "pattern": "def\\s+(post|put|delete)_[a-z_]+\\s*\\(",
      "require": "@require_auth|@login_required",
      "severity": "critical",
      "message": "POST/PUT/DELETE endpoints must have authentication"
    }
  ]
}
```

---

## Architecture

```
┌─────────────────────────────────┐
│  Your AI Application            │
│  ├── RAG / LLM / Tools          │
│  └── Docket SDK                 │  (Passive tracing)
└────────────┬────────────────────┘
             │ Span metadata
             ↓
┌─────────────────────────────────┐
│  Docket Server                  │
│  ├── Trace API (/api/v1)       │
│  ├── HMAC Chain Storage         │
│  ├── MCP Server (stdio/HTTP)   │  (Agent tools)
│  └── Trace Debugger UI          │
└─────────────────────────────────┘
             ↑
             │ MCP stdio
┌─────────────────────────────────┐
│  Coding Agent (Claude/Cursor)   │
│  ├── Writes code                │
│  ├── Calls evaluate_action()    │  (Self-audit)
│  ├── Sees violations            │
│  └── Self-corrects              │
└─────────────────────────────────┘
```

---

## Key Features

### For AI Application Tracing
- **Passive & fail-open:** Never breaks your app
- **PII redaction by default:** Metadata-only capture
- **Multi-stage pipelines:** Capture retrieval → rerank → generation flows
- **Provider-agnostic:** Works with any LLM provider
- **Integrity verification:** HMAC-SHA256 chain detects tampering

### For Coding Agents
- **Pre-execution gates:** Catch bugs before commit
- **Self-correcting agents:** Agent sees violations and fixes them
- **Performance debugging:** Identify bottlenecks from traces
- **Decision attribution:** Understand why agent chose X over Y

---

## Documentation

| Guide | Location |
|---|---|
| **Getting Started** | `../docs/getting-started.md` |
| **Developer Guide** | `../docs/developer-guide.md` |
| **Agent Guide (MCP)** | `../docs/agent-guide.md` |
| **API Reference** | `../docs/api-design.md` |
| **Security & Privacy** | `../docs/threat-model.md` |

---

## Tests

```powershell
# Server tests
cd docket/server
uv run pytest -q

# Python SDK tests
cd docket/packages/sdk-py
uv run pytest -q

# TypeScript SDK tests
cd docket/packages/sdk-ts
npm test
```

---

## Test Applications

We validate Docket with real-world test applications:

- **RBI Compliance Chatbot:** See `test-applications/rbi-compliance-chatbot/`
  - RAG pipeline with BM25 + rerank + LLM
  - Tests multi-stage tracing, provider fallback, PII redaction
  - Domain-specific but uses generic Docket SDKs

---

## Contributing

See `../AGENTS.md` and `../current-update.md` for development workflow.

---

## License

See `../LICENSE`.
