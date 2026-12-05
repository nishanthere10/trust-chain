# TrustChain AI — Fresh-Slate Approach (deep dive)

**Date:** Wed 2 Dec 2026, 02:00 IST · **Deadline:** submit Sun 6 Dec 2026 (aim morning/afternoon) · **Builder:** Nishant Shetty, solo, on Windows
**Decision:** RecoverIQ is dropped as the base. This is a brand-new codebase, built from zero in 4 days. Nothing is cloned, trimmed, or reused.
**Problem statement:** SNH-AI-05 TrustChain AI — Self-Auditing AI Decision Engine. Registration ID SNH-YLVDNAQT, AI track.
**Source research:** the deep-research file (`trustchain_ai_deep_research.md`) — its architecture is kept, its assumptions are re-checked below.

---

## 1. The approach in one paragraph

Build a small, honest engine from zero: deterministic Python decides everything that matters — evidence, conflicts, confidence, policy blocks, the audit trail — and a small local model only writes the words, behind a deterministic gate that rejects IDs outside the retrieved set and blocks unapproved waiver phrases. The gate does not prove semantic support for every sentence. Every decision lands in one machine-readable trace file a judge can read and verify. Demo domain: loan-recovery decisions for Indian banks, because the rulebook is real (RBI circular RBI/2026-27/223, effective 1 Jan 2027) and the deadline is 30 days away. Nothing is faked: no trained-on-synthetic-data model, no invented numbers, no cloud API.

## 2. What changes vs. the research file (read this first)

The research assumed the RecoverIQ codebase existed. It doesn't anymore. Five things change:

1. **Scorer: rule-based, NOT LightGBM.** The research assumed a LightGBM scorer already existed. Training LightGBM on 50 synthetic cases would be fake ML — a technical judge would see through it in one question. A transparent rule-based scorer with reason codes ("2 missed EMIs", "prior partial payment") is honest, explainable, and makes error attribution simpler (flip a rule input instead of ablating a feature vector). The PS does not require ML — it requires a decision engine, a confidence mechanism, and attribution.
2. **LLM runtime: Ollama first, llama.cpp second.** The research assumed llama.cpp + GBNF grammar. GBNF is a stronger guarantee, but Ollama installs in minutes on Windows and its JSON mode gives valid structured output; the deterministic citation gate — not the grammar — is the real enforcement. Try Ollama for 30 minutes; if it fails, llama-cpp-python + the GGUF file + GBNF (the research's original Layer 1); if that fails, deterministic templates. The engine works with any of the three — the LLM only writes text.
3. **Audit chain: HMAC-SHA256, as the research says.** The old codebase used plain SHA-256; that constraint is gone. Key comes from an environment variable, never in the repo.
4. **Rule-ID fix: keep every RBI attribution source-aligned.** The real rule for the 08:00–19:00 contact window is **`454Y(4)`**. `454Y(1)` concerns discussing dues only with the borrower/guarantor. DND, weekly contact limits, grievance pauses, and waiver authorization are internal product policies; they must use `INTERNAL/...` identifiers, not RBI IDs. `454Y(8)` covers approval/sender details for written communication; `454Z(8)` covers false or misleading representations about debt or consequences. The citation gate checks retrieval membership, not semantic entailment.
5. **Originality: stronger, not weaker.** Nothing is reused, so the §08 disclosure slide becomes one line: "100% built 2–6 Dec 2026 in this repo." No prior-work disclosure, no disqualification risk, no explanation owed.

## 3. What stays from the research (the parts that win)

- **Deterministic-first:** evidence, conflicts, confidence, policy mask, and the ledger are 100% deterministic Python + SQLite. The LLM never decides, blocks, approves, or scores.
- **Beta-Binomial confidence, not isotonic regression.** Isotonic overfits below 1,000 samples (scikit-learn says so); with 20 replay cases the only defensible calibration is a rule-based prior plus a Beta-Binomial posterior update. This is a technical-judge hook: "we chose this because the standard method fails at n=20."
- **7-key decision trace** (W3C PROV-O lineage + OpenTelemetry GenAI telemetry + hash chain), exported at `GET /trace/{id}.json`.
- **4 deterministic conflict checks** (source-authority tiers, 4-hour settlement-lag window, ₹10 / 1% balance tolerance, consent & distress cross-check).
- **Citation gate, two layers** (constrained JSON output + deterministic rule-ID/waiver-regex check, hard-refuse + `CITATION_GATE_REFUSED` + compliant template fallback).
- **3-scenario benchmark** with real measured tokens, latency, and RAM — never modelled numbers.
- **3-beat demo** (9 PM block → waiver refusal → outcome feedback + tamper red alert) and the **rival table** (no surveyed repo closes the full loop).

## 4. Tech stack (exact, fresh slate — no substitutions without asking)

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.12**, `uv` | Fast, stdlib-rich, no build step. |
| Web framework | **FastAPI** (single `app/main.py`) | Serves the API + the static viewer. No other framework. |
| Database | **SQLite (WAL mode), stdlib `sqlite3`** | No ORM, no Alembic, no Postgres. One `schema.sql`, one small `db.py`. Schema is 6 tables — an ORM would cost more time than it saves. |
| Scorer | **Rule-based scorer with reason codes** (`domain/scorer.py`) | Transparent, explainable, honest on synthetic data. Inputs: missed EMIs, DPD, exposure, prior partial payments, contact history. Outputs: risk band + reason codes. |
| Policy mask | **Deterministic rules** (`domain/mask.py`) | 08:00–19:00 IST window, DND, weekly contact cap, 1-day pre-visit notice, freeze on active grievance. Hard blocks, recorded in the trace. |
| Audit ledger | **HMAC-SHA256 hash chain** (`domain/trace.py`) + `head_hash` anchor check | Key from env var (`TRUSTCHAIN_HMAC_KEY`), never in the repo. Catches an edited row AND a deleted trailing row. |
| RAG / rules | **FastEmbed + NumPy cosine** over `data/rbi_guidelines.json` (26 verified RBI rules) | The research's choice. If the embedding-model download fails, fall back to keyword retrieval — do not block the build on a download. |
| LLM | **Ollama + `qwen2.5:1.5b`, JSON mode** (`ai/ollama_client.py`) | Drafts `message_text`, `cited_rule_ids`, `reasoning_summary` only. Fallbacks: llama-cpp-python + GBNF, then deterministic templates. |
| Frontend | **One static HTML file** (`static/viewer.html`) served by FastAPI | A timeline, not a JSON dump: decision → evidence with sources → conflict flag → confidence meter → policy checks → trace → outcome. The entire UI. |
| Tests | **pytest**, one file, focused tests | 6 tests: conflict flagged, night call blocked, waiver refused, trace exports + verifies, tamper turns ledger red, outcome moves confidence. |
| Repo | **New public GitHub repo `trustchain-ai`** | Fresh commits 2–6 Dec. No secrets, no tokens, no keys in the repo. |
| Data | **Synthetic, labelled, generated by `scripts/seed.py`** | 50 base cases + 3 hand-built demo cases + 20 replay cases with known outcomes (paid / no response / promise broken / dispute upheld). Every file and slide says "synthetic test data". |

### Repo layout (fresh)
```text
trustchain-ai/
├── README.md                 # plain words, run in 3 commands, honest claims
├── pyproject.toml            # uv, Python 3.12, fastapi, uvicorn, fastembed, numpy, psutil
├── demo.sh                   # one command: seed → run 3 demo cases → verify chain
├── app/
│   ├── main.py               # FastAPI app, serves API + viewer
│   ├── db.py                 # sqlite3 connection + schema loader
│   ├── schema.sql            # cases, evidence_items, consent_ledger, traces, outcomes, calibration_buckets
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
│   │   ├── ollama_client.py  # Ollama JSON-mode calls (+ template fallback)
│   │   └── rag.py            # FastEmbed retrieval over rbi_guidelines.json
│   ├── api/
│   │   └── routes.py         # run decision, get trace, verify, record outcome, list cases
│   └── static/
│       └── viewer.html       # the trace viewer (whole frontend)
├── data/
│   └── rbi_guidelines.json   # 26 verified RBI rules, verbatim
├── scripts/
│   ├── seed.py               # 50 cases + 3 demo + 20 replay with outcomes
│   └── bench_scenarios.py    # real tokens / latency / RAM, 3 scenarios
└── tests/
    └── test_trustchain.py    # 6 tests
```

### API endpoints (exact)
- `POST /api/v1/decisions/run` `{case_id, proposed_action, context_time}` → decision + `trace_id`
- `GET /api/v1/trace/{trace_id}.json` → the 7-key trace
- `GET /api/v1/trace/{trace_id}/verify` → chain verification result
- `POST /api/v1/outcomes` `{trace_id, actual}` → records outcome, updates confidence
- `GET /api/v1/cases/{id}` → case + evidence
- `GET /` → trace viewer · `GET /api/v1/health`

## 5. Exact features (12 — same list, fresh build)

| # | Feature | Done when… |
|---|---|---|
| F1 | **Evidence graph** (`evidence.py` + `evidence_items` + `consent_ledger`) | One case loads with 4+ evidence items from 3+ sources, each with source + timestamp + tier. Missing consent is a first-class node. |
| F2 | **Conflict detector** (`conflicts.py`, 4 checks, no LLM) | Conflict demo case produces exactly one `ledger_vs_note` conflict; a ₹5 balance diff produces `MINOR_DRIFT` only. |
| F3 | **Confidence engine** (`confidence.py`) | Meera's conflict case scores ~62% medium, routes to verify+nudge; after 20 replayed outcomes the calibration table shows prior vs posterior. Brier score + 3-bin table reported. |
| F4 | **Policy mask** (`mask.py`) | A 21:00 call proposal returns `blocked: true` with rule `RBI/2026-27/223:454Y(4)` in under 200 ms with no LLM call. |
| F5 | **Decision trace** (`trace.py` + export + verify) | `GET /trace/{id}.json` returns a complete 7-key trace; editing one SQLite row makes verify fail and name the exact block; deleting the last row also fails (head_hash). |
| F6 | **Outcome feedback loop** (`outcomes.py`) | Feeding Meera's morning payment visibly moves her persona bucket's confidence up on the calibration table. |
| F7 | **Error attribution** (`attribution.py`, ~40 lines) | A wrong prediction names one `attributed_node` in its trace (conflict / stale / rule-input ablation). |
| F8 | **Citation gate + message drafting** (`citation_gate.py` + Ollama) | A 30% waiver request gets `REFUSED: UNGROUNDED_WAIVER_CLAIM` in < 2 ms of gate time, routed to a human. |
| F9 | **Trace viewer** (one static HTML page) | A judge follows the whole Meera story on one screen without explanation. |
| F10 | **Demo data** (`seed.py`) | 50 cases + 3 demo cases (clean / conflict / night-call) + 20 replay cases with known outcomes; all labelled synthetic. |
| F11 | **Benchmark** (`bench_scenarios.py`) | Real measured tokens/latency/RAM for 3 scenarios go into the PPT; no modelled numbers survive. |
| F12 | **Delivery** (`demo.sh` + README + 6 tests) | `demo.sh` runs end to end; `pytest` passes; README in plain words with honest claims. |

## 6. The 7-key trace (exact contract — note the corrected rule ID)

```json
{
  "trace_id": "tr_20261202_meera_001",
  "borrower_id": "B-1042",
  "schema_version": "trustchain.v1",
  "evidence": [
    {"id": "ev_1", "field": "missed_emis", "value": 2, "source": "core_ledger", "trust_tier": 1, "ts": "2026-12-02T18:00:00+05:30"},
    {"id": "ev_2", "field": "payment_status", "value": "no_receipt", "source": "payment_gateway", "trust_tier": 1, "ts": "2026-12-02T20:55:00+05:30"},
    {"id": "ev_3", "field": "payment_claim", "value": "promised_friday", "source": "agent_crm_note", "trust_tier": 3, "ts": "2026-12-02T14:10:00+05:30"},
    {"id": "ev_4", "field": "after_hours_consent", "value": null, "source": "consent_ledger", "trust_tier": 1, "ts": "2026-12-02T20:59:00+05:30"}
  ],
  "conflicts": [
    {"id": "cf_1", "type": "ledger_vs_note", "nodes": ["ev_2", "ev_3"], "resolution": "flagged_for_human", "penalty": 18}
  ],
  "confidence": {"prior": 62, "posterior": 64, "band": "medium", "missing_fields": ["after_hours_consent"], "route": "verify_and_nudge"},
  "policy_check": {"proposed_action": "outbound_call_2100", "blocked": true, "final_action": "schedule_whatsapp_0900", "rule_ids": ["RBI/2026-27/223:454Y(4)"], "citation_gate_passed": true},
  "reasoning_path": {"scorer_reason_codes": ["2_missed_emis", "prior_partial_pay"], "llm_summary": "...", "cited_rules": ["RBI/2026-27/223:454Y(4)"]},
  "outcome": {"predicted": "pay_within_48h", "actual": "paid_via_link", "brier_error": 0.1296, "attributed_node": null},
  "telemetry": {"model": "qwen2.5-1.5b-q4_k_m", "prompt_tokens": 412, "completion_tokens": 58, "e2e_ms": 4180},
  "integrity": {"prev_hash": "a9f1...", "hmac_sha256": "8c3e...", "verified": true}
}
```

Confidence formula: `C_prior = 100 × (0.35·Completeness + 0.40·Agreement + 0.25·Freshness) − Disagreement_Penalty`. Posterior per persona-action bucket: `(α₀ + successes) / (α₀ + β₀ + total_outcomes)`, α₀+β₀ = 4. `C_final = round(0.60·C_prior + 0.40·(100 × Beta_Posterior))`. Routing: ≥ 75 ACT; 50–74 VERIFY/NUDGE; < 50 or any conflict → ESCALATE HUMAN. Never the LLM's self-reported confidence.

## 7. Differentiation — why this wins #1

**One-liner (video's first 20 seconds, PPT slide 2):** "Every rival audits after the fact or explains a static score. TrustChain catches the conflict before the decision, scores its own doubt, blocks the illegal action, and then checks whether it was right — and proves all of it in one file."

**Rival gap (PPT table, from the research):** finserv-agent-audit has the chain but no conflicts, calibration, or attribution. ECR-Engine has SHAP but is static scoring with no outcome feedback. CredLens has RAG but no chain, calibration, or attribution. LoanGuard has rules but no provenance or tamper check. SealVera logs but enforces no mask and attributes no errors. TrustChain is the only one that closes the full loop. Claim "the only one of the five surveyed that closes the loop" — never "world's first".

**Three upgrades that turn a pass into #1:** (1) 30-second second-domain proof in the video — same engine, one insurance-claim decision, proves genericity, kills the "JSON printer for one domain" objection (~1 hour, one seeded case). (2) Viewer quality bar — a timeline, not a JSON dump (UX is 15%). (3) One-click audit-pack export — trace + verification + calibration table, so a judge verifies without trusting us.

## 8. Grading focus (official SNH rules, verified live 2 Dec)

Technical Implementation **25%**, Innovation & Originality **20%**, Problem Solving & Impact **20%**, User Experience **15%**, Scalability & Feasibility **10%**, Presentation & Demonstration **10%**. Evaluation 7–13 Dec, winners 14 Dec. Rules: "merely presenting an idea without a functional implementation may receive limited consideration" — the working demo is a gate. Focus order: Technical (build) → Innovation (rival table + second domain) → UX (viewer) → Presentation (video + PPT) → Impact (framing) → Scalability (one slide). Never spend a Scalability hour while a Technical or UX hour is undone.

## 9. Day plan (fresh slate — tighter than the clone plan, no reused code)

- **Wed 2 Dec (tonight, late):** repo + skeleton (FastAPI + schema + seed) + Ollama install (30-min box) + `evidence.py` + `trace.py` + 3 demo cases seeded.
- **Thu 3 Dec:** `scorer.py` + `conflicts.py` + `confidence.py` + `citation_gate.py` working. (Morning split: CodeAstra Round 1 PDF — PS drops 09:00, PDF due Fri 06:00.)
- **Fri 4 Dec:** `attribution.py` + viewer + `bench_scenarios.py` real measurements + second-domain case.
- **Sat 5 Dec:** PPT (official SNH format, real numbers, "100% built 2–6 Dec" originality line, rival table, AI checklist) + video (< 5 min, 3 beats) + README + `demo.sh`. Freeze repo at night.
- **Sun 6 Dec:** no code. Submit by morning/afternoon; verify every link opens in an incognito window.

**Cut order if behind:** attribution → second-domain proof → 20-case replay down to 8–10 cases → viewer polish. **Never cut:** trace JSON, conflict demo, tamper check, video.

## 10. Honest risks (fresh slate)

- **No reused code.** Everything is new, so there is no working backend to fall back on. The skeleton must run by tonight or Thursday slips.
- **Ollama install.** 30-minute box, then templates. The engine works either way — the LLM only writes text.
- **Rule-based scorer honesty.** A judge may ask "where's the ML?" The answer is the PS itself: it asks for a decision engine, confidence, and attribution — and training a model on 50 synthetic cases would be fake. The rule-based scorer + Beta-Binomial calibration is the defensible choice; say so on one PPT slide.
- **Scope.** 12 features in 4 days from zero is aggressive. The cut order in §9 is not optional — use it the moment a day slips.
