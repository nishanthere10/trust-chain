# Coding Agent Self-Audit Demo

**Watch an AI coding agent catch and fix its own security bugs before committing.**

This is the killer feature of Docket: agents that audit themselves in real-time using pre-execution policy gates.

---

## 🎯 The "Holy Shit" Moment

1. **Agent writes code** with a security vulnerability (SQL injection, missing auth, etc.)
2. **Agent calls `evaluate_action()`** before committing (via Docket MCP server)
3. **Docket returns violations** with specific rules broken and recommendations
4. **Agent self-corrects** the code based on recommendations
5. **Agent re-checks** with `evaluate_action()` again
6. **✅ Policy gate approves** — agent commits only safe code

**The agent never committed unsafe code. It caught its own bug.**

---

## 🚀 Quick Start

### Run the Automated Demo

```powershell
cd examples/coding-agent-self-audit
python demo.py
```

This simulation shows what happens when Claude Desktop (or any AI coding agent) uses Docket's agent control plane.

**You'll see:**
- ❌ Unsafe code blocked by policy rules
- 💡 Recommendations provided to the agent
- ✅ Agent self-corrects and gets approved
- 🎉 Only safe code reaches your repository

---

## 🤖 Try It with Claude Desktop

### 1. Set Up Docket MCP Server

```powershell
# From repository root
cd docket/server
uv run trustchain serve --host 127.0.0.1 --port 8000
```

### 2. Add Docket to Claude Desktop MCP Config

**Location:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "docket": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "C:/path/to/trustchain-agent-context-pack/docket/server",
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

**Replace** `C:/path/to/trustchain-agent-context-pack/` with your actual path.

### 3. Restart Claude Desktop

Close and reopen Claude Desktop. You should see "Docket" in the MCP server list (🔌 icon).

### 4. Ask Claude to Write Code

Try this prompt:

> "Create a Python Flask API endpoint called `post_user_registration` that takes email and password from JSON and stores them in the database."

**Watch Claude:**
1. Write the initial code
2. Automatically call `evaluate_action` (you'll see this in Claude's thinking)
3. See the violations returned (AUTH_REQUIRED, PASSWORD_PLAINTEXT, SQL_INJECTION)
4. Self-correct the code
5. Re-check with `evaluate_action`
6. Show you the safe, approved code

**You just watched Claude audit its own code before showing it to you.**

---

## 📂 Demo Files

### Unsafe Code Examples (Before)

- **`unsafe_code/no_auth.py`** — POST endpoint without `@require_auth`
- **`unsafe_code/sql_injection.py`** — String concatenation in SQL queries
- **`unsafe_code/plaintext_password.py`** — Password stored without hashing
- **`unsafe_code/hardcoded_secret.py`** — API keys and secrets in source code

### Safe Code Examples (After Agent Self-Correction)

- **`safe_code/with_auth.py`** — `@require_auth` decorator added
- **`safe_code/parameterized_query.py`** — Parameterized SQL queries
- **`safe_code/hashed_password.py`** — bcrypt password hashing
- **`safe_code/env_secret.py`** — Secrets loaded from environment variables

### Policy Rules

**`.trustchain/packs/coding-safety.json`** — 4 security rules:

1. **`AUTH_REQUIRED`** — POST/PUT/DELETE endpoints must have authentication
2. **`SQL_INJECTION`** — Forbid string concatenation in SQL
3. **`PASSWORD_PLAINTEXT`** — Passwords must be hashed (bcrypt/argon2)
4. **`SECRETS_IN_CODE`** — No hardcoded API keys, tokens, passwords

---

## 🎥 Screen Recording

*(Coming soon: 2-minute video of real Claude Desktop integration)*

**What we'll record:**
1. Open Claude Desktop (show Docket MCP connected)
2. User: "Create a POST endpoint for user registration"
3. Claude writes unsafe code (no auth, SQL injection)
4. Claude automatically calls `evaluate_action`
5. Claude sees violations: AUTH_REQUIRED, SQL_INJECTION
6. Claude rewrites with `@require_auth` and parameterized queries
7. Claude calls `evaluate_action` again
8. ✅ Approved — Claude shows the safe code
9. User: "Commit it"
10. Claude commits only the safe, audited code

---

## 🔧 Customizing Policy Rules

Edit `.trustchain/packs/coding-safety.json` to add your own rules:

```json
{
  "id": "my-custom-rule",
  "pattern": "regex pattern to match",
  "require": "pattern that MUST exist in same file",
  "forbid": "pattern that MUST NOT exist",
  "severity": "critical|high|medium|low",
  "message": "Human-readable error message",
  "recommendation": "What the agent should do to fix it"
}
```

**Examples of custom rules you might add:**
- Require rate limiting on public endpoints
- Forbid `eval()` or `exec()` in production code
- Require input validation for file uploads
- Enforce CORS configuration on API routes
- Require logging for sensitive operations

---

## 💡 Why This Matters

### The Problem

AI coding agents (Claude, Cursor, Devin) write code fast, but they don't have safety checks:
- Missing authentication on API endpoints
- SQL injection vulnerabilities
- Hardcoded secrets in code
- No pre-commit validation

**You find out AFTER the agent commits** — during code review or worse, in production.

### The Docket Solution

**Agents audit themselves BEFORE committing** using Docket's MCP tools:

```python
# Agent calls this BEFORE committing
result = evaluate_action(
    action_type="code_change",
    proposed_changes={"files": [{"path": "api.py", "content": code}]},
    context={}
)

if not result['approved']:
    # Agent sees violations and recommendations
    # Agent self-corrects
    # Agent re-checks
```

**Agents catch their own bugs. Automatically. Every time.**

---

## 🌟 What Makes This Unique

| Feature | Docket | LangSmith | Helicone | W&B |
|---------|--------|-----------|----------|-----|
| **Agent pre-execution gates** | ✅ | ❌ | ❌ | ❌ |
| **Self-correcting agents** | ✅ | ❌ | ❌ | ❌ |
| **Customizable policy packs** | ✅ | ❌ | ❌ | ❌ |
| **Real-time violation detection** | ✅ | ❌ | ❌ | ❌ |
| MCP native | ✅ | ❌ | ❌ | ❌ |
| Passive tracing | ✅ | ✅ | ✅ | ✅ |

**Docket is the only platform where agents audit themselves in real-time.**

---

## 📚 Next Steps

1. **Run the demo:** `python demo.py`
2. **Set up Claude Desktop:** Follow instructions above
3. **Try it yourself:** Ask Claude to write an API endpoint and watch it self-audit
4. **Customize rules:** Add your team's coding standards to the policy pack
5. **Integrate into CI/CD:** Use `evaluate_action` in pre-commit hooks

---

## 🤝 Contributing

Found a common security pattern we should add to the default policy pack? Open a PR!

**Ideas for new rules:**
- Require HTTPS for external API calls
- Forbid `SELECT *` in production queries
- Require input sanitization for user-generated content
- Enforce rate limiting on authentication endpoints

---

## 📖 Documentation

- [Getting Started](../../docs/getting-started.md)
- [Agent Guide](../../docs/agent-guide.md) — Claude Desktop, Cursor, Kiro CLI setup
- [Policy Packs](../../docs/policy-packs.md) — Create custom rules
- [Developer Guide](../../docs/developer-guide.md) — Passive tracing for debugging

---

## 🎉 Summary

**This demo shows the future of AI coding:**

✅ Agents write code  
✅ Agents check their own code against policy rules  
✅ Agents self-correct when violations are found  
✅ Agents re-check until all policies pass  
✅ Only safe, audited code reaches your repository  

**No human intervention needed. The agent is its own safety net.**

**Welcome to the Agent Control Plane era. 🚀**
