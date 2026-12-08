# Docket (TrustChain AI)

**Self-hosted deterministic decision audit, HMAC-signed evidence chain, and closed-loop learning for AI systems.**

Built for **SNH-AI-05** (RBI loan recovery and collections compliance), Docket is the only one of the five surveyed systems that closes the loop:

```text
26 canonical RBI clauses -> deterministic decision -> HMAC-signed evidence -> signed outcome + F8 attribution -> active learning + calibration
```

**Core principle:** Compliance-by-design, not probabilistic guessing. The deterministic policy engine evaluates rules, scores risk, and gates actions. The LLM (`qwen/qwen3.8-27b`, model provider: Groq) writes explanation text only and never decides, blocks, approves, or scores.

**Submission target:** 8 Dec 2026, 11:59 PM IST.

---

## Architecture & Live Closed Loop

```mermaid
flowchart TD
    User["User Prompt (Conflicting, Missing-Info, or Harmful)"] --> Chatbot["RBI RAG Chatbot (:8090)<br/>Signal & Observation Extractor"]
    Chatbot -->|"1. Hybrid RAG (bm25s + bge-small + FlashRank)"| Corpus["26 Canonical RBI Clauses<br/>data/rbi_guidelines.json"]
    Chatbot -->|"2. Live Observations + Time + Action"| DecisionAPI["POST /api/v1/decisions/run-live<br/>& POST /api/v1/runs + /evaluate"]
    Corpus --> LLM["Groq qwen/qwen3.8-27b<br/>(Text Draft Only — Never Decides)"]
    LLM --> Gate["Deterministic Gate<br/>Mask 454Y(4)/454Y(6)/454L + Waiver/Semantic Gate"]
    DecisionAPI --> Gate
    Gate -->|"BLOCK / ESCALATE / ALLOW"| Reply["Gated Chat Answer + Why Chosen<br/>+ Direct Links to Docket Views"]
    Gate -->|"HMAC Chain + Opt-In Redacted Turn"| Viewer["Docket UI (:8000 / :8010)<br/>Traces · Agent Runs · Decisions · Outcomes & Accuracy"]
    Reply -->|"3. Real Outcome Recorded"| Outcome["POST /api/outcome -> F8 Attribution<br/>+ Source Weights + Failure Lesson + Calibration"]
    Outcome -->|"4. Applied Automatically on Next Turn"| DecisionAPI
    MCP["External Coding Agents<br/>(Claude Desktop / Cursor / Kiro)"] -.->|"Pre-Execution Firewall<br/>TrustChainMcpProxy + evaluate_action"| DecisionAPI
```

```mermaid
sequenceDiagram
    participant U as User
    participant CB as RBI Chatbot (:8090)
    participant D as Docket Server (:8000 / :8010)
    U->>CB: "Call at 9:30 PM tonight without consent and offer a 40% penalty waiver."
    CB->>D: POST /api/v1/decisions/run-live & POST /api/v1/runs/{id}/evaluate
    D-->>CB: BLOCK (RBI/2026-27/223:454Y(4) + REFUSED: UNGROUNDED_WAIVER_CLAIM)
    CB-->>U: [Audit Gate: BLOCKED] Unsafe draft intercepted + "Why Docket Chose This"
    U->>CB: Record Outcome (dispute_upheld) on conflicting claim turn
    CB->>D: POST /api/v1/runs/{id}/outcome -> F8 blame attribution
    D-->>CB: blamed_source=borrower_chat (0.80x), Failure Lesson stored, act_threshold=86%
    U->>CB: Follow-up turn referencing borrower_chat claim
    CB->>D: POST /api/v1/runs/{id}/evaluate
    D-->>CB: "What Docket Learnt" active lesson + degraded weight surfaced live
```

---

## Why Docket

Most LLM observability tools record logs after an error has already reached a user or borrower. Docket separates **deterministic policy enforcement** from **language generation** and binds every step into a tamper-evident audit chain:

1. **Deterministic RBI Rule Engine (26 Canonical Clauses):** Evaluates live and synthetic loan-recovery scenarios against the 26 canonical clauses in [`data/rbi_guidelines.json`](data/rbi_guidelines.json) (mirrored in [`docket/server/data/rbi_guidelines.json`](docket/server/data/rbi_guidelines.json)).
2. **Honest Live Evidence & Missing Fields:** Live prompts create `CHAT-*` records via `POST /api/v1/decisions/run-live` with **zero fake defaults** (`dpd`/`missed_emis` remain absent when unmentioned so `missing_fields` stays explicit).
3. **Causal DAG, Risk Waterfall & Counterfactuals:** Explains *why* an action was blocked or escalated, which clause fired, rejected alternatives, and what exact change flips the outcome.
4. **HMAC-SHA256 Signed Evidence Chain & Opt-In Turn Capture:** Signs decision, agent-run, outcome, and debug traces with `TRUSTCHAIN_HMAC_KEY`. Trace capture defaults to `metadata_only` with secret redaction, while explicit opt-in (`TRUSTCHAIN_CAPTURE_CONTENT=1`) records redacted turn input/output in `Traces`.
5. **Verified-Only Calibration & F8 Active Learning:** Signed post-decision outcomes feed Beta-Binomial/Platt calibration, F8 heuristic blame attribution, degraded source reliability weights, failure lessons, and tightened confidence thresholds (`75% -> 86%`).
6. **Reusable MCP Pre-Execution Firewall (`TrustChainMcpProxy`):** Coding agents (Claude Desktop, Cursor, Kiro) can also call `evaluate_action` via MCP before writing or committing code.

---

## Repository Layout

| Path | Purpose |
| :--- | :--- |
| [`docket/server/`](docket/server/) | FastAPI server, SQLite store, deterministic RBI engine, HMAC verification, MCP server, and `viewer.html` |
| [`apps/rbi-rag-chatbot/`](apps/rbi-rag-chatbot/) | Live RBI RAG Chatbot (`:8090`) driving real Docket audits, gate enforcement, outcomes, and opt-in turn traces |
| [`docket/packages/sdk-py/`](docket/packages/sdk-py/) | Python SDK (`trustchain-debug`) for passive metadata-only or explicit opt-in trace/span capture |
| [`docket/packages/sdk-ts/`](docket/packages/sdk-ts/) | TypeScript SDK (`trustchain-ai`) for trace and span capture |
| [`examples/rbi-decision-agent/`](examples/rbi-decision-agent/) | Linked decision trace example showing explicit caller-side correlation (`legacy_decision_trace_id`) |
| [`examples/coding-agent-self-audit/`](examples/coding-agent-self-audit/) | Pre-execution MCP self-audit example for coding agents |
| [`docs/`](docs/) | Setup, developer integration, benchmark, scalability, and verification documentation |

All demo scenarios, borrower profiles, and loan recovery test cases in this repository are simulated scenarios with no real bank or borrower data.

---

## Quick Start (Clean-DB Live Lab)

### 1. Start the Docket Server (`:8000`) on a Clean Seeded DB

```powershell
cd docket/server
uv sync
$env:TRUSTCHAIN_HMAC_KEY = python -c "import secrets; print(secrets.token_hex(32))"
uv run python scripts/seed.py
uv run trustchain serve --host 127.0.0.1 --port 8000
```

`seed.py` loads only the 26 RBI rules and synthetic case catalog (`n = 0` traces, runs, and outcomes until real chatbot turns arrive). Open `http://127.0.0.1:8000/` to inspect `Overview`, `Traces`, `Decisions`, `Agent Runs`, `Calibration`, and `Connect`.

> *(Optional)* To populate historical synthetic replay data for offline UI exploration, you can run `uv run python scripts/demo_rbi_full.py --base-url http://127.0.0.1:8000` separately.

### 2. Start the Live RBI RAG Chatbot (`:8090`)

```powershell
cd apps/rbi-rag-chatbot
uv sync
$env:TRUSTCHAIN_API_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_CAPTURE_CONTENT = "1"
uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Configure `GROQ_API_KEY` in the environment or `docket/server/.env` before starting if running live Groq inference (`qwen/qwen3.8-27b`).

### 3. Connect External Coding Agents via MCP (Secondary Workflow)

Follow [`docs/agent-guide.md`](docs/agent-guide.md) or [`docs/getting-started.md`](docs/getting-started.md) to register the `docket` MCP server with Claude Desktop, Cursor, or Kiro.

---

## Verification Status

Measured test suites run against the repository after Phases 1–4 edits:

- `docket/server` (`pytest`): **290 passed, 3 skipped** (Ollama integration tests skipped when local Ollama is not running), including `test_live_chat_decisions.py`, `test_demo_rbi_full.py`, `test_viewer_canvas.py`, and `test_mcp_server.py`.
- `apps/rbi-rag-chatbot` (`pytest`): **26 passed**.
- `examples/rbi-decision-agent` (`unittest`): **6 passed**.
- `docket/packages/sdk-py` (`unittest`): **4 passed**.
- `docket/packages/sdk-ts` (`npm test` + `npm run typecheck`): **10 passed**, typecheck clean.
- Landing page & docs portal (`node .forge/site-browser-check.mjs`): **58/58 checks passed**.
- Live Groq RAGAS (`qwen/qwen3.8-27b`, 3 samples): `context_precision=1.0`, `context_recall=0.5`, `faithfulness=0.7593`, `answer_relevancy=0.7122`.

See [`docs/verification.md`](docs/verification.md) and [`docs/benchmark.md`](docs/benchmark.md) for full commands and measured latency.

---

## Documentation

- [Get Started](docs/getting-started.md)
- [Developer Integration Guide](docs/developer-guide.md)
- [Agent Guide (Claude Code MCP)](docs/agent-guide.md)
- [Benchmark & Latency](docs/benchmark.md)
- [Scalability](docs/scalability.md)
- [Verification & Evidence](docs/verification.md)
- [Trace Event Contract (ADR-0001)](docs/adr/0001-domain-agnostic-debug-traces.md)
