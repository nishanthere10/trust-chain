# TrustChain AI — Product Requirements Document (PRD)

**Version:** 2.0 · **Date:** 3 Dec 2026 · **Owner:** Nishant Shetty (solo builder)
**Hackathon:** SNH SpectoV 2026 (SNH'26) · **Track:** AI · **Problem statement:** SNH-AI-05 TrustChain AI — Self-Auditing AI Decision Engine
**Registration ID:** SNH-YLVDNAQT · **Build window:** 1–6 Dec 2026 · **Submit by:** Sun 6 Dec 2026, target noon IST · **Evaluation:** 7–13 Dec 2026 · **Winners:** 14 Dec 2026
**Status:** Product direction approved 3 Dec 2026: domain-agnostic AI trace debugger. The existing loan-recovery decision engine remains a supported synthetic example/legacy surface; its contracts are not removed or repurposed.

---

## 1. Product overview

TrustChain AI is a developer-first, domain-agnostic debugger for AI applications. A developer explicitly instruments a run with a small supported SDK integration; TrustChain records ordered model, retrieval, tool, policy, and custom events; the developer inspects and replays the recorded trace and verifies its integrity. Playback is read-only and never re-executes side effects. Optional narration is a later, separately consented, trace-grounded text summary—not a decision or part of the signed record.

**One-line pitch:** "See what your AI application actually did: trace every instrumented step, inspect the evidence, replay the recorded flow, and verify that the stored trace has not changed."

**Supported example domain:** the existing loan-recovery decision engine remains a synthetic example/domain pack. TrustChain's core trace contract and SDKs do not depend on loan-recovery fields or RBI policy.

## 2. Problem

AI application developers often cannot reconstruct what happened inside a run that spans model calls, retrieval, tools, and policy checks. Logs are fragmented, omit parent/child relationships, and are not designed for interactive, integrity-checkable replay. TrustChain provides explicit passive instrumentation, a local-first event record, a navigable recorded playback, and a verification result that is honest about partial capture. It does not decide whether the application's behavior was correct, and it does not claim to observe events the developer did not instrument.

The original loan-recovery scenario remains available as a clearly synthetic example; it is not the product's required domain or its rule corpus.

## 3. Goals and non-goals

**Goals (what success looks like):**
1. Let a developer explicitly capture a run from an existing TypeScript or Python AI application without changing its return values, exceptions, or policy behavior.
2. Inspect ordered events, parent-child relationships, captured evidence, errors, provider/model metadata, and measured latency/token fields.
3. Navigate and play back recorded events interactively without re-running side effects; verify integrity while clearly separating integrity from capture completeness and correctness.
4. Default to local/self-hosted storage, metadata-only capture, redaction before persistence, and no automatic external calls.
5. Preserve existing decision and policy-enforced agent-run APIs, signed records, SDK behavior, MCP tools, CLI semantics, and viewer deep links.
6. Keep the 6 Dec 2026, noon-IST submission target visible; all demo data is synthetic.

**Non-goals (initial release):**
- Zero-configuration introspection, support for every framework/provider, or a hosted multi-tenant service.
- Re-execution or sandboxed reruns of tools/model calls during playback.
- Automatic LLM narration, TTS, or any narration that makes decisions, scores, or claims root-cause certainty.
- Making generic trace capture a policy gate; the LLM never decides, blocks, approves, or scores.
- Real bank/borrower data or claims that trace integrity proves application correctness or complete instrumentation.

## 4. Requirements from the problem statement (all 11, mapped to features)

| # | PS requirement | Feature | § |
|---|---|---|---|
| 1 | Identify evidence | Evidence graph | §6.1 |
| 2 | Track provenance (where each fact came from) | Evidence graph (source + timestamp + trust tier on every fact) | §6.1 |
| 3 | Detect conflicting evidence | Conflict detector, 4 deterministic checks | §6.3 |
| 4 | Estimate confidence | Confidence engine (rule prior + Beta-Binomial posterior) | §6.4 |
| 5 | Identify missing information | `missing_fields` in the confidence block | §6.4 |
| 6 | Generate a machine-readable decision trace | 7-key trace JSON, exported at `GET /trace/{id}.json` | §6.6 |
| 7 | Compare predicted vs actual outcome | Outcome feedback loop | §6.7 |
| 8 | Update future decision confidence | Beta-Binomial bucket update on every recorded outcome | §6.7 |
| 9 | Decision engine + evidence graph + confidence mechanism + audit trail | The whole system | §5, §7 |
| 10 | Outcome feedback | Outcome feedback loop | §6.7 |
| 11 | Error attribution | Attribution module | §6.8 |

## 5. Users and stakeholders

| Who | What they need from TrustChain |
|---|---|
| **AI application developer** | A small explicit integration, understandable trace events, reliable local/self-hosted capture, and actionable integrity/capture status. |
| **On-call engineer / incident responder** | Navigate an actual recorded run, inspect errors and parent calls, and replay it without repeating side effects. |
| **Engineering lead / auditor** | A portable trace and precise verification claims; clear visibility into what was and was not captured. |
| **Hackathon judges (7–13 Dec)** | A working system, a 5-min proof, real measured numbers, and a runnable repository; the legacy synthetic decision flow remains available as a demo. |
| **Existing loan-recovery demo users** | Unchanged decision, policy, outcome, and trace behavior; all example data remains synthetic. |

## 6. Functional requirements

### 6.0 Core product — generic trace debugger

These are the product's primary requirements. They are additive to the current decision/agent-run surfaces, not a replacement for them.

1. **Explicit passive capture:** TypeScript and Python SDKs expose generic/manual trace and span APIs. Capture does not call TrustChain policy gates, mutate an application decision, replace its return value, or swallow its exception.
2. **Portable event contract:** `trustchain.debug.v1` records app/project identity, time, ordered events, parent links, kind/name/status, optional provider/model and measured telemetry, and explicitly opt-in redacted content.
3. **Safe persistence:** local/self-hosted by default; metadata-only by default; known secrets are redacted before persistence; SDK capture/network errors fail open and mark capture partial when possible. No provider calls happen automatically.
4. **Read-only replay:** developers can list/select traces, step and play through recorded events, inspect details, and navigate to failures. Playback never re-executes tools, models, or policy.
5. **Honest integrity:** verification detects changes, gaps, and truncation in stored signed records. The UI separately shows capture completeness and does not claim that integrity proves correct behavior or complete instrumentation.
6. **Compatibility:** current decision traces, policy-enforced agent runs, MCP, CLI replay, SDK methods, response schemas, and existing viewer URLs remain unchanged.
7. **Optional narration (later increment):** on-demand, source-event-cited text only, with an exact-content preview and explicit per-trace consent before external transmission. It is labeled AI-generated, does not alter signed events, and does not make decisions or scores. TTS is excluded.

**Acceptance:** synthetic TypeScript and Python applications create a generic trace; stored event order and parent links are stable and idempotent; redaction/content opt-in and size limits are tested; the actual viewer can select, play, pause, seek, inspect, and verify a trace without network or side-effect calls; incomplete capture remains visibly partial; all legacy API/SDK/MCP/CLI/viewer regression suites pass.

The following F1–F12 requirements document the existing synthetic loan-recovery example and its compatibility surface. They do not make loan-recovery fields, RBI rules, or policy decisions prerequisites for generic trace capture.

### 6.1 F1 — Evidence graph
Every fact is a typed item: `{id, field, value, source, trust_tier, ts}`. Trust tiers: **Tier 1** = core loan ledger & payment gateway; **Tier 2** = settlement feed / consent ledger; **Tier 3** = agent CRM note; **Tier 4** = borrower self-report / chat text. A dedicated `consent_ledger` table makes missing consent a first-class provenance node, not a boolean.
**Acceptance:** one case loads with 4+ evidence items from 3+ sources, each with source + timestamp + tier.

### 6.2 F2 — Rule-based scorer
Transparent rules over missed EMIs, DPD, exposure, prior partial payments, contact history. Returns a risk band + reason codes (e.g. `2_missed_emis`, `prior_partial_pay`). No ML, no training, no accuracy claims. (Deliberate: training a model on 50 synthetic cases would be fake ML.)
**Acceptance:** every decision carries scorer reason codes in its trace; the rules are readable in one file.

### 6.3 F3 — Conflict detector (4 deterministic checks, no LLM)
1. **Source-authority hierarchy:** two nodes disagreeing on one field → both kept, tagged `CONFLICTING`, tier delta attached.
2. **Settlement-lag window:** "says paid, ledger says unpaid" inside 4 hours with `ledger_sync_ts < claim_ts` → `PENDING_SETTLEMENT` (soft pause, re-check in 4h), not a hard contradiction.
3. **Field-level delta tolerance:** balance diff < ₹10 or < 1% → `MINOR_DRIFT` (−5 confidence); ≥ ₹10 or > 1% → `BALANCE_MISMATCH` (−20, block automated demand notices).
4. **Consent & distress cross-check:** agent note mentions hospital/bereavement while CRM status is `ACTIVE_FOLLOWUP` → `DISTRESS_OVERRIDE`.
**Acceptance:** the conflict demo case produces exactly one `ledger_vs_note` conflict; a ₹5 balance diff produces `MINOR_DRIFT` only.

### 6.4 F4 — Confidence engine
Rule-based prior + Beta-Binomial posterior. `C_prior = 100 × (0.35·Completeness + 0.40·Agreement + 0.25·Freshness) − Disagreement_Penalty`. A 0.85 signal vs a 0.15 signal triggers a disagreement penalty and routes to human review — never averages to a fake 0.50. Posterior per persona-action bucket: `(α₀ + successes) / (α₀ + β₀ + total_outcomes)`, prior strength α₀ + β₀ = 4. `C_final = round(0.60·C_prior + 0.40·(100 × Beta_Posterior))`. Routing: ≥ 75 ACT; 50–74 VERIFY / NUDGE; < 50 or any conflict → ESCALATE HUMAN. Never the LLM's self-reported confidence. Reports a Brier score (mean `(p − y)²`) and a 3-bin reliability table (Low 0–50% / Medium 50–75% / High 75–100%).
**Acceptance:** Meera's conflict case scores ~62% (medium) and routes to verify+nudge; after 20 replayed outcomes the calibration table shows prior vs posterior.

### 6.5 F5 — Policy mask (RBI provisions and internal controls)
Deterministic controls run BEFORE any action executes. The supported RBI-cited checks are the 08:00–19:00 IST contact window (`454Y(4)`) and at-least-one-day notice before a first in-person visit (`454L`). Borrower DND, a weekly contact cap, and an active-grievance pause are internal product policies, recorded with `INTERNAL/...` IDs and never presented as RBI mandates. The trace preserves this distinction.
**Acceptance:** a 21:00 call proposal returns `blocked: true` with rule `RBI/2026-27/223:454Y(4)` in under 200 ms with no LLM call.

### 6.6 F6 — Decision trace (7-key JSON + HMAC chain)
One JSON object per decision with exactly 7 top-level keys: `trace_id, borrower_id, schema_version ("trustchain.v1"), evidence[], conflicts[], confidence{prior, posterior, band, missing_fields, route}, policy_check{proposed_action, blocked, final_action, rule_ids[], citation_gate_passed}, reasoning_path{scorer_reason_codes[], llm_summary, cited_rules[], gate_result, refusal_rule_ids[], retrieval{mode, sparse_top[], dense_top[], fused_top[], reranked_top[], scores{}}}, outcome{predicted, actual, brier_error, attributed_node}, telemetry{model, prompt_tokens, completion_tokens, e2e_ms}, integrity{prev_hash, hmac_sha256, verified}`. Exported at `GET /trace/{id}.json`. Every entry is HMAC-SHA256-chained (key from env var `TRUSTCHAIN_HMAC_KEY`, never in the repo), plus a `head_hash` anchor check that catches a deleted trailing row, not just an edited one.
**Acceptance:** `GET /trace/{id}.json` returns a complete trace; editing one SQLite row makes verification fail and name the exact block; deleting the last row also fails.

### 6.7 F7 — Outcome feedback loop
After the real outcome is known (paid / promise broken / dispute upheld), record it against the prediction, update the persona bucket's Beta-Binomial counts, and recompute the calibration table.
**Acceptance:** feeding Meera's morning payment visibly moves her persona bucket's confidence up on the calibration table.

### 6.8 F8 — Error attribution (~40 lines)
When an outcome misses the prediction: (a) a conflicting evidence node from an unverified Tier-3/4 source gets priority; (b) otherwise, a node older than its field freshness TTL is tagged `STALE_SIGNAL`; (c) otherwise, perform one-pass counterfactual ablation on the deterministic scorer and choose the input whose neutralization shifts the prediction most toward the actual outcome. Resolve ties deterministically. Log `attributed_node` and the reason. Source reliability is derived from verified signed outcome events for the attributed evidence source; scorer-input attributions do not identify or penalize a source. Attribution is a heuristic, not causal proof.
**Acceptance:** a wrong prediction names one `attributed_node` in its trace.

### 6.9 F9 — Citation gate + message drafting
Groq is the selected online provider for the SNH-AI-05 draft path (`GROQ_API_KEY`; optional model override `TRUSTCHAIN_CLOUD_MODEL`). In JSON mode it returns `{message_text, cited_rule_ids, reasoning_summary}`. The selected provider is configurable with `TRUSTCHAIN_LLM_PROVIDER`; Ollama remains an optional local provider. Before any message leaves, deterministic checks require (a) every cited ID to be a non-empty subset of the rule IDs RAG actually retrieved for that turn and (b) no unauthorized financial commitment (including `waive|waiver|forgive|zero interest` (including “interest rate will be zero percent”), `settle for 30%`, numeric or worded percentages such as `30 percent` / `thirty percent` / `per cent`, reducing or offering/applying/giving/granting a percentage reduction or discount, or accepting a stated percentage of the balance/amount/dues/principal) unless a Tier-1 `approved_waiver_token` exists in the evidence graph. Fail either → hard-refuse, log `CITATION_GATE_REFUSED`, and use the pre-approved compliant template; waiver claims route to human review. Provider/model and provider-reported token usage are recorded; missing usage remains unavailable, not zero. Provider failure uses the deterministic template without changing the deterministic decision. External-provider requests may contain synthetic case summaries and retrieved public rule text; never send real borrower data.
**Acceptance:** a 30% waiver request gets `REFUSED: UNGROUNDED_WAIVER_CLAIM` in < 2 ms of gate time, routed to a human credit officer.

### 6.10 F10 — Trace viewer (the entire frontend)
One static HTML page served by FastAPI. A timeline, in order: decision → evidence list with sources → conflict flag → confidence meter → policy checks → trace JSON → outcome comparison. Plain words, readable by a non-technical judge. No Electron, no React.
**Acceptance:** a judge follows the whole Meera story on one screen without explanation.

### 6.11 F11 — Demo data
`scripts/seed.py` generates 50 base cases + 9 hand-built synthetic fixtures (clean, conflict, after-hours, insurance, waiver, drift, settlement-lag, distress, and consent cases) + 20 replay cases with synthetic known outcomes (paid / no response / promise broken / dispute upheld) across personas. All are labelled synthetic; no real borrower or bank data is used.
**Acceptance:** `seed` builds all of it; the 20-case replay produces a non-empty calibration table.

### 6.12 F12 — Benchmark, delivery, tests
`scripts/bench_scenarios.py` records provider/model, provider-reported token usage, measured request and per-stage timings, and TrustChain server RSS when the process can be identified. Run three synthetic scenarios: (1) after-hours policy block with no LLM call; (2) morning nudge through Groq when configured; (3) conflict + waiver/gate path. Do not pre-fill expected latency, token, or memory values. Bound generated output with a provider-supported token limit; hosted-provider memory is unavailable. `demo.sh` runs the synthetic golden path. Focused tests cover conflict, policy block, refusal, trace export/integrity, tamper detection, outcome calibration, attribution precedence, and provider usage/fallback.
**Acceptance:** real measured numbers go into the PPT (no modelled numbers survive); `demo.sh` runs end to end; `pytest` passes.

## 7. System architecture

**Core debugger path:** a TypeScript/Python application explicitly records a run through passive spans → local/self-hosted generic trace storage → read-only inspection and playback → integrity verification. It does not call an LLM or a policy gate by default. Optional narration is separate and consent-gated. `apps/rbi-rag-chatbot/` is an independently runnable fictional reference app over public RBI text; it integrates only through the public Python SDK/API and is not a TrustChain server dependency.

**Legacy decision-engine principle:** deterministic-first. Evidence, conflicts, confidence, policy mask, and the ledger are deterministic Python + SQLite. The LLM drafts text only — it never decides, blocks, approves, or scores.

**Legacy decision data flow (6 stages, in order):**
1. Evidence graph → 2. Conflict detector → 3. Confidence engine → 4. Policy mask (hard block) → 5. Citation-gated LLM drafting → 6. HMAC-chained trace ledger → (later) outcome feedback + error attribution.

**Tech stack:**

| Layer | Choice |
|---|---|
| Language | Python 3.12, `uv` |
| Web framework | FastAPI (single `app/main.py`) |
| Database | SQLite (WAL mode), stdlib `sqlite3` — no ORM, no Alembic, no Postgres |
| Scorer | Rule-based, reason codes |
| Policy mask | Deterministic rules |
| Audit ledger | HMAC-SHA256 hash chain + `head_hash` anchor (key from env var) |
| RAG / rules | Hybrid retrieval over `data/rbi_guidelines.json` (26 verified RBI rules): FastEmbed dense + `bm25s` sparse + reciprocal rank fusion; FlashRank cross-encoder + deterministic policy reranker; keyword fallback if a model download fails |
| LLM | Groq is the selected online provider; optional local Ollama; deterministic template fallback. Provider preference is controlled by `TRUSTCHAIN_LLM_PROVIDER`; `TRUSTCHAIN_CLOUD_MODEL` overrides the online model. The LLM drafts text only and never decides or scores. |
| Frontend | One static HTML file served by FastAPI |
| Tests | pytest, 6 core tests + retrieval tests |
| Repo | New public GitHub repo `trustchain-ai`, fresh commits 2–6 Dec |

**Repo layout:**
```text
repository/
├── apps/rbi-rag-chatbot/       # isolated local reference app, tests, run docs, public-corpus copy
├── trustchain/
│   ├── server/                 # FastAPI server, viewer, legacy compatibility routes, tests
│   └── packages/
│       ├── sdk-ts/             # TypeScript SDK
│       └── sdk-py/             # Python SDK
├── requirements/               # canonical PRD, public RBI corpus, context
└── docs/                       # API, schema, ADRs, acceptance, submission docs
```

**API endpoints:**
- `POST /api/v1/decisions/run` `{case_id, proposed_action, context_time}` → decision + `trace_id`
- `GET /api/v1/trace/{trace_id}.json` → the 7-key trace
- `GET /api/v1/trace/{trace_id}/verify` → chain verification result
- `POST /api/v1/outcomes` `{trace_id, actual}` → records outcome, updates confidence
- `GET /api/v1/cases/{id}` → case + evidence
- `GET /` → trace viewer · `GET /api/v1/health`

## 8. Data model

**Legacy decision tables (SQLite):** `cases`, `evidence_items`, `consent_ledger`, `traces`, `outcomes`, `calibration_buckets`, plus existing agent-run tables. Their contracts remain unchanged.

**Generic debugger tables (additive):** `debug_traces` and `debug_events`. `debug_traces` stores the signed immutable manifest, signed capture state, event count, and trace-local head anchor. `debug_events` stores ordered canonical event envelopes with parent references and HMAC links. These tables are independent of the legacy decision and agent-run chains; schema details and limits are locked in `docs/adr/0001-domain-agnostic-debug-traces.md`.

**Legacy evidence item:** `{id, field, value, source, trust_tier, ts}`. **Legacy decision trace:** the JSON in §6.6. **Legacy rule corpus:** `data/rbi_guidelines.json` — only for the optional synthetic loan-recovery example; generic trace capture has no rule corpus and must never invent rule IDs.

**Verified rule IDs (do not change):**
- 9 PM call block: **`RBI/2026-27/223:454Y(4)`** (08:00–19:00). Optionally also `454Z(4)`.
- `454Y(1)` = discuss dues ONLY with borrower/guarantor — never cite it for the time window.
- `454Y(6)` = avoid bereavement, medical emergencies, calamitous occasions, marriage functions.
- The waiver-authorization gate is an **internal demo policy**, recorded as `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED`; it is not an RBI citation. Cite `454Y(8)` only for prior approval and sender details on written communication, and `454Z(8)` only for false or misleading representations about debt or consequences.
- `454L` = 1-day notice before first visit. `454P` = call records kept 6 months.
- Circular `RBI/2026-27/223` is the commercial-banks version; NBFCs use `RBI/2026-27/230`.

## 9. Demo and video script (up to 5 minutes)

The primary demo is a **fictional local RAG chatbot instrumented with the domain-agnostic SDK**. The legacy loan-recovery and insurance workflows remain optional synthetic examples under the collapsed Examples group; they are not the product's default story.

1. **Show the developer's app (0:00–1:10):** run a synthetic question through `apps/rbi-rag-chatbot/`; show the source list and current `/api/health` retrieval mode. Narrate only the stages that actually ran (BM25, optional dense, RRF, optional reranker, context assembly, optional local generation/fallback).
2. **Show the SDK boundary (1:10–1:45):** point to explicit Python/TypeScript spans around existing work. TrustChain is a passive recorder; it does not call the provider or gate the answer. The public source text is real public RBI text; prompts and example interactions are synthetic.
3. **Inspect the trace (1:45–2:50):** in TrustChain Traces, select the chatbot trace, inspect stage ordering, measured durations/counts and any missing telemetry. Metadata-only is the default; prompt, passages, and answer are absent.
4. **Replay and verify (2:50–3:50):** step/play through recorded events, then verify the signed stored trace. State that replay does not re-execute work and HMAC integrity does not prove metric truth or capture completeness.
5. **Explain evaluation limits (3:50–4:30):** no context precision/recall or answer-faithfulness score is claimed without labeled data or a disclosed judge. Developer-added metrics are custom telemetry with explicit units/provenance.

Before recording, verify model availability and actual mode. The 4 Dec local verification captured a BM25-only chatbot trace; a separate one-query probe ran BM25+FlashRank. Dense retrieval and live Ollama generation were not verified. If those optional stages are enabled later, rerun the browser flow and update the evidence before describing them as active.

## 10. Differentiation and scope

TrustChain's current scope is explicit local capture, trace inspection, read-only replay, and integrity verification. It is not a feature-for-feature replacement for LangSmith or Langfuse: automatic framework instrumentation, hosted collaboration, evaluation judges, and built-in generic quality scores are not claimed. Developers can add their own measured telemetry and link offline evaluation runs through custom attributes.

The five-repository comparison recorded in the legacy decision-engine survey applies only to that optional synthetic workflow. If that historical claim is used, preserve the exact wording “the only one of the five surveyed that closes the loop”; do not generalize it to all observability platforms and never say “world's first”.

## 11. Non-functional requirements

- **Performance:** mask-hit decisions < 200 ms with no LLM call; full LLM decisions < 6 s worst case (`max_tokens` capped); runs on a standard 8 GB laptop, ~1.6–2.2 GB process RAM.
- **Privacy:** no borrower data leaves the machine; no cloud calls in the default path; no API keys; no secrets in the repo.
- **Honesty:** never invent accuracy, latency, token, or RAM numbers — measure them or leave the line blank. Never claim "guaranteed compliant", "world's first", or real bank data. The LLM's self-reported confidence is never used.
- **Reliability:** `demo.sh` runs the golden path end to end; the 6 tests pass; the repo freezes Sat night, zero code changes on Sunday.

## 12. Originality and disclosure

100% built 2–6 Dec 2026 in the `trustchain-ai` repo — no prior codebase reused, no disclosure of reused foundation needed. AI tools (coding agent) used with disclosure; the builder can explain every implementation. The PPT AI checklist must name only the provider/model active in the final recording. Groq is the selected online provider for F9; Ollama is optional local. Identify the public RBI rule corpus and synthetic demo inputs separately; no fine-tuning is claimed. Keep the direct provider-adapter smoke distinct from the separate chatbot call and from end-to-end F9 verification.

## 13. Grading (official SNH rules, verified live 2 Dec 2026)

Technical Implementation **25%**, Innovation & Originality **20%**, Problem Solving & Impact **20%**, User Experience **15%**, Scalability & Feasibility **10%**, Presentation & Demonstration **10%**. Evaluation 7–13 Dec, winners 14 Dec. Rules: "merely presenting an idea without a functional implementation may receive limited consideration" — the working demo is a gate, not a bonus.

**Focus order:** Technical (build) → Innovation (rival table + second domain) → UX (viewer) → Presentation (video + PPT) → Impact (framing) → Scalability (one slide). Never spend a Scalability hour while a Technical or UX hour is undone.

## 14. Timeline and milestones

- **Wed 2 Dec (tonight, late):** repo + skeleton (FastAPI + schema + seed) + Ollama install (30-min box) + `evidence.py` + `trace.py` + 3 demo cases seeded.
- **Thu 3 Dec:** `scorer.py` + `conflicts.py` + `confidence.py` + `citation_gate.py` working. (Morning split: CodeAstra Round 1 PDF — PS drops 09:00, PDF due Fri 06:00.)
- **Fri 4 Dec:** `attribution.py` + viewer + `bench_scenarios.py` real measurements + second-domain case.
- **Sat 5 Dec:** PPT (official SNH format, real numbers, rival table, AI checklist) + video (< 5 min) + README + `demo.sh`. Freeze repo at night.
- **Sun 6 Dec:** no code. Submit by morning/afternoon; verify every link opens in an incognito window.

**Cut order if behind:** attribution → second-domain proof → 20-case replay down to 8–10 cases → viewer polish. **Never cut:** trace JSON, conflict demo, tamper check, video.

## 15. Risks and mitigations

| Risk | Mitigation |
|---|---|
| No reused code — skeleton must run by tonight or Thursday slips | Skeleton first (Step 1), before any TrustChain logic; health endpoint is the gate. |
| Ollama install fails | 30-min box, then templates. Engine works either way — the LLM only writes text. |
| A judge asks "where's the ML?" | The PS asks for a decision engine, confidence, and attribution — and training on 50 synthetic cases would be fake. One PPT slide says so. |
| Scope: 12 features in 4 days from zero | Cut order in §14 is not optional — use it the moment a day slips. |
| CodeAstra clash on Thu morning | Expect reduced hours Thu; conflicts + confidence are the Thu deliverables, attribution can slip to Fri. |

## 16. Decisions log

| Date | Decision | Why |
|---|---|---|
| 1 Dec | PS picked: SNH-AI-05 TrustChain AI | Matches the RecoverIQ/RBI work already done; full-loop differentiation vs rivals. |
| 2 Dec 01:45 | Research complete; deep research file delivered | Deterministic-first architecture, Beta-Binomial, 7-key trace, 4 conflict checks, citation gate. |
| 2 Dec 02:01 | **RecoverIQ dropped; fresh slate** | Cleaner originality, simpler build (no monorepo trim); costs ~1 day of reused code. |
| 2 Dec 02:01 | Rule-based scorer, not LightGBM | Training on synthetic data is fake ML; transparent rules are defensible. |
| 2 Dec 02:01 | SQLite via stdlib `sqlite3`, no ORM | Schema is 6 tables; an ORM costs more time than it saves. |
| 2 Dec 02:01 | Ollama primary (30-min box); llama.cpp+GBNF fallback; templates last | Initial provider plan; superseded by the 5 Dec provider direction below. |
| 2 Dec 02:01 | HMAC-SHA256 chain, key from env | Per the research; fresh slate has no SHA-256 constraint to keep. |
| 5 Dec | Groq selected online for F9; Ollama optional local; deterministic template fallback | Provider direction aligned with the implemented configuration. The direct adapter smoke is not full end-to-end F9 verification. |
| 2 Dec 02:01 | Rule ID corrected: `454Y(4)` not `454Y(1)` | Verified against the primary RBI circular text. |
| 2 Dec 02:05 | Original demo domain is loan recovery | Retained as a synthetic example and compatibility surface; not the generic product's required domain. |
| 3 Dec | Product direction is domain-agnostic AI trace debugger | Explicit passive SDK capture, recorded interactive replay, integrity verification, local/self-hosted default, and optional consented narration; see `docs/adr/0001-domain-agnostic-debug-traces.md`. Existing decision and agent-run contracts remain unchanged. |
