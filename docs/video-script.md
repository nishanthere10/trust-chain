# TrustChain AI — Video Presentation & Recording Script

**Target length:** 4:15 (strictly under 5 minutes) · **Resolution:** `1536×702` (or 1080p browser capture) · **Submission target:** 6 Dec 2026, noon IST.

---

## Pre-Recording Checklist (Do Before Pressing Record)

1. Start the TrustChain server with a clean seeded database on port `8010`:
   ```powershell
   cd trustchain/server
   uv run trustchain serve --host 127.0.0.1 --port 8010 --db ./data/trustchain-live.db --seed-demo
   ```
2. Start the Sample RAG App on port `8090` pointing at TrustChain:
   ```powershell
   cd apps/rbi-rag-chatbot
   $env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8010"
   uv run uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
   ```
3. Open two browser tabs ready for recording:
   - **Tab 1:** `http://127.0.0.1:8010/site/` (Landing page)
   - **Tab 2:** `http://127.0.0.1:8090/` (Sample RAG App)
4. Keep `.env`, API tokens, and HMAC keys off-screen.

---

## Shot-by-Shot Recording Guide (Exact Clicks + What to Say)

### Scene 1 (0:00 – 0:30) · Landing Page & Value Proposition
- **Route:** `http://127.0.0.1:8010/site/`
- **Exact Actions:**
  1. Show the hero section (`See the work behind your AI app.`).
  2. Hover over the 4 steps inside `.trace-preview` (`Evidence and provenance` → `Saved decision` → `Synthetic outcome` → `Calibration verified`) to show the live inspector panel updating.
  3. Scroll briefly past the trust strip, then click **`Open Workbench`** (primary teal button in `.hero-actions`), which navigates to `http://127.0.0.1:8010/`.
- **What to Say:**
  > “Hi, I'm presenting **TrustChain** for SNH-AI-05. When an AI app retrieves documents, calls a model, or triggers tools, developers usually only see the final output—not the exact path or whether the stored audit trail was tampered with. TrustChain is a lightweight, self-hosted tracing and verification layer for TypeScript and Python apps. Your app keeps full control; TrustChain passively records the steps you wrap, metadata-only by default.”

---

### Scene 2 (0:30 – 1:25) · Live Sample RAG App -> Passive SDK Capture
- **Route:** Switch to **Tab 2** (`http://127.0.0.1:8090/`)
- **Exact Actions:**
  1. Point briefly to the 3-step subtitle (`1. Ask a question -> 2. App retrieves & answers -> 3. Open the captured span trace in TrustChain`).
  2. Click the first suggestion button: **`When may a recovery agent contact someone?`** (inside `.suggestions`).
  3. Wait for the answer and **Retrieved passages** to appear.
  4. Point to the **Pipeline this turn** telemetry on the right, then click the teal **`Open trace in TrustChain (...)`** button inside `#trace-status`.
- **What to Say:**
  > “Here is a real local RAG app wired with five lines of the TrustChain Python SDK. When I ask a question, the app runs its own retrieval and answer pipeline normally. TrustChain never blocks or alters the response—instead, it passively records ordered spans (`retrieval`, `rerank`, `generation`) with measured latency, and gives us a direct link to inspect that exact trace.”

---

### Scene 3 (1:25 – 2:25) · Developer Trace Debugger & HMAC Verification
- **Route:** Opens automatically on `http://127.0.0.1:8010/?view=traces&trace=<id>&project_id=rbi-rag-chatbot-demo`
- **Exact Actions:**
  1. Hover over 2–3 colored nodes on the **Flow Canvas** (`#debug-flow-canvas`) so the detail popover appears automatically.
  2. Click a node (or click an event row in **Recorded Events** `#debug-event-list`) to show the auto-expanded event payload & metadata in `#debug-event-detail`.
  3. Click **`Playback tools`** (`<details class="debug-playback-more">`) and click **`Next`** / **`Step Forward`** to demonstrate **read-only replay**.
  4. Click **`Verify integrity`** (or inspect the integrity pill in `#debug-trace-detail`) to verify the SHA-256 / HMAC hash chain.
- **What to Say:**
  > “Inside the **Traces** debugger, every captured span appears on an interactive flow canvas. Hovering any node inspects its latency and attributes, and playback lets us step through what happened read-only—without ever re-running models or tools. Clicking **Verify integrity** checks the stored HMAC-SHA256 hash chain so we know the trace wasn't silently modified after capture. Integrity proves stored records weren't altered; it doesn't claim the app's telemetry is ground truth.”

---

### Scene 4 (2:25 – 3:15) · Linked Decision, Outcome & Calibration
- **Route:**
  1. In `#debug-project-filter` (top of main area), switch project to **`rbi-decision-agent-demo`** and select its trace.
  2. Click the **`Open linked decision`** pill (`.debug-linked-decision`) or click **`Audit & Rules`** in the sidebar (`Policy & Governance` section) → `/?view=calibration`.
- **Exact Actions:**
  1. Show the **Linked Decision** badge connecting the generic SDK trace ID to the signed decision record.
  2. In **Audit & Rules** (`/?view=calibration`), point to the **Outcome Calibration** chart (`#cal-curve-chart`) and the signed vs legacy-unverified counts.
- **What to Say:**
  > “For SNH-AI-05, applications can also explicitly link a generic trace to a signed decision and a later outcome. In **Audit & Rules**, calibration curves are computed strictly from cryptographically verified outcome records—older unverified records are shown separately and excluded.”

---

### Scene 5 (3:15 – 3:50) · Policy Gate & Agent Runs
- **Route:** Click **`Agent Runs`** in the sidebar (`Policy & Governance` section → `/?view=runs`)
- **Exact Actions:**
  1. Click **`Run Demo`** (`#runs-demo-coding`, top-right of the control bar).
  2. Select the newly created run in **Recorded Runs** (`#runs-list`).
  3. Show the blocked/pending tool step in **Step Breakdown** (`#run-detail-body`) and click **`Approve`** (scoped lease) or **`Reject`** to resolve it.
- **What to Say:**
  > “Separate from passive tracing, **Agent Runs** shows how policy rule packs can gate high-risk multi-step agent tool calls behind human approve or reject leases with signed receipts.”

---

### Scene 6 (3:50 – 4:15) · SDK Connect, Toast & Docs Close
- **Route:** Click **`Connect`** in the sidebar (`Developer Tracing` section → `/?view=connect`), then **`Docs`** (`/site/docs/?page=docs-index`)
- **Exact Actions:**
  1. Expand **TypeScript** or **Python** quickstart in `.connect-guides`.
  2. Click **`Copy TypeScript`** (or **`Copy Python`**) to trigger the bottom-right dark toast (`TypeScript setup copied.`).
  3. Click **`Docs`** in the sidebar to briefly show `/site/docs/?page=docs-index` (and click `TypeScript SDK` or `Trace API`).
- **What to Say:**
  > “Any developer can connect an existing TypeScript or Python app in under five minutes using the snippets in **Connect**, and full API, schema, and security docs are built right into the portal. That’s TrustChain—explicit, verifiable visibility into what your AI app actually did. Thank you.”
