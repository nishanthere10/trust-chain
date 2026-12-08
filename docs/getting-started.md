# Get started with Docket

**Three ways to use Docket:**
1. **SNH-AI-05 Live Decision Lab (`docket/server` + `apps/rbi-rag-chatbot`)** — Audit live chatbot prompts against 26 RBI rules, enforce deterministic policy gates, capture redacted turns, and learn from post-decision outcomes
2. **Instrument Your Own App (`docket/packages/sdk-py` & `sdk-ts`)** — Passive metadata-only or opt-in trace capture
3. **Connect External Coding Agents via MCP (`docs/agent-guide.md`)** — Pre-execution checks before committing code

---

## 1. Run the SNH-AI-05 Live Decision Lab

Start `docket/server` on a clean database seeded only with the 26 canonical RBI clauses and schema (`n = 0` traces/outcomes until real turns arrive):

```powershell
cd docket/server
uv sync
$env:TRUSTCHAIN_HMAC_KEY = python -c "import secrets; print(secrets.token_hex(32))"
uv run python scripts/seed.py
uv run trustchain serve --host 127.0.0.1 --port 8000
```

In a second terminal, launch the RBI RAG Chatbot (`:8090`) pointed at Docket with explicit opt-in redacted content capture enabled:

```powershell
cd apps/rbi-rag-chatbot
uv sync
$env:TRUSTCHAIN_API_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_CAPTURE_CONTENT = "1"
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Open `http://127.0.0.1:8090/` to trigger missing-info, conflicting-evidence, and harmful-action probes and inspect **"Why Docket Chose This"**, **"What Docket Learnt"**, and live outcomes inside `http://127.0.0.1:8000/`.

---

## 2. Instrument Your Own App (Python/TS SDKs)

Use the Python or TypeScript SDK to send ordered spans and opt-in redacted turn payloads into Docket:

### Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- This repository checkout

### Setup

#### Install the Python SDK

From the repository root:

```powershell
pip install ./docket/packages/sdk-py
```

For TypeScript, see [TypeScript SDK README](../docket/packages/sdk-ts/README.md).

#### Capture a Trace

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant",
)
trace = traces.start_trace(metadata={"environment": "development"})

try:
    # Wrap retrieval step
    with trace.span(
        kind="retrieval",
        name="search",
        attributes={"method": "bm25"}
    ):
        docs = search_documents(query)

    # Wrap model generation
    with trace.span(
        kind="model",
        name="answer",
        attributes={"provider": "openai", "model": "gpt-4"}
    ):
        answer = generate_answer(query, docs)

finally:
    capture = trace.finish()

print(f"Trace ID: {capture.trace_id}")
print(f"Status: {capture.capture_status}")
```

Open <http://127.0.0.1:8000/traces> and inspect span durations, attributes, read-only replay, and HMAC integrity verification.

---

## 3. Connect External Coding Agents via MCP

### What You'll Get

- AI coding agents (Claude Desktop, Cursor, Kiro) check their code **before committing**
- Agents catch security issues (missing auth, SQL injection, secrets)
- Agents self-correct and re-check until approved
- Only safe code reaches your repository

### 5-Minute MCP Setup

Generate a 64-hex `TRUSTCHAIN_HMAC_KEY` in PowerShell (`python -c "import secrets; print(secrets.token_hex(32))"`) and add `docket` to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "docket": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "C:/path/to/your/checkout/docket/server",
        "trustchain-mcp",
        "--transport",
        "stdio"
      ],
      "env": {
        "TRUSTCHAIN_HMAC_KEY": "<paste-generated-64-hex-key>"
      }
    }
  }
}
```

**Replace** `C:/path/to/your/checkout/` with your actual repository path, restart Claude Desktop, and run:

```powershell
cd examples/coding-agent-self-audit
python demo.py
```

See [Agent Guide](agent-guide.md) for full Claude Desktop, Cursor, and Kiro CLI steps.

---

## Next Steps

### For Agent Control Plane
- **[Agent Guide](agent-guide.md)** — Claude Desktop, Cursor, Kiro setup
- **[Policy Packs](policy-packs.md)** — Customize security rules
- **[Demo](../examples/coding-agent-self-audit/)** — Watch the full workflow

### For Passive Tracing
- **[Developer Guide](developer-guide.md)** — Instrument RAG/LLM pipelines
- **[Python SDK](../docket/packages/sdk-py/)** — API reference
- **[TypeScript SDK](../docket/packages/sdk-ts/)** — API reference

---

## Security Notes

- **Self-hosted by default** — Your code/traces never leave your infrastructure
- **Metadata-only by default** — Content capture requires explicit opt-in
- **Fail-open SDK** — Transport errors don't break your application
- **HMAC integrity** — Detect tampering of stored traces

---

## Troubleshooting

### Claude Desktop doesn't show Docket MCP server

1. Check the config path: `%APPDATA%\Claude\claude_desktop_config.json`
2. Verify the `--project` path is absolute and correct
3. Restart Claude Desktop completely (quit and reopen)
4. Check Claude Desktop logs: `%APPDATA%\Claude\logs\mcp.log`

### Demo says "ModuleNotFoundError"

Make sure you're running from the demo directory:
```powershell
cd examples/coding-agent-self-audit
python demo.py
```

### Server won't start

1. Check Python version: `python --version` (must be 3.12)
2. Install uv: `pip install uv`
3. Clear cache: `rm -rf .venv` then `uv sync`

### More help

- **[Agent Guide](agent-guide.md)** — Common MCP setup issues
- **[GitHub Issues](https://github.com/nishanthere10/trust-chain/issues)** — Report bugs

---

## Advanced Configuration

### Environment Variables

```bash
# HMAC key for integrity verification
export TRUSTCHAIN_HMAC_KEY="your-secret-key-here"

# API token for non-loopback access
export TRUSTCHAIN_API_TOKEN="your-api-token-here"
```

### Production Deployment

For production use:
- Use a real `TRUSTCHAIN_HMAC_KEY` (not the demo key)
- Enable `TRUSTCHAIN_API_TOKEN` authentication
- Run behind a reverse proxy (nginx, Caddy)
- Use PostgreSQL instead of SQLite for scale

See [Developer Guide](developer-guide.md) for production setup details.

---

**Ready to watch agents audit themselves? [Try the demo](../examples/coding-agent-self-audit/)**
