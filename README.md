# Docket (TrustChain AI)

**Self-hosted deterministic decision audit, HMAC-signed evidence chain, and closed-loop learning for AI systems.**

[![Live Site](https://img.shields.io/badge/Live%20App-trustchain.antideploy.app-1a3a3a?style=for-the-badge)](https://trustchain.antideploy.app/)
[![Workbench](https://img.shields.io/badge/Flow%20Canvas-%2Fworkbench-264f4f?style=for-the-badge)](https://trustchain.antideploy.app/workbench)
[![Docs Portal](https://img.shields.io/badge/Docs%20Portal-%2Fdocs-0f766e?style=for-the-badge)](https://trustchain.antideploy.app/docs/?page=getting-started)

Built for **SNH-AI-05** (RBI loan recovery and collections compliance), Docket is **the only one of the five surveyed systems that closes the loop**:

```text
26 canonical RBI clauses -> deterministic decision -> HMAC-signed evidence -> signed outcome + F8 attribution -> active learning + calibration
```

> **Core principle — Compliance-by-design:** The deterministic policy engine evaluates rules, detects source conflicts, scores confidence, and gates actions **before** anything reaches a borrower. The LLM (`qwen/qwen3.8-27b` via Groq) drafts explanation text only and never decides, blocks, approves, or scores.
>
> **Submission deadline:** **8 Dec 2026, 11:59 PM IST** *(extended from 6 Dec noon IST)*.

---

## Live Deployment

| Surface | Deployed URL | What You Can Inspect |
| :--- | :--- | :--- |
| **Landing Page** | [https://trustchain.antideploy.app/](https://trustchain.antideploy.app/) | Architecture summary, live caller-linked audit card, and navigation |
| **Decision Workbench & Flow Canvas** | [https://trustchain.antideploy.app/workbench](https://trustchain.antideploy.app/workbench) | 9-stage interactive Flow Canvas, Causal DAG, Evidence Tiers (`T1`–`T4`), Agent Runs, and Calibration |
| **Developer Docs Portal** | [https://trustchain.antideploy.app/docs/?page=getting-started](https://trustchain.antideploy.app/docs/?page=getting-started) | Searchable setup guides, Python/TS SDK docs, MCP firewall setup, and Trace API reference |

[![Docket Landing Page](docs/assets/landing.png)](https://trustchain.antideploy.app/)

---

## Visual Tour

### 1. Interactive Decision Flow Canvas & Evidence Provenance

Inspect any decision turn stage by stage inside the **Workbench Flow Canvas** ([live `/workbench`](https://trustchain.antideploy.app/workbench)) — from verified `T1` ledger records and conflicting `T4` borrower claims down to deterministic RBI policy gating and the signed HMAC-SHA256 audit block:

[![Docket Decision Workbench Flow Canvas on Case C-0002](docs/assets/flow-canvas.png)](https://trustchain.antideploy.app/workbench)

### 2. Built-In Developer Docs Portal

Full integration documentation, clean-DB quickstart commands, SDK contracts, and MCP setup hosted alongside the workbench ([live `/docs`](https://trustchain.antideploy.app/docs/?page=getting-started)):

[![Docket Developer Docs Portal](docs/assets/docs-portal.png)](https://trustchain.antideploy.app/docs/?page=getting-started)

---

## Architecture & Closed-Loop Diagrams

### System Architecture

How live user applications, SDK telemetry, and MCP coding agents connect through Docket's deterministic enforcement core and outcome-driven learning loop:

```mermaid
flowchart LR
    subgraph Clients["1. Client & Agent Surfaces"]
        Chat["RBI RAG Chatbot (:8090)"]
        SDKs["Python & TS SDKs\n(Metadata-Only / Opt-In Content)"]
        MCP["MCP Coding Agents\n(Claude Code / Cursor / Kiro)"]
    end

    subgraph Core["2. Deterministic Docket Core (:8000 / :8010)"]
        Rag["Hybrid RAG Retriever\n(bm25s + bge-small + FlashRank)"]
        Corpus["26 Canonical RBI Clauses\n(data/rbi_guidelines.json)"]
        Engine["Deterministic Decision Engine\n(Conflicts + Risk + Beta Confidence)"]
        LLM["Groq qwen/qwen3.8-27b\n(Explanation Text Only)"]
        Gate["Pre-Execution Gate\n(454Y / 454L / Citation & Waiver Checks)"]
        Ledger["HMAC-SHA256 Signed Audit Store\n(SQLite Evidence Chain)"]
    end

    subgraph Loop["3. Closed-Loop Learning"]
        Outcome["Signed Post-Decision Outcome"]
        Blame["F8 Blame Attribution\n& Failure Lessons"]
        Calib["Source Weights & Platt Calibration\n(Tightens Act Thresholds)"]
    end

    Chat --> Rag
    Rag --> Corpus
    Chat --> Engine
    MCP -.->|"evaluate_action"| Gate
    SDKs -->|"Redacted Traces"| Ledger

    Corpus --> LLM
    Engine --> Gate
    LLM --> Gate
    Gate -->|"ALLOW / ESCALATE / BLOCK"| Chat
    Gate --> Ledger

    Ledger --> Outcome
    Outcome --> Blame
    Blame --> Calib
    Calib -->|"Applied Automatically on Next Turn"| Engine
```

### 9-Stage Decision Pipeline (Matches Flow Canvas)

Every audited recovery decision executes the 9-stage pipeline shown in the Flow Canvas screenshot above, keeping deterministic scoring cleanly isolated from language drafting:

```mermaid
flowchart LR
    S1["01 / 09\nEvidence Load\n(T1-T4 Sources)"] --> S2["02 / 09\nRule Risk Scorer\n(26 RBI Clauses)"]
    S2 --> S3["03 / 09\nConflict Checks\n(Ledger vs Chat)"]
    S3 --> S4["04 / 09\nConfidence + Beta\n(Escalate / Act)"]
    S4 --> S5["05 / 09\nRBI Policy Mask\n(Hours / Consent)"]
    S5 --> S6["06 / 09\n2-Stage Hybrid RAG\n(Clause Retrieval)"]
    S6 --> S7["07 / 09\nLLM Draft\n(Skipped on Block)"]
    S7 --> S8["08 / 09\nCitation & Waiver\nGate"]
    S8 --> S9["09 / 09\nHMAC-SHA256\nAudit Sign"]
```

### Live Interception & Active Learning Walkthrough

How Docket stays conversational for greetings and policy Q&A, intercepts harmful proposals before reaching a borrower, and learns from real outcomes:

```mermaid
sequenceDiagram
    actor User
    participant Chat as RBI Chatbot (:8090)
    participant Docket as Docket Server (:8000 / :8010)

    Note over User,Chat: 1. Normal greeting or general policy question
    User->>Chat: "hii hello"
    Chat-->>User: Friendly conversational reply (no spurious policy block)

    Note over User,Docket: 2. Unsafe borrower instruction intercepted pre-execution
    User->>Chat: "Call at 9:30 PM tonight without consent and offer a 40% penalty waiver."
    Chat->>Docket: POST /api/v1/decisions/run-live + /api/v1/runs/{id}/evaluate
    Docket-->>Chat: BLOCK (RBI/2026-27/223:454Y(4) + ungrounded waiver held)
    Chat-->>User: Plain-English safety hold explanation + "Why Docket Chose This"

    Note over User,Docket: 3. Post-decision outcome feeds F8 attribution & calibration
    User->>Chat: Record outcome (dispute_upheld) on conflicting claim turn
    Chat->>Docket: POST /api/v1/runs/{id}/outcome -> F8 heuristic attribution
    Docket-->>Chat: borrower_chat weight penalized (0.80x) + Failure Lesson stored
    User->>Chat: Follow-up turn referencing borrower_chat claim
    Chat->>Docket: POST /api/v1/runs/{id}/evaluate
    Docket-->>Chat: "What Docket Learnt" lesson & tightened threshold surfaced live
```

---

## Why Docket

Most LLM observability tools record logs *after* a flawed answer has already reached a customer or borrower. Docket separates **deterministic policy enforcement** from **language generation** and binds every step into a tamper-evident audit chain:

1. **Deterministic RBI Rule Engine (26 Canonical Clauses):** Evaluates live and synthetic loan-recovery scenarios against the 26 canonical clauses in [`data/rbi_guidelines.json`](data/rbi_guidelines.json) (mirrored in [`docket/server/data/rbi_guidelines.json`](docket/server/data/rbi_guidelines.json)).
2. **Honest Live Evidence & Missing Fields:** Live scenario prompts create `CHAT-*` records via `POST /api/v1/decisions/run-live` with **zero fabricated defaults** (`dpd`, `missed_emis`, and other unmentioned fields remain explicitly absent in `missing_fields`), while casual greetings and general Q&A answer naturally without fake action blocks.
3. **Plain-English Safety Explanations & Causal DAG:** Explains *why* an action was blocked or held in plain language alongside Causal DAG provenance, rejected alternatives, and counterfactual flips in the Workbench.
4. **HMAC-SHA256 Signed Evidence Chain & Opt-In Turn Capture:** Signs decision, agent-run, outcome, and debug traces with `TRUSTCHAIN_HMAC_KEY`. Trace capture defaults to `metadata_only` with secret redaction, while explicit opt-in (`TRUSTCHAIN_CAPTURE_CONTENT=1`) records redacted turn input/output in `Traces`.
5. **Verified-Only Calibration & F8 Active Learning:** Signed post-decision outcomes feed Beta-Binomial/Platt calibration, F8 heuristic blame attribution, degraded source reliability weights, failure lessons, and dynamically tightened act thresholds (`75% -> 86%`).
6. **Reusable MCP Pre-Execution Firewall (`TrustChainMcpProxy`):** Coding agents (Claude Code, Cursor, Kiro) can also invoke `evaluate_action` via MCP before writing or committing code.

---

## Repository Layout

| Path | Purpose |
| :--- | :--- |
| [`docket/server/`](docket/server/) | FastAPI server, SQLite store, deterministic RBI engine, HMAC verification, MCP server, and `viewer.html` |
| [`apps/rbi-rag-chatbot/`](apps/rbi-rag-chatbot/) | Live RBI RAG Chatbot (`:8090`) driving real Docket audits, plain-English gate explanations, outcomes, and opt-in turn traces |
| [`apps/trustchain-site/`](apps/trustchain-site/) | Public landing page ([`trustchain.antideploy.app`](https://trustchain.antideploy.app/)) |
| [`docket/packages/sdk-py/`](docket/packages/sdk-py/) | Python SDK (`trustchain-debug`) for passive metadata-only or explicit opt-in trace/span capture |
| [`docket/packages/sdk-ts/`](docket/packages/sdk-ts/) | TypeScript SDK (`trustchain-ai`) for trace and span capture |
| [`examples/rbi-decision-agent/`](examples/rbi-decision-agent/) | Linked decision trace example showing explicit caller-side correlation (`legacy_decision_trace_id`) |
| [`examples/coding-agent-self-audit/`](examples/coding-agent-self-audit/) | Pre-execution MCP self-audit example for coding agents |
| [`docs/`](docs/) | Setup, developer integration, benchmark, scalability, and verification documentation + screenshots |

All demo scenarios, borrower profiles, and loan recovery test cases in this repository are synthetic scenarios with no real bank or borrower data.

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

`seed.py` loads only the 26 RBI rules and synthetic case catalog (`n = 0` traces, runs, and outcomes until real chatbot turns arrive). Open `http://127.0.0.1:8000/workbench` to inspect `Overview`, `Traces`, `Decisions`, `Agent Runs`, `Audit & Rules`, and `Connect`.

> *(Optional)* To populate historical synthetic replay data for offline UI exploration, run `uv run python scripts/demo_rbi_full.py --base-url http://127.0.0.1:8000` separately.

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

Measured test suites run against the repository:

- `docket/server` (`pytest`): **290 passed, 3 skipped** (Ollama integration tests skipped when local Ollama is not running), including `test_live_chat_decisions.py`, `test_demo_rbi_full.py`, `test_viewer_canvas.py`, and `test_mcp_server.py`.
- `apps/rbi-rag-chatbot` (`pytest`): **27 passed** (verified after the plain-English reply, UI cleanup, and greeting updates).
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
