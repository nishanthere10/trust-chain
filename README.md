# Docket — The Agent Control Plane

**The first platform where coding agents audit their own work before committing.**

![Demo](examples/coding-agent-self-audit/recording/demo.gif)
*(Demo recording coming soon)*

---

## ✓ Validated on Real Code

**Scanned 10 open-source repositories** (Flask, Bottle, CherryPy, web.py, and 6 others):
- **14 security issues found** in production code
- 11 high-severity (dangerous eval(), hardcoded secrets)
- 3 medium-severity (security misconfigurations)

[See detailed scan results →](SCAN_RESULTS.md)

**Docket works on real code, not just toy examples.**

---

## 🎯 The Problem

AI coding agents (Claude Desktop, Cursor, Devin) write code without safety checks:

- ❌ Missing authentication on POST endpoints
- ❌ SQL injection vulnerabilities  
- ❌ Hardcoded secrets in code
- ❌ No pre-commit validation

**You find out AFTER the agent commits** — during code review or worse, in production.

---

## ✅ The Solution

**Docket provides 14 production MCP tools that agents call BEFORE committing:**

```python
# Agent writes code
code = "def post_users(): db.execute(f'INSERT...')"

# Agent calls Docket
result = evaluate_action(code)
# → ❌ SQL injection detected

# Agent self-corrects
code = "def post_users(): db.execute('INSERT...', params)"
result = evaluate_action(code)
# → ✅ Approved
```

**Agents catch their own bugs. Automatically.**

---

## 🚀 30-Second Setup

```powershell
# 1. Install
cd docket/server
uv sync

# 2. Start server
uv run trustchain serve --host 127.0.0.1 --port 8000

# 3. Add to Claude Desktop MCP config
# See docs/agent-guide.md

# 4. Watch Claude self-audit before committing
# Try: "Create a POST endpoint for user registration"
```

**[Full setup guide →](docs/getting-started.md)**

---

## 🎥 Watch It Work

```powershell
# Run the automated demo
cd examples/coding-agent-self-audit
python demo.py
```

**What you'll see:**
1. ❌ Agent writes unsafe code (Safety Score: 20% 🔴)
2. 🔍 Agent calls `evaluate_action()` — Attempt #1
3. 💡 Docket returns violations + smart recommendations with code snippets
4. 🔧 Agent self-corrects the code
5. 🔁 Agent re-checks — Attempt #2
6. ✅ Approved! (Safety Score: 100% ✅) → safe code committed

**NEW:** See iteration tracking, safety scoring, and violation heat maps in action!

**[Full demo guide →](examples/coding-agent-self-audit/)**

---

## 🌟 Why Docket?

| Feature | Docket | LangSmith | Helicone | W&B |
|---------|--------|-----------|----------|-----|
| **Agent pre-execution gates** | ✅ | ❌ | ❌ | ❌ |
| **Self-correcting loop tracking** | ✅ | ❌ | ❌ | ❌ |
| **Safety scoring (0-100%)** | ✅ | ❌ | ❌ | ❌ |
| **Violation heat maps** | ✅ | ❌ | ❌ | ❌ |
| **Smart recommendations with code** | ✅ | ❌ | ❌ | ❌ |
| **Customizable policy packs** | ✅ | ❌ | ❌ | ❌ |
| **MCP native** | ✅ | ❌ | ❌ | ❌ |
| Passive tracing | ✅ | ✅ | ✅ | ✅ |
| HMAC integrity | ✅ | ❌ | ❌ | ❌ |
| Self-hosted | ✅ | Cloud | Cloud | Cloud |

**Docket is the only platform where agents audit themselves in real-time with measurable safety improvement.**

---

## 💡 How It Works

### For Coding Agents

**1. Connect via MCP**  
Add Docket to Claude Desktop, Cursor, or Kiro CLI config

**2. Agent writes code**  
Normal workflow — the agent generates code as usual

**3. Agent checks with Docket**  
Before committing, agent calls `evaluate_action()` via MCP

**4. Policy gate responds**  
- ✅ **Approved:** Agent proceeds with commit
- ❌ **Blocked:** Agent sees violations + recommendations

**5. Agent self-corrects**  
Agent fixes the code and re-checks until approved

**6. Only safe code commits**  
Agent commits only after policy gate approval

### Policy Packs

Customize what agents check for:

```json
{
  "id": "coding-safety",
  "rules": [
    {
      "id": "AUTH_REQUIRED",
      "pattern": "def\\s+(post|put|delete)_[a-z_]+\\s*\\(",
      "require": "@require_auth|@login_required",
      "severity": "critical",
      "message": "POST/PUT/DELETE endpoints must have authentication",
      "recommendation": "Add @require_auth decorator"
    },
    {
      "id": "SQL_INJECTION",
      "pattern": "execute\\((f['\"]|.*%s|.*\\+\\s*['\"])",
      "severity": "critical",
      "message": "SQL injection vulnerability detected",
      "recommendation": "Use parameterized queries: execute(query, params)"
    }
  ]
}
```

**[Create custom rules →](docs/policy-packs.md)**

---

## 📚 Documentation

### For Agent Users
- **[Getting Started](docs/getting-started.md)** — 5-minute quickstart
- **[Agent Guide](docs/agent-guide.md)** — Claude Desktop, Cursor, Kiro CLI setup
- **[Policy Packs](docs/policy-packs.md)** — Create custom rules
- **[Demo](examples/coding-agent-self-audit/)** — Watch an agent catch its own bugs

### For Developers (Passive Tracing)
- **[Developer Guide](docs/developer-guide.md)** — Instrument RAG/LLM pipelines
- **[Python SDK](docket/packages/sdk-py/)** — Trace existing Python apps
- **[TypeScript SDK](docket/packages/sdk-ts/)** — Trace existing TypeScript apps
- **[API Reference](docs/api-design.md)** — REST API for traces

---

## 🔧 14 Production MCP Tools

### Agent Control Plane (6 tools)
1. **evaluate_action** — Pre-execution policy gate (SQL injection, secrets, auth)
2. **read_trace** — Bottleneck detection from completed traces
3. **explain_decision** — Rationale for library/tool/approach choices
4. **check_dependencies** — Scan for CVEs and outdated packages
5. **estimate_risk** — Deployment risk scoring (0-10 scale)
6. **detect_anti_patterns** — Code smell and design flaw detection

### TrustChain Domain (8 tools)
7. **start_run** — Begin agent run tracing
8. **commit_agent_step** — Log decision with HMAC signature
9. **evaluate_step_action** — Run pre-execution gate
10. **record_step_evidence** — Attach reasoning artifacts
11. **record_run_outcome** — Log final result
12. **get_run_trace** — Retrieve full decision chain
13. **verify_agent_chain** — Verify HMAC integrity
14. **explain_run** — Generate natural language explanation

**[Test MCP tools →](test-mcp-direct.py)**

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Coding Agent (Claude / Cursor / Devin / Kiro)         │
│  ┌────────────────────────────────────────────┐        │
│  │  1. Write code                              │        │
│  │  2. Call evaluate_action() via MCP         │        │
│  │  3. See violations + recommendations        │        │
│  │  4. Self-correct                            │        │
│  │  5. Re-check until approved                 │        │
│  │  6. Commit only safe code                   │        │
│  └────────────────────────────────────────────┘        │
└───────────────────┬─────────────────────────────────────┘
                    │ MCP (stdio transport)
                    ▼
┌─────────────────────────────────────────────────────────┐
│  Docket Agent Control Plane                             │
│  ┌────────────────────────────────────────────┐        │
│  │  MCP Server                                 │        │
│  │  ├─ evaluate_action()                       │        │
│  │  ├─ read_trace()                            │        │
│  │  └─ explain_decision()                      │        │
│  └────────────────────────────────────────────┘        │
│  ┌────────────────────────────────────────────┐        │
│  │  Policy Engine                              │        │
│  │  ├─ Load rule packs                         │        │
│  │  ├─ Pattern matching (AUTH, SQL, secrets)   │        │
│  │  ├─ Generate recommendations                │        │
│  │  └─ Approve / Block decision                │        │
│  └────────────────────────────────────────────┘        │
│  ┌────────────────────────────────────────────┐        │
│  │  Trace Debugger (Web UI)                    │        │
│  │  ├─ Inspect agent runs                      │        │
│  │  ├─ View policy violations                  │        │
│  │  └─ Verify HMAC integrity                   │        │
│  └────────────────────────────────────────────┘        │
└─────────────────────────────────────────────────────────┘
```

**Secondary Feature: Passive Tracing**  
Docket also provides SDKs to instrument existing RAG/LLM applications for debugging and trace verification. See [Developer Guide](docs/developer-guide.md).

---

## 🧪 Test Application

**`test-applications/rbi-compliance-chatbot/`** — Laboratory for testing Docket's tracing features. Not part of the core product. See [test app README](test-applications/rbi-compliance-chatbot/README.md).

---

## 🔐 Security & Privacy

- **Self-hosted by default** — Your code never leaves your infrastructure
- **HMAC-SHA256 integrity** — Detect tampering of stored traces
- **Configurable redaction** — PII and sensitive data filtered before persistence
- **No automatic instrumentation** — Explicit spans only, no monkey-patching

---

## 📊 Policy Rules (Built-in)

| Rule | Detects | Severity |
|------|---------|----------|
| `AUTH_REQUIRED` | POST/PUT/DELETE endpoints without auth decorators | Critical |
| `SQL_INJECTION` | String concatenation in SQL queries | Critical |
| `PASSWORD_PLAINTEXT` | Passwords stored without hashing | Critical |
| `SECRETS_IN_CODE` | Hardcoded API keys, tokens, passwords | Critical |

**[Add custom rules →](docs/policy-packs.md)**

---

## 🎉 What Makes This Unique

**Agent Control Plane** (Primary):
- ✅ **Pre-execution policy gates** — Agents check BEFORE committing
- ✅ **Self-correcting loop tracking** — Monitors iteration count (Attempt #1, #2, ...)
- ✅ **Safety scoring** — Measurable 0-100% score with A+ to F grades
- ✅ **Violation heat maps** — Color-coded severity (🔴 critical, 🟠 high, 🟡 medium)
- ✅ **Smart recommendations** — Context-aware fixes with actual code snippets
- ✅ **MCP native** — Works with Claude Desktop, Cursor, Kiro

**Passive Tracing** (Secondary):
- ✅ Debug RAG/LLM pipelines
- ✅ HMAC integrity verification
- ✅ Read-only trace replay
- ✅ Python & TypeScript SDKs

---

## 🚦 Roadmap

- [x] **Phase 1:** Core MCP tools (`evaluate_action`, `read_trace`)
- [x] **Phase 2:** Policy packs (AUTH, SQL, secrets, passwords)
- [x] **Phase 3:** Automated demo
- [x] **Phase 4:** Agent guide documentation
- [ ] **Phase 5:** Multi-language policy packs (JavaScript, Java, Go)
- [ ] **Phase 6:** Cloud-hosted option
- [ ] **Phase 7:** Team collaboration features
- [ ] **Phase 8:** VS Code extension

---

## 🤝 Contributing

Found a common security pattern we should add to the default policy pack? Open a PR!

**Ideas for new rules:**
- Require HTTPS for external API calls
- Forbid `SELECT *` in production queries
- Require input sanitization for user-generated content
- Enforce rate limiting on authentication endpoints

---

## 📄 License

MIT — See [LICENSE](LICENSE)

---

## 🙏 Acknowledgments

- **TrustChain protocol** — HMAC-SHA256 integrity verification
- **Model Context Protocol (MCP)** — Agent-to-tool communication standard
- **FastAPI** — High-performance Python web framework
- **Claude Desktop** — First-class MCP support

---

## 🔗 Links

- **[Documentation](docs/README.md)** — Full docs index
- **[Demo](examples/coding-agent-self-audit/)** — Watch an agent self-audit
- **[GitHub](https://github.com/nishanthere10/trust-chain)** — Source code
- **[Issues](https://github.com/nishanthere10/trust-chain/issues)** — Report bugs or request features

---

## 💬 Support

- **Questions?** Open a [GitHub Discussion](https://github.com/nishanthere10/trust-chain/discussions)
- **Bugs?** File an [issue](https://github.com/nishanthere10/trust-chain/issues)
- **Security?** Email security@docket.dev (coming soon)

---

**Welcome to the Agent Control Plane era. 🚀**

Agents that audit themselves. No human intervention needed. The agent is its own safety net.
