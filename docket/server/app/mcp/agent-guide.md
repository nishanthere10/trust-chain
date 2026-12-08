# Agent guide — MCP setup

**How to connect AI coding agents (Claude Desktop, Cursor, Kiro CLI) to Docket's Agent Control Plane.**

---

## What This Enables

Once connected, your coding agent can:

1. **Check code before committing** — Call `evaluate_action()` to validate against policy rules
2. **Self-correct violations** — See specific violations with recommendations
3. **Re-check until approved** — Loop until all policy gates pass
4. **Inspect traces** — Use `read_trace()` to debug its own work
5. **Explain decisions** — Call `explain_decision()` to understand why a gate blocked

**Result:** Agents catch their own security bugs before you even see the code.

---

## Available MCP Tools

When connected to Docket's MCP server, agents have access to:

| Tool | Purpose | Returns |
|------|---------|---------|
| `evaluate_action` | Check proposed code changes against policy rules | `{approved: bool, violations: [...], recommendations: [...]}` |
| `read_trace` | Retrieve a specific trace by ID | Full trace with spans, timings, attributes |
| `explain_decision` | Get explanation for why an action was blocked | Natural language explanation with rule IDs |

### MCP Resources

| Resource URI | Contents |
|--------------|----------|
| `trustchain://packs` | Installed policy packs and their rule counts |
| `trustchain://runs/{run_id}` | One recorded agent run with steps and outcome |
| `trustchain://calibration` | The signed calibration ledger summary |
| `trustchain://docs/agent-guide` | This guide, served read-only over MCP |

---

## Setup: Claude Desktop

### Prerequisites

- **Claude Desktop** (latest version)
- **Docket server running** on `http://127.0.0.1:8000`
- This repository checkout

### 1. Start the Docket Server

```powershell
cd docket/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Keep this running in one terminal.

### 2. Find Claude Desktop Config

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux:** `~/.config/Claude/claude_desktop_config.json`

If the file doesn't exist, create it.

### 3. Add Docket MCP Server

Edit `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "docket": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "C:/Users/YourName/path/to/docket/server",
        "trustchain-mcp",
        "--transport",
        "stdio"
      ],
      "env": {
        "TRUSTCHAIN_HMAC_KEY": "<generate-with-secrets.token_hex(32)>"
      }
    }
  }
}
```

**Important:**
- Replace `C:/Users/YourName/path/to/` with your actual **absolute** path to the `docket/server` directory
- Use forward slashes (`/`) even on Windows
- The path should end with `/docket/server` (not `/trustchain/server`)

### 4. Restart Claude Desktop

Completely quit Claude Desktop (right-click tray icon → Quit) and reopen.

### 5. Verify Connection

Click the MCP plug icon in Claude Desktop. You should see:

- **docket** in the server list
- Status: **Connected** (green dot)

If not connected, see [Troubleshooting](#troubleshooting) below.

### 6. Try It

Ask Claude:

> "Create a Python Flask API endpoint called `post_user_registration` that takes email and password from JSON and stores them in the database."

**You should see:**
1. Claude writes initial code
2. Claude's thinking shows: "Let me check this with evaluate_action..."
3. Claude sees violations (AUTH_REQUIRED, SQL_INJECTION, PASSWORD_PLAINTEXT)
4. Claude says: "I need to fix these issues first"
5. Claude rewrites with:
   - `@require_auth` decorator
   - Parameterized SQL query
   - `bcrypt.hashpw()` for password
6. Claude calls `evaluate_action` again
7. Approved — Claude shows you the safe code

**Claude just audited its own code.**

---

## Setup: Cursor

### Prerequisites

- **Cursor IDE** (latest version)
- **Docket server running** on `http://127.0.0.1:8000`
- This repository checkout

### 1. Start the Docket Server

```powershell
cd docket/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

### 2. Add MCP Server in Cursor

1. Open Cursor Settings (Cmd+, or Ctrl+,)
2. Go to **Features** → **Model Context Protocol**
3. Click **Add MCP Server**
4. Fill in:
   - **Name:** `docket`
   - **Command:** `uv`
   - **Args:** `run --project /absolute/path/to/docket/server trustchain-mcp --transport stdio`
   - **Environment Variables:**
     - `TRUSTCHAIN_HMAC_KEY` = `<generate-with-secrets.token_hex(32)>`

### 3. Restart Cursor

Close and reopen Cursor completely.

### 4. Verify

In Cursor's AI chat, you should see "MCP: docket" badge indicating it's connected.

### 5. Try It

Ask Cursor's AI:

> "Write a POST endpoint for user registration with email and password."

Cursor will automatically call `evaluate_action` and self-correct violations.

---

## Setup: Kiro CLI

### Prerequisites

- **Kiro CLI** (latest version)
- **Docket server running** on `http://127.0.0.1:8000`
- This repository checkout

### 1. Start the Docket Server

```powershell
cd docket/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

### 2. Add MCP Server to Kiro Config

**Location:** `~/.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "docket": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "/absolute/path/to/docket/server",
        "trustchain-mcp",
        "--transport",
        "stdio"
      ],
      "env": {
        "TRUSTCHAIN_HMAC_KEY": "<generate-with-secrets.token_hex(32)>"
      }
    }
  }
}
```

### 3. Verify

```bash
kiro mcp list
```

You should see `docket` in the list of connected servers.

### 4. Try It

```bash
kiro chat
```

Then ask:

> "Create a Flask endpoint for user login with email and password."

Kiro's agent will use `evaluate_action` to check the code before showing it.

---

## How Agents Use the Tools

### `evaluate_action` — Pre-Commit Code Check

**Agent calls:**
```python
result = evaluate_action(
    action_type="code_change",
    proposed_changes={
        "files": [
            {"path": "api.py", "content": "def post_users(): ..."}
        ]
    },
    context={"language": "python"}
)
```

**Docket responds:**
```json
{
  "approved": false,
  "violations": [
    {
      "rule": "AUTH_REQUIRED",
      "severity": "critical",
      "message": "POST/PUT/DELETE endpoints must have authentication decorator",
      "line": 1,
      "pattern_matched": "def post_users():"
    },
    {
      "rule": "SQL_INJECTION",
      "severity": "critical",
      "message": "SQL injection vulnerability detected",
      "line": 3,
      "pattern_matched": "db.execute(f'INSERT..."
    }
  ],
  "recommendations": [
    "Add @require_auth decorator before function definition",
    "Use parameterized queries: execute(query, params)"
  ]
}
```

**Agent then:**
1. Sees `approved: false`
2. Reads `violations` and `recommendations`
3. Rewrites the code to fix issues
4. Calls `evaluate_action` again
5. Repeats until `approved: true`
6. Commits only the approved code

---

### `read_trace` — Debug Agent's Own Work

**Agent calls:**
```python
trace = read_trace(trace_id="run-20261207-123456")
```

**Docket responds:**
```json
{
  "trace_id": "run-20261207-123456",
  "spans": [
    {
      "name": "bm25_search",
      "kind": "retrieval",
      "duration_ms": 32.7,
      "attributes": {"candidates": 10}
    },
    {
      "name": "answer_generation",
      "kind": "model",
      "duration_ms": 809.0,
      "attributes": {"provider": "groq", "tokens_in": 642, "tokens_out": 88}
    }
  ]
}
```

**Agent uses this to:**
- Identify bottlenecks (slow spans)
- Debug failures (error attributes)
- Understand its own execution path

---

### `explain_decision` — Understand Blocks

**Agent calls:**
```python
explanation = explain_decision(
    action_id="action-abc123",
    rule_id="AUTH_REQUIRED"
)
```

**Docket responds:**
```json
{
  "rule_id": "AUTH_REQUIRED",
  "severity": "critical",
  "pattern": "def\\s+(post|put|delete)_[a-z_]+\\s*\\(",
  "require": "@require_auth|@login_required",
  "explanation": "This rule ensures that all state-changing HTTP endpoints (POST, PUT, DELETE) have authentication. Without authentication, any user could call these endpoints and modify data. The @require_auth decorator verifies the user's session before allowing the operation.",
  "examples": [
    "Before: def post_users(): ...",
    "After: @require_auth\ndef post_users(): ..."
  ]
}
```

---

## Troubleshooting

### Claude Desktop: "docket" doesn't appear in MCP server list

**Check the config path:**
```powershell
# Windows
echo %APPDATA%\Claude\claude_desktop_config.json

# Should show something like:
# C:\Users\YourName\AppData\Roaming\Claude\claude_desktop_config.json
```

**Verify the JSON is valid:**
```powershell
# Windows PowerShell
Get-Content "$env:APPDATA\Claude\claude_desktop_config.json" | ConvertFrom-Json
```

If this errors, your JSON has syntax issues (missing comma, extra comma, wrong quotes).

**Check the path is absolute:**
```json
// Wrong (relative path)
"--project", "./docket/server"

// Correct (absolute path)
"--project", "C:/Users/YourName/repos/docket/server"
```

**Restart completely:**
1. Right-click Claude tray icon
2. Click "Quit" (not just close window)
3. Reopen Claude Desktop

---

### Claude Desktop: Shows "docket" but status is "Error"

**Check Docket server is running:**
```powershell
# Should show server output
cd docket/server
uv run trustchain serve --host 127.0.0.1 --port 8000
```

**Check Claude Desktop logs:**

**Windows:**
```powershell
Get-Content "$env:APPDATA\Claude\logs\mcp.log" -Tail 50
```

**macOS/Linux:**
```bash
tail -f ~/Library/Application\ Support/Claude/logs/mcp.log
```

Look for errors like:
- `ModuleNotFoundError` → Run `uv sync` in `docket/server`
- `FileNotFoundError` → Path in config is wrong
- `Permission denied` → Check file permissions

---

### "evaluate_action" tool not available

**Verify MCP server exposes the tool:**
```powershell
cd docket/server
uv run trustchain-mcp --transport stdio
```

Then type (this is MCP stdio protocol):
```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

You should see `evaluate_action` in the response.

---

### Agent doesn't call `evaluate_action` automatically

**Try explicitly asking:**

> "Before you show me the code, please call evaluate_action to check it against security policies."

Some agents need to be prompted to use MCP tools. After the first time, they usually learn to do it automatically.

---

### Policy pack rules not loading

**Check the pack file exists:**
```powershell
ls .trustchain/packs/coding-safety.json
```

**Verify JSON is valid:**
```powershell
Get-Content .trustchain/packs/coding-safety.json | ConvertFrom-Json
```

**Check server logs:**
```powershell
# Server should show:
# INFO: Loaded policy pack: coding-safety (4 rules)
```

---

## Security Best Practices

### For Local Development

- **Keep server on loopback** (`127.0.0.1`)
- **Generate a per-session 64-hex HMAC key** (`python -c "import secrets; print(secrets.token_hex(32))"`)
- **No authentication needed** for localhost

### For Production / Team Use

- **Bind to private network** (not public internet)
- **Set real HMAC key** (`openssl rand -hex 32`)
- **Enable API token auth** (`TRUSTCHAIN_API_TOKEN`)
- **Use HTTPS** (reverse proxy with TLS)
- **Restrict access** (firewall, VPN, or IP allowlist)

**Never expose an unauthenticated Docket server to the public internet.**

---

## Agent Workflow Example

```mermaid
sequenceDiagram
    participant User
    participant Agent as AI Agent (Claude)
    participant MCP as Docket MCP Server
    participant Engine as Policy Engine

    User->>Agent: "Create a POST endpoint for user registration"
    Agent->>Agent: Generate initial code
    Agent->>MCP: evaluate_action(code)
    MCP->>Engine: Check against coding-safety.json
    Engine-->>MCP: 3 violations found
    MCP-->>Agent: approved=false, violations=[AUTH_REQUIRED, SQL_INJECTION, PASSWORD_PLAINTEXT]
    Agent->>Agent: Self-correct based on recommendations
    Agent->>MCP: evaluate_action(fixed_code)
    MCP->>Engine: Re-check
    Engine-->>MCP: 0 violations
    MCP-->>Agent: approved=true
    Agent-->>User: "Here's the safe code (checked against security policies)"
```

---

## Next Steps

- **[Run the demo](../examples/coding-agent-self-audit/)** — See the full workflow
- **[Customize policy packs](policy-packs.md)** — Add your own rules
- **[Developer guide](developer-guide.md)** — Passive tracing for debugging

---

## Support

**Still stuck?**
- Check [GitHub Issues](https://github.com/nishanthere10/trust-chain/issues)
- Read [Getting Started](getting-started.md) again
- Join [GitHub Discussions](https://github.com/nishanthere10/trust-chain/discussions)

---

**Ready to watch agents audit themselves? [Try the demo →](../examples/coding-agent-self-audit/)**
