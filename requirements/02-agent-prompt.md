# Agent Prompt — Build TrustChain AI from a Fresh Slate (SUPERSEDES the RecoverIQ-clone prompt)

Copy-paste this whole prompt to your coding agent. RecoverIQ is NOT the base — this is a brand-new codebase built from zero.

---

## The prompt

You are building **TrustChain AI** for the SNH SpectoV 2026 hackathon, AI track, problem statement **SNH-AI-05: Self-Auditing AI Decision Engine**. Solo builder, deadline **submit by Sun 6 Dec 2026** (no time published — aim morning/afternoon). Today is Wed 2 Dec, so ~4 days left. **Start from an empty repo. Do not clone, copy, or import anything from the RecoverIQ codebase.**

**The product, in plain words:** an AI decision engine that shows its work. You give it a borrower's case; it gathers the evidence, flags anything that disagrees, scores how sure it is, checks the real RBI rules, makes a decision, and writes the whole thing — evidence, doubt, rules checked, decision, and later whether it was right — into one tamper-proof record a judge can read. Demo domain: loan-recovery decisions for Indian banks, because the rulebook there is real (RBI circular RBI/2026-27/223, effective 1 Jan 2027).

### Stack (exact — no substitutions without asking)

- **Python 3.12, `uv`**. FastAPI (single `app/main.py`). **SQLite (WAL mode) via stdlib `sqlite3`** — no ORM, no Alembic, no Postgres. One `schema.sql`, one small `db.py`. 6 tables: `cases, evidence_items, consent_ledger, traces, outcomes, calibration_buckets`.
- **Rule-based scorer** (`domain/scorer.py`) with reason codes — NOT LightGBM. Training a model on 50 synthetic cases would be fake ML; a transparent rule-based scorer is the honest, defensible choice. Inputs: missed EMIs, DPD, exposure, prior partial payments, contact history. Outputs: risk band + reason codes.
- **RAG: hybrid retrieval** over `data/rbi_guidelines.json` (26 verified RBI rules — the file is provided to you; if it is missing, ask the builder for it before writing the RAG code): `bm25s` sparse + FastEmbed dense + reciprocal rank fusion, then FlashRank reranking and a deterministic policy reranker. If any model download fails, fall back as documented in `docs/techstack.md` — do not block the build on a download.
- **LLM: Ollama + `qwen2.5:1.5b`, JSON mode** (`ai/ollama_client.py`). It drafts `message_text`, `cited_rule_ids`, `reasoning_summary` ONLY. First confirm Ollama is running with `qwen2.5:1.5b` pulled; if not, run `ollama pull qwen2.5:1.5b` and smoke-test one JSON-mode call. **If Ollama cannot be installed in 30 minutes, use deterministic templates — do NOT switch to llama.cpp/GBNF or to a cloud LLM as the default.**
- **Frontend: one static HTML file** (`static/viewer.html`) served by FastAPI. A timeline, not a JSON dump.
- **Tests: pytest**, one file, 6 core tests (listed in Step 5) plus retrieval tests.

### Repo layout (create exactly this)
```text
trustchain-ai/
├── README.md
├── pyproject.toml            # uv, Python 3.12, fastapi, uvicorn, fastembed, numpy, psutil
├── demo.sh                   # one command: seed → run 3 demo cases → verify chain
├── app/
│   ├── main.py
│   ├── db.py
│   ├── schema.sql
│   ├── domain/
│   │   ├── evidence.py       # typed evidence nodes, trust tiers 1–4
│   │   ├── scorer.py         # rule-based scorer + reason codes
│   │   ├── conflicts.py      # 4 deterministic checks
│   │   ├── confidence.py     # rule prior + Beta-Binomial posterior + Brier + 3-bin table
│   │   ├── mask.py           # RBI policy mask (hard blocks)
│   │   ├── trace.py          # 7-key trace JSON + HMAC chain + head_hash
│   │   ├── outcomes.py       # record outcome, update bucket, recompute calibration
│   │   ├── attribution.py    # conflict / stale / 1-pass rule-input ablation
│   │   └── citation_gate.py  # constrained JSON + rule-ID check + waiver regex
│   ├── ai/
│   │   ├── ollama_client.py
│   │   └── rag.py
│   ├── api/
│   │   └── routes.py
│   └── static/
│       └── viewer.html
├── data/
│   └── rbi_guidelines.json
├── scripts/
│   ├── seed.py
│   └── bench_scenarios.py
└── tests/
    └── test_trustchain.py
```

### Step 1 — Skeleton first (Wed night, before any TrustChain logic)

Create the repo, `pyproject.toml`, `schema.sql`, `db.py`, a FastAPI `main.py` with `GET /api/v1/health` and `GET /` serving the viewer, and `scripts/seed.py` that creates the DB and inserts 3 hand-built demo cases: (1) clean case, (2) conflict case — borrower says paid, payment gateway shows no receipt, agent note says "promised Friday", consent missing; (3) night-call case — Meera, 2 missed EMIs, 21:00 call proposed. Confirm `uv run uvicorn` serves health before moving on. Add 20 replay cases with KNOWN outcomes (paid / no response / promise broken / dispute upheld) across borrower personas. Label all data clearly as a labelled synthetic test set — no real bank data anywhere.

### Step 2 — Build the modules (deterministic-first)

The LLM only drafts reasoning text and messages, behind a deterministic citation gate. Never let the LLM decide, block, approve, or score.

1. **`evidence.py`** — evidence graph. Every fact is a typed item: `{id, field, value, source, trust_tier, ts}`. Trust tiers: Tier 1 = core loan ledger & payment gateway; Tier 2 = settlement feed / consent ledger; Tier 3 = agent CRM note; Tier 4 = borrower self-report / chat text. Add a dedicated `consent_ledger` table — missing consent is a first-class provenance node, not a boolean.
2. **`scorer.py`** — rule-based scorer. Transparent rules over missed EMIs, DPD, exposure, prior partial payments, contact history. Returns a risk band + reason codes like `2_missed_emis`, `prior_partial_pay`. No ML, no training, no fake accuracy claims.
3. **`conflicts.py`** — 4 deterministic checks, no LLM: (a) source-authority hierarchy — when two nodes disagree on the same field, keep both, tag `CONFLICTING`, attach the tier delta; (b) settlement-lag window — a "borrower says paid, ledger says unpaid" claim inside the last 4 hours with `ledger_sync_ts < claim_ts` is `PENDING_SETTLEMENT` (soft pause), not a hard contradiction; (c) field-level delta tolerance — balance differences under ₹10 or under 1% are `MINOR_DRIFT` (−5 confidence), ≥ ₹10 or > 1% is `BALANCE_MISMATCH` (−20, block automated demand notices); (d) consent & distress cross-check — an agent note mentioning hospital/bereavement while CRM status is `ACTIVE_FOLLOWUP` flags `DISTRESS_OVERRIDE`.
4. **`confidence.py`** — rule-based prior + Beta-Binomial posterior update. Formula: `C_prior = 100 × (0.35·Completeness + 0.40·Agreement + 0.25·Freshness) − Disagreement_Penalty`. A 0.85 signal vs a 0.15 signal triggers a disagreement penalty and routes to human review — never average it to a fake 0.50. Posterior per persona-action bucket: `(α₀ + successes) / (α₀ + β₀ + total_outcomes)` with prior strength α₀ + β₀ = 4. `C_final = round(0.60·C_prior + 0.40·(100 × Beta_Posterior))`. Routing: ≥ 75 → ACT; 50–74 → VERIFY / NUDGE; < 50 or any conflict → ESCALATE HUMAN. NEVER use the LLM's self-reported confidence. Report a Brier score (mean `(p − y)²`) and a 3-bin reliability table (Low 0–50%, Medium 50–75%, High 75–100%).
5. **`mask.py`** — hard deterministic RBI policy mask, checked BEFORE any action executes: 08:00–19:00 IST window, borrower DND, weekly contact cap, 1-day pre-visit notice, automatic freeze on active grievance. The mask's decision and rule IDs are recorded in the trace.
6. **`trace.py`** — the machine-readable decision trace. One JSON object per decision with exactly these 7 top-level keys: `trace_id, borrower_id, schema_version ("trustchain.v1"), evidence[], conflicts[], confidence{prior, posterior, band, missing_fields, route}, policy_check{proposed_action, blocked, final_action, rule_ids[], citation_gate_passed}, reasoning_path{scorer_reason_codes[], llm_summary, cited_rules[], gate_result, refusal_rule_ids[], retrieval{mode, sparse_top[], dense_top[], fused_top[], reranked_top[], scores{}}}, outcome{predicted, actual, brier_error, attributed_node}, telemetry{model, prompt_tokens, completion_tokens, e2e_ms}, integrity{prev_hash, hmac_sha256, verified}`. Export via `GET /trace/{id}.json`. Every trace entry is HMAC-SHA256-chained (key from env var `TRUSTCHAIN_HMAC_KEY`, never in the repo). Add a `head_hash` export/anchor check so the tamper demo catches a deleted trailing row, not just an edited one.
7. **`outcomes.py`** — after the real outcome is known (paid / promise broken / dispute upheld), record it against the prediction, update the persona bucket's Beta-Binomial counts, and recompute the calibration table.
8. **`attribution.py`** — when an outcome misses the prediction, name the evidence that was wrong, in ~40 lines: (a) any node already in `conflicts[]` from an unverified Tier-3/4 source gets primary blame; (b) any node older than its freshness TTL is tagged `STALE_SIGNAL`; (c) otherwise run a 1-pass counterfactual ablation on the rule-based scorer — flip each rule input and name the single input whose change shifts the prediction most toward the actual outcome. Log `attributed_node` and decrement that source's reliability weight.
9. **`citation_gate.py`** — deterministic post-generation gate, two hard checks before any message leaves the engine: (a) every ID in the model's `cited_rule_ids` must be a non-empty subset of the rule IDs RAG actually retrieved for that turn; (b) regex-scan `message_text` for unauthorized financial commitments (`waive|waiver|forgive|zero interest|settle for \d+%`) unless a Tier-1 `approved_waiver_token` exists in the evidence graph. If either fails: hard-refuse the draft, log `CITATION_GATE_REFUSED` in the trace, fall back to a pre-approved compliant template. Use Ollama's JSON structured output (`message_text`, `cited_rule_ids`, `reasoning_summary`). If Ollama is unavailable, the same gate runs over deterministic template text.
10. **Trace viewer** — one static HTML page served by FastAPI showing, in order: decision → evidence list with sources → conflict flag → confidence meter → policy checks → trace JSON → outcome comparison. Readable by a non-technical judge, in plain words.

### Step 3 — Keep RBI citations aligned with the canonical corpus

- 9 PM call block: **`RBI/2026-27/223:454Y(4)`** (08:00–19:00 hours). Optionally also `454Z(4)`.
- `454Y(1)` is ONLY "discuss dues with borrower/guarantor" — never cite it for the time window. (An earlier research draft cited `454Y(1)` for the 9 PM block — that was wrong.)
- `454Y(6)` is real: avoid bereavement, medical emergencies, calamitous occasions, marriage functions.
- Do not cite `454Y(8)` or `454Z(8)` as waiver-authorization rules. The waiver authorization gate is an internal demo policy, recorded as `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED`. Cite `454Y(8)` only for prior approval and sender details on written communication, and `454Z(8)` only for false or misleading representations about debt or consequences.
- `454L` = 1-day notice before first visit. `454P` = call records kept 6 months.
- The verified `data/rbi_guidelines.json` is the ONLY rule corpus. Never invent a rule ID.

### Step 4 — Measurement (Friday 4 Dec)

- Write `scripts/bench_scenarios.py`: logs exact tokens from the Ollama response, `time.perf_counter()` per stage, and `psutil` RSS, across 3 scenarios: (1) 9 PM call block — mask hit, no LLM call, expect ~0.18 s; (2) compliant morning nudge — LLM call, expect ~4 s; (3) conflict + waiver escalation — expect ~4.7 s. Cap `max_tokens` so worst-case stays under 6 s. Replace every modelled number with your real measured run. Never invent a latency, token or RAM number.

### Step 5 — Repo hygiene, tests, delivery

- Public repo `trustchain-ai`. README in plain words: what the loop is, how to run in 3 commands, honest claims (synthetic test data, compliance-by-design, never "guaranteed compliant" or "world's first"), and one line: "100% built 2–6 Dec 2026 in this repo."
- `demo.sh`: one command that runs the whole golden path (clean case → conflict case → night-call block → tamper check → outcome feedback).
- 6 tests in `tests/test_trustchain.py`: conflict flagged, night call blocked, waiver refused, trace exports + verifies, tamper turns the ledger red, outcome moves confidence. All must pass.
- No secrets in the repo: no HMAC key, no tokens, no API keys. The HMAC key comes from `TRUSTCHAIN_HMAC_KEY` at runtime only.
- Freeze the repo Saturday night 5 Dec. Zero code changes on Sunday — Sunday is submission only.

### API endpoints (exact)
- `POST /api/v1/decisions/run` `{case_id, proposed_action, context_time}` → decision + `trace_id`
- `GET /api/v1/trace/{trace_id}.json` → the 7-key trace
- `GET /api/v1/trace/{trace_id}/verify` → chain verification result
- `POST /api/v1/outcomes` `{trace_id, actual}` → records outcome, updates confidence
- `GET /api/v1/cases/{id}` → case + evidence
- `GET /` → trace viewer HTML · `GET /api/v1/health`

### Day plan (hold to it; cut in this order if behind: attribution → 20-case replay down to 8–10 cases → dashboard polish; never cut the trace JSON, the conflict demo, the tamper check, or the video)

- **Wed 2 Dec (today, late):** repo + skeleton + Ollama install (30-min box) + `evidence.py` + `trace.py` + 3 demo cases seeded.
- **Thu 3 Dec:** `scorer.py` + `conflicts.py` + `confidence.py` + `citation_gate.py` working. (Builder is split in the morning for a separate CodeAstra PDF — expect reduced hours.)
- **Fri 4 Dec:** `attribution.py` + trace viewer + `bench_scenarios.py` real measurements + one second-domain demo case (insurance claim, same engine, same viewer — proves the engine is domain-generic).
- **Sat 5 Dec:** PPT (official SNH format, real numbers, rival table, AI checklist), demo video (< 5 min, 3 beats: 9 PM block → waiver refusal → outcome feedback + tamper red alert), README + `demo.sh`, freeze repo.
- **Sun 6 Dec:** no code. Submission only.

### Hard rules

- Deterministic-first: the LLM drafts text only. It never decides, blocks, approves, or scores.
- Never invent accuracy, latency, token or RAM numbers — measure them or leave the line blank.
- Never claim "guaranteed compliant", "world's first", or real bank data.
- If anything in this prompt conflicts with what the code actually does, report the conflict and follow the code's reality — do not silently fake it.
