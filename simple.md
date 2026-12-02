# TrustChain AI — Plain-English Feature Guide & Status

## What Is TrustChain AI? (In One Sentence)
TrustChain is a **policy and audit layer for AI agents** — before your AI takes an action, TrustChain checks the facts, blocks unsafe inputs or policy violations, lets a human approve exceptions, locks a signed audit receipt, and learns from real outcomes afterward.

It ships with **Loan Recovery (RBI rules)** as Showcase Policy Pack #1, plus **Coding Agent** and **Insurance Claims** packs to prove it wraps any project.

---

## Every Feature Explained Simply (Zero Jargon)

### 1. Data Trust & Rule Checks Before Acting
- **Data Trust Score (`0–100%`):** Compares facts from multiple sources (official database or test runner vs. AI guess), lowers the score if facts are missing, outdated, or disagree, and routes each step to **Allow**, **Verify First**, or **Send to Human**.
- **Hard Policy Mask:** Enforces strict rules before any tool executes (e.g., no recovery calls after 7 PM IST without consent, no pushing code when tests failed).
- **Claim Check:** Scans AI-written text and blocks unapproved promises (like fake fee waivers) or made-up rule citations.
- **Secret, PII & Destructive-Command Guard:** Scans tool arguments and outputs for leaked API keys, sensitive IDs, or dangerous shell/SQL commands (`rm -rf`, `DROP TABLE`, `git push --force`) and scrubs secrets (`[REDACTED:SECRET]`) **before** signing the audit log.
- **Loop & Budget Circuit Breaker:** Stops runaway AI loops (`3+` identical consecutive calls), step limits, and token budget overruns automatically.

### 2. Shadow Mode, Human Approval & Signed Receipts
- **Shadow Mode (`--shadow` / `mode: "shadow"`):** Watch an existing agent live and log what *would* have been blocked without interrupting production traffic.
- **Approve & Resume Flow:** When a step is blocked, an operator can click **Approve & Resume** (or **Reject**) in the dashboard, writing a signed Tier-1 approval so the agent can continue cleanly.
- **Signed Audit Log:** Locks every decision step with a secret key linked to the step before it; `trustchain export <run_id> --md` exports a ready-to-share Markdown receipt.
- **Rule Regression Replay CLI:** `trustchain replay <run_id> --pack .trustchain/pack.json` re-runs saved runs against updated rules (`BEFORE -> AFTER`).

### 3. Outcome Feedback & Regression Replay
- **Root-Cause Blame & Source Reliability:** When you mark a run as failed, TrustChain pinpoints which source, stale fact, or step caused it and adjusts that source's reliability score (which recovers cleanly if later runs succeed).
- **Past Failures / Warnings:** Saves actionable warnings for the exact `(policy pack, action, source)` pattern — and lets you **Dismiss** warnings once resolved.
- **Rule Regression Replay:** Failed runs promote into pinned regression tests; re-run them anytime against baseline rules vs. learned outcomes.

### 4. The Port `8080` Dashboard (7 Views)
Start locally with `uv run --project trustchain-ai trustchain serve --port 8080`:
1. **Decision Inspector:** Single-decision tester (`C-0001`..`C-0009`), **Test Unsafe Output**, and execution timing.
2. **Agent Runs:** Multi-step runs across any Policy Pack, clickable topological **Provenance Graph**, DevTools-style **Step Execution Waterfall**, `SYNTHETIC DEMO` labeling, and **Approve & Resume** controls.
3. **Outcomes & Accuracy:** Reliability table, **Calibration Reliability Curve**, **Source Hit/Miss Reliability**, **Past Failures / Warnings** (with Dismiss), and **Rule Regression Replay**.
4. **Analytics & Evals:** Interactive charts of routes, policy blocks, safety scores, and rule lookup speed.
5. **Provenance Graph:** Interactive query explorer over cases, steps, evidence, rules, and outcomes.
6. **Policy Rule Lookup:** Browse, search, and index custom rules.
7. **Signed Audit Log:** Full tamper-checked history of every signed decision block.
