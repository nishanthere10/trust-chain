# Getting Started with Docket

**Two ways to use Docket:**
1. **Agent Control Plane** (Primary) — Agents self-audit code before committing
2. **Passive Tracing** (Secondary) — Debug RAG/LLM pipelines

---

## 🤖 For Coding Agents (Recommended)

### What You'll Get

- ✅ AI coding agents (Claude Desktop, Cursor, Kiro) check their code **before committing**
- ✅ Agents catch security issues (missing auth, SQL injection, secrets)
- ✅ Agents self-correct and re-check until approved
- ✅ Only safe code reaches your repository

### Prerequisites

- **Python 3.12** and [uv](https://docs.astral.sh/uv/)
- **Claude Desktop** (or Cursor, or Kiro CLI)
- This repository checkout

### 5-Minute Setup

#### 1. Start the Docket Server

```powershell
cd docket/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Keep it running. You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://127.0.0.1:8000
```

#### 2. Add Docket to Claude Desktop

**Location:** `%APPDATA%\Claude\claude_desktop_config.json`

Add this to the `mcpServers` section:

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
        "TRUSTCHAIN_HMAC_KEY": "demo-key-replace-in-production"
      }
    }
  }
}
```

**Replace** `C:/path/to/your/checkout/` with your actual repository path.

#### 3. Restart Claude Desktop

Close and reopen Claude Desktop. Click the 🔌 icon to verify "docket" appears in the MCP server list.

#### 4. Try It

Ask Claude:

> "Create a Python Flask API endpoint called `post_user_registration` that takes email and password from JSON and stores them in the database."

**Watch Claude:**
1. Write initial code
2. **Automatically call `evaluate_action`** (you'll see this in Claude's thinking)
3. See violations: `AUTH_REQUIRED`, `PASSWORD_PLAINTEXT`, `SQL_INJECTION`
4. Self-correct the code
5. Re-check with `evaluate_action`
6. Show you the safe, approved code

**🎉 You just watched Claude audit its own code before showing it to you.**

#### 5. Run the Demo

See it work without Claude Desktop:

```powershell
cd examples/coding-agent-self-audit
python demo.py
```

---

## 🔧 For Developers (Passive Tracing)

If you're instrumenting an existing RAG/LLM application for debugging, follow these steps.

### Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- This repository checkout

### Setup

#### 1. Start the Server

```powershell
cd docket/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

#### 2. Install the Python SDK

From the repository root:

```powershell
pip install ./docket/packages/sdk-py
```

For TypeScript, see [TypeScript SDK README](../docket/packages/sdk-ts/README.md).

#### 3. Instrument Your App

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

#### 4. Inspect the Trace

Open <http://127.0.0.1:8000/traces> and find your trace by ID.

**What you'll see:**
- Span timeline with durations
- Attributes (provider, model, token counts)
- Read-only replay (no re-execution)
- HMAC integrity verification

---

## 📚 Next Steps

### For Agent Control Plane
- **[Agent Guide](agent-guide.md)** — Claude Desktop, Cursor, Kiro setup
- **[Policy Packs](policy-packs.md)** — Customize security rules
- **[Demo](../examples/coding-agent-self-audit/)** — Watch the full workflow

### For Passive Tracing
- **[Developer Guide](developer-guide.md)** — Instrument RAG/LLM pipelines
- **[Python SDK](../docket/packages/sdk-py/)** — API reference
- **[TypeScript SDK](../docket/packages/sdk-ts/)** — API reference

---

## 🔒 Security Notes

- **Self-hosted by default** — Your code/traces never leave your infrastructure
- **Metadata-only by default** — Content capture requires explicit opt-in
- **Fail-open SDK** — Transport errors don't break your application
- **HMAC integrity** — Detect tampering of stored traces

---

## 🐛 Troubleshooting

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

## ⚙️ Advanced Configuration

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

**Ready to watch agents audit themselves? [Try the demo →](../examples/coding-agent-self-audit/)**
