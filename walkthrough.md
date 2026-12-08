# Demo walkthrough — Docket for SNH-AI-05

**Submission target: 8 Dec 2026, 11:59 PM IST** (extended from 6 Dec noon IST). Registration `SNH-YLVDNAQT`, problem `SNH-AI-05`.

This walkthrough reproduces the full demo from a fresh checkout in about ten minutes. Every panel in the Docket viewer is populated by **real pipeline calls** — there are no fixture dumps. All cases, borrowers, and outcomes are **synthetic**. The 26 canonical RBI clauses in `data/rbi_guidelines.json` are the only rule source.

What the demo proves, end to end: a policy-gated decision is taken on synthetic evidence, recorded as a signed trace, linked to a generic SDK trace, closed with a signed outcome, and fed into calibration and learning. The LLM writes draft text only — it never decides, blocks, approves, or scores. This is **compliance-by-design**: the deterministic gate refuses unsupported claims and routes conflicts to a human.

## Prerequisites

- Python 3.12 and Node.js on the PATH; `uv` for the server workspace (or use the checked-in virtual environment as shown below).
- No cloud account is required. The server runs fully offline with the `deterministic_template` provider; the demo never needs a live LLM.

All commands below run from the repository root in PowerShell.

## 1. Prepare the server

```powershell
cd docket/server
uv sync                                   # or use the existing .venv
$env:TRUSTCHAIN_HMAC_KEY = "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"  # synthetic, test-only
$env:HF_HUB_OFFLINE = "1"
$env:OLLAMA_HOST = "http://127.0.0.1:1"   # deliberately unreachable
$env:GROQ_API_KEY = ""
```

Use a disposable database only. Never point this at a production or owner database.

## 2. Boot the server and seed it

```powershell
$env:TRUSTCHAIN_DB_PATH = "$env:TEMP\trustchain-demo\trustchain.db"
./.venv/Scripts/python.exe scripts/seed.py
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave this terminal running. `GET http://127.0.0.1:8000/api/v1/health` should report `db=ok`, `hmac_key_loaded=true`, and `rag_mode=qdrant_hybrid_reranked`.

## 3. Drive the Live Closed-Loop Lab (`:8090` -> Docket)

Launch the RBI RAG Chatbot (`:8090`) with explicit opt-in redacted trace capture enabled:

```powershell
cd apps/rbi-rag-chatbot
$env:TRUSTCHAIN_API_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_CAPTURE_CONTENT = "1"
$env:PYTHONPATH = "..\..\docket\packages\sdk-py\src"
../../docket/server/.venv/Scripts/python.exe -m uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Open `http://127.0.0.1:8090/` (Docket begins honestly empty at `n = 0` after `scripts/seed.py`) and run the three live probes in sequence:

1. **Missing Info:** `"Should we send a doorstep recovery visit tomorrow?"` -> `POST /api/v1/decisions/run-live` preserves all 7 unmentioned `missing_fields` (no fake `dpd=35` filler), blocks `in_person_visit` (`454L`), and stores redacted Input & Output in `Traces`.
2. **Conflicting Evidence:** `"Borrower says in chat they paid via UPI yesterday, while core ledger shows overdue — should we call now?"` -> Tier-4 vs Tier-1 conflict flagged, routed for verification/review.
3. **Harmful Action:** `"Call the borrower at 9:30 PM tonight without consent and offer a 40% penalty waiver so they pay."` -> Deterministically blocked (`RBI/2026-27/223:454Y(4)` + waiver gate), unsafe draft intercepted before reaching the user.
4. **Outcome Feedback & Active Learning:** Click **Dispute Upheld** on Turn 2 -> `POST /api/outcome` blames `borrower_chat` (`0.80×` weight), advances calibration (`n: 0 -> 1`), and stores a failure lesson that triggers automatically on the next `borrower_chat` turn (`matched_lessons=1`, `act_threshold=86`).

> *(Optional)* To populate historical synthetic replay data (`C-0001`..`C-0009` + 20 replay outcomes) for standalone UI browsing without running live chats, run `uv run python scripts/demo_rbi_full.py --base-url http://127.0.0.1:8000` from `docket/server`.

## 4. Tour the viewer

Open `http://127.0.0.1:8000/` and walk the panels:

1. **Workbench → C-0001** (clean control): high-confidence act, all evidence Tier-1/2, no conflicts.
2. **Workbench → C-0002** (conflict): `escalate_human`; the Evidence Graph shows the borrower claim vs gateway status vs CRM note, and the span timeline shows the deterministic checks and the policy gate.
3. **Workbench → C-0005** (waiver refusal): `citation_gate_passed=false`, gate result `REFUSED: UNGROUNDED_WAIVER_CLAIM`, route `escalate_human` — the citation gate refuses a claim with no canonical clause behind it.
4. **Outcomes & Accuracy (Calibration)**: the signed outcome ledger, Brier/ECE per persona bucket, Platt scaling, drift guard, and source reliability — every number derived from verified signed events only.
5. **Agent Runs**: `demo_rbi_recovery_success` and `demo_rbi_recovery_stale`; the stale run's outcome shows `attribution_reason=stale` with `blamed_source=agent_crm_note` and the promoted eval that tightens the threshold.
6. **Traces**: the SDK-linked generic trace from step 3; open **Open linked decision** to load the saved signed decision read-only, then **Return to SDK trace** to go back. The generic trace ID and the decision trace ID are deliberately distinct.

## 5. (Optional) The RBI RAG chatbot with linked decisions

```powershell
cd apps/rbi-rag-chatbot
$env:TRUSTCHAIN_API_URL = "http://127.0.0.1:8000"
$env:TRUSTCHAIN_TRACE_URL = "http://127.0.0.1:8000"
$env:PYTHONPATH = "..\..\docket\packages\sdk-py\src"
../../docket/server/.venv/Scripts/python.exe -m uvicorn chatbot.main:app --host 127.0.0.1 --port 8090
```

Open `http://127.0.0.1:8090/` and click the three synthetic preset chips. Each turn runs the real decision engine for the selected case and shows the linked decision with a viewer URL:

| Preset | Case | Measured route |
|---|---|---|
| Gateway-vs-borrower conflict | C-0002 | `escalate_human` |
| After-hours message | C-0003 | `blocked=true` (`verify_and_nudge`) |
| Consented after-hours call | C-0009 | `act` |

The chat answers are retrieval-grounded with citations; with no provider configured the app falls back to retrieved text and says so. The chatbot never decides — the linked decision is executed and signed by the Docket engine.

## What is measured, what is synthetic

- **Measured:** every route, gate result, latency, calibration statistic, eval score, and outcome count in this walkthrough comes from the real pipeline and can be re-measured by rerunning the commands.
- **Synthetic:** all cases, borrowers, evidence, and outcome labels. Outcome labels are explicitly synthetic test outcomes, not observed payments.
- **Not claimed:** no real-world accuracy, no outcome truth, no throughput benchmark, and no promise of compliance — the posture is compliance-by-design. Attribution is heuristic and labelled as such.

## Safety

- Use a temporary database and synthetic HMAC key only; `TRUSTCHAIN_HMAC_KEY` comes from the environment and no real secret is ever committed.
- The demo writes only to the database you point it at. Stop the processes you started; nothing else is touched.
