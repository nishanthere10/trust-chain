# Build TrustChain AI Deterministic-First, Then Constrain the 1.5B Model

*Deep technical research and a 5-day execution blueprint for SNH-AI-05 (2–6 Dec 2026), answering all seven architecture questions and anchoring the demo in RBI’s 1 January 2027 recovery-agent enforcement deadline.*

> **Core Direction:** Keep evidence provenance, conflict detection, confidence scoring, policy masking, and tamper-evident logging 100% deterministic in Python and SQLite. Restrict `Qwen2.5-1.5B-Instruct Q4_K_M` strictly to grammar-constrained reasoning and message drafting behind a deterministic RBI rule-ID gate. This eliminates small-sample ML overfitting, caps blocked-call latency under 200 ms, keeps full LLM traces under 5 seconds on an 8 GB CPU-only laptop, and claims clear white space over every open-source lending audit repository.

## Key Engineering Baseline

| Metric | Target / Choice | Why It Matters |
| :--- | :--- | :--- |
| Confidence Calibration | **Beta-Binomial Online Posterior** | Replaces isotonic regression, which scikit-learn explicitly warns overfits below 1,000 samples. |
| Local Model Footprint | **~0.99 GB (Q4_K_M GGUF)** | `Qwen2.5-1.5B-Instruct Q4_K_M` decodes at ~12–15 tok/s under GBNF grammar on an 8-thread CPU. |
| Regulatory Urgency | **30 Days to Enforcement** | RBI’s 6 Aug 2026 recovery-agent amendment directions take effect on 1 Jan 2027 (08:00–19:00 rule). |
| Trace Contract | **7-Key Hybrid JSON** | Fuses W3C PROV-O source lineage with OpenTelemetry GenAI span timing and HMAC-SHA256 chaining. |

**Six-Stage Execution Flow:**
1. **Evidence Graph** (typed facts with source, timestamp, and trust tier)
2. **Deterministic Conflict Detector** (4 pure-Python checks)
3. **Confidence Engine** (Rule-based prior + Beta-Binomial outcome update)
4. **Hard RBI Policy Mask** (blocks illegal actions before execution)
5. **GBNF-Constrained Qwen2.5-1.5B + Rule-ID Citation Gate** (refuses ungrounded waivers/claims)
6. **HMAC-SHA256 Hash-Chained Trace Ledger** (feeds post-decision outcomes and error attribution back into confidence weights)

---

## Q1. Rule-Based Priors Plus Beta-Binomial Updates Beat Isotonic Regression at n = 20

The [scikit-learn CalibratedClassifierCV documentation](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibratedClassifierCV.html) is explicit: isotonic regression is non-parametric and is not recommended when the number of calibration samples is too low (`<< 1000`) because it tends to overfit ([Probability Calibration Guide](https://scikit-learn.org/stable/modules/calibration.html)). On 20 replayed loan-recovery cases, isotonic regression fits a jagged step function that memorizes noise—collapsing adjacent probabilities to 0% or 100% and failing immediately if a technical judge asks about out-of-sample reliability.

Even Platt (sigmoid) scaling struggles to learn stable slope and intercept parameters when split across borrower personas with only 4–7 samples per bucket. The most defensible architecture for a 5-day, CPU-only build is a **two-stage hybrid**: compute a deterministic structural confidence prior from observable evidence quality, then update each persona-action bucket online using a **Beta-Binomial posterior** as real payment outcomes arrive.

### Why Judges Trust This Formula

- **Zero LLM self-confidence:** Iterative self-improvement makes LLMs systematically overconfident ([Huang et al., 2025, arXiv 2504.02902](https://antarctic-labs.com/tower-of-babel/library/arxiv-2504-02902)), so confidence must come from external signals.
- **Disagreement never averages out:** Borrow the disagreement penalty from [Provenance Guard](https://github.com/ChinoUkaegbu/ai201-project4-provenance-guard)—a 0.85 signal vs. a 0.15 signal triggers an explicit penalty and routes to human review instead of averaging to a fake 0.50.
- **Honest small-sample metrics:** Report the **Brier score** (mean squared error `(p - y)²`; [The Forecasting Machine](https://www.theforecastingmachine.com/blog/brier-score-calibration-forecast-accuracy)) alongside a 3-bin Reliability Table (**Low** 0–50%, **Medium** 50–75%, **High** 75–100%).

### Exact Scoring & Routing Formula

```text
C_prior = 100 × (0.35·Completeness + 0.40·Agreement + 0.25·Freshness) − Disagreement_Penalty
Beta_Posterior(bucket) = (α₀ + successes) / (α₀ + β₀ + total_outcomes)   [with prior strength α₀ + β₀ = 4]
C_final = round(0.60·C_prior + 0.40·(100 × Beta_Posterior))

Routing:
  C_final ≥ 75                     → ACT
  50 ≤ C_final < 75                → VERIFY / NUDGE
  C_final < 50 or Conflict Present → ESCALATE HUMAN
```

---

## Q2. A 7-Key Hybrid Schema Combines W3C PROV-O Lineage With OpenTelemetry Span Timing

None of the four reference schemas fits SNH-AI-05 out of the box. [W3C PROV-O](https://www.w3.org/TR/prov-o/) and [PROV-JSONLD](https://www.w3.org/submissions/2024/SUBM-prov-jsonld-20240825/) give you regulator-recognized lineage primitives (`Entity`, `Activity`, `Agent`, `wasDerivedFrom`) but are verbose RDF graphs with no native fields for conflicts, policy masks, or latency. [OpenTelemetry GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) standardize span timing and token usage (`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`; [Decagon](https://decagon.ai/glossary/what-are-opentelemetry-genai-semantic-conventions)), but trace model execution rather than decision governance. [Semantica](https://github.com/semantica-agi/semantica) models decisions as first-class graph objects with conflict flags, while [Verdict](https://github.com/bingdongni/verdict) adds exportable JSON trails—both carry graph or multi-agent overhead you cannot afford in 5 days.

| Standard / Framework | Strength to Adopt | What to Skip for 5-Day Build | Role in `decision_trace.json` |
| :--- | :--- | :--- | :--- |
| [W3C PROV-O / JSONLD](https://www.w3.org/submissions/2024/SUBM-prov-jsonld-20240825/) | Source provenance (`source`, `timestamp`, `used`) accepted by auditors. | Full OWL2/RDF ontology boilerplate and JSON-LD `@context` nesting. | `evidence[]` node attributes and parent lineage IDs. |
| [OTel GenAI SemConv](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) | Standardized span durations, model ID, input/output token counts. | Full OTLP collector, Docker daemon, and distributed trace exporter. | `telemetry` block (latency per stage + token metrics for SNH). |
| [Semantica](https://github.com/semantica-agi/semantica) | First-class decision object, explicit conflict flags before merge, hash-chained audit history. | Neo4j/RDF triple stores, Rete/Datalog engines, SHACL ontology editors. | `conflicts[]` array + SQLite-backed immutable ledger rows. |
| [Verdict](https://github.com/bingdongni/verdict) | Self-contained queryable JSON export and post-decision consistency checks. | Multi-agent debate/Bayesian voting protocols (too slow on CPU). | One-click `GET /trace/{id}.json` export + integrity verifier. |

### Minimal 7-Key `decision_trace.json` Contract (SQLite + Exportable JSON)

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
  "confidence": {
    "prior": 62,
    "posterior": 64,
    "band": "medium",
    "missing_fields": ["after_hours_consent"],
    "route": "verify_and_nudge"
  },
  "policy_check": {
    "proposed_action": "outbound_call_2100",
    "blocked": true,
    "final_action": "schedule_whatsapp_0900",
    "rule_ids": ["RBI/2026-27/223:454Y(1)"],
    "citation_gate_passed": true
  },
  "reasoning_path": {
    "scorer_reason_codes": ["2_missed_emis", "prior_partial_pay"],
    "llm_summary": "...",
    "cited_rules": ["RBI/2026-27/223:454Y(1)"]
  },
  "outcome": {
    "predicted": "pay_within_48h",
    "actual": "paid_via_link",
    "brier_error": 0.1296,
    "attributed_node": null
  },
  "telemetry": {
    "model": "qwen2.5-1.5b-q4_k_m",
    "prompt_tokens": 412,
    "completion_tokens": 58,
    "e2e_ms": 4180
  },
  "integrity": {
    "prev_hash": "a9f1...",
    "hmac_sha256": "8c3e...",
    "verified": true
  }
}
```

---

## Q3. Four Deterministic Checks Catch Ledger-vs-Borrower Conflicts Without an LLM

Running an LLM to detect factual contradictions is slow, non-deterministic, and risks hallucinating false agreements. Borrowing from database reconciliation ([Oracle Auto-CDR](https://docs.oracle.com/en/middleware/goldengate/core/19.1/ggcab/latest-timestamp-conflict-detection-and-resolution.html) and [AWS delta-reconciliation patterns](https://aws.amazon.com/blogs/database/implement-automatic-conflict-detection-and-resolution-for-oracle-goldengate-bi-directional-replication-between-amazon-rds-for-oracle-databases/)) and truth-maintenance tiers in [Semantica](https://ai.miraheze.org/wiki/Semantica), four pure-Python rules over typed evidence nodes cover every loan-recovery contradiction cleanly in under 5 milliseconds:

1. **Source Authority Hierarchy (Trust Tiers):** Assign every evidence source a fixed reliability rank: **Tier 1** = Core Loan Ledger & Payment Gateway (NPCI/UPI webhook); **Tier 2** = Bank Settlement Feed / Consent Ledger; **Tier 3** = Collection Agent CRM Note; **Tier 4** = Borrower Self-Report / Chat Text. When two nodes disagree on the same entity field, never silently overwrite—preserve both nodes, tag the pair `CONFLICTING`, and attach the tier delta.
2. **Settlement-Lag Temporal Window:** Before flagging “borrower says paid, ledger says unpaid” as a hard contradiction, check `claim_ts` against `ledger_sync_ts`. If a borrower claims UPI/NEFT payment within the last **4 hours** (or NEFT T+1 window) and `ledger_sync_ts < claim_ts`, classify the conflict as `PENDING_SETTLEMENT` (soft pause, re-check in 4 hours) rather than `HARD_CONTRADICTION` (human escalation).
3. **Field-Level Delta Tolerance:** For numeric balance disagreements across two feeds (e.g., Core Banking vs. Collection CRM overdue balance), compute `abs(val_a - val_b)`. Differences under ₹10 (rounding/daily interest accrual) trigger `MINOR_DRIFT` with a 5-point confidence deduction; differences ≥ ₹10 or > 1% trigger `BALANCE_MISMATCH`, apply a 20-point disagreement penalty, and block automated demand notices until reconciled.
4. **Consent & Distress Cross-Check:** Cross-check every proposed outreach against missing or conflicting consent/distress flags. Under [RBI’s 2026–27 Amendment Directions](https://ituring.ai/rbi-recovery-agent-guidelines-compliance/) (clause `454Y(6)`), bereavement, medical emergencies, or marriage functions prohibit contact; if an agent note mentions “hospitalized” while the CRM status still reads `ACTIVE_FOLLOWUP`, flag a `DISTRESS_OVERRIDE` conflict immediately.

---

## Q5. GBNF Grammar Decoding Plus a Deterministic Rule-ID Gate Stops Hallucinated Waivers

Prompting a 1.5B model to “only cite real rules” fails under pressure—small models blend parametric memory with retrieved chunks ([learnwithparam RAG Grounding Guide](https://www.learnwithparam.com/blog/fact-checking-rag-grounding)). Guaranteeing 100% citation integrity on CPU requires a **two-layer deterministic defense** that takes less than 60 lines of Python and creates one of the strongest live demo moments in your video.

- **Layer 1 — `llama.cpp` GBNF Constrained Decoding:** Use [llama.cpp GBNF grammars](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) ([Safeguard.sh](https://safeguard.sh/resources/blog/constrain-local-model-output-with-gbnf-grammars)) to force `Qwen2.5-1.5B` to emit strictly valid JSON with three keys: `message_text`, `cited_rule_ids`, and `reasoning_summary`. Validate `cited_rule_ids` against only the exact rule IDs returned by FastEmbed RAG for that turn (seeded with real 6 August 2026 circulars: [`RBI/2026-27/223`](https://www.rbi.org.in/scripts/BS_CircularIndexDisplay.aspx?Id=13665), `454Y(1)`, `454Y(6)`, `454L`).
- **Layer 2 — Post-Generation Regex & Waiver Refusal Gate:** Following deterministic post-processing verification patterns ([arXiv 2512.12117](https://arxiv.org/html/2512.12117v1)), run two hard checks before any message leaves the engine: (1) every ID in `cited_rule_ids` must be a non-empty subset of `retrieved_rule_ids`, and (2) scan `message_text` with a regex guardrail for unauthorized financial commitments (`waive|waiver|forgive|zero interest|settle for \d+%`) unless a Tier-1 `approved_waiver_token` exists in the evidence graph. If either fails, **hard-refuse** the draft, log `CITATION_GATE_REFUSED` in the trace, and fall back to a pre-approved compliant template.

**How to demo the hallucinated-waiver refusal live (25 seconds):** Add a test case where a borrower asks, *"Can you waive my late fee and 30% of principal if I pay today?"* Show the raw model attempt proposing a fee waiver (or citing a fabricated rule like `RBI-WAIVER-99`), watch the Citation Gate intercept it in <2 ms, stamp `REFUSED: UNGROUNDED_WAIVER_CLAIM` in the trace viewer, and route the request to a human credit officer instead of sending an unauthorized promise.

---

## Q6. Measure Token Usage and Latency Across Three Scenarios on CPU-Only Hardware

Hackathon AI checklists that ask for “token usage for 2–3 scenarios” and “end-to-end latency” are testing whether you actually ran, instrumented, and budgeted your inference pipeline rather than guessing numbers on a slide. For a CPU-only `Qwen2.5-1.5B-Instruct Q4_K_M` setup (~0.99 GB GGUF file; [MachineLearningMastery, Nov 2026](https://machinelearningmastery.com/running-1-bit-llms-locally-a-practical-guide-to-bitnet-inference/)), published October 2026 benchmarks on an Intel i7-11800H (8 threads, `llama-cpp-python 0.3.36`) provide a realistic baseline ([Bahar SLM Hugging Face Card](https://huggingface.co/persuasivepost/bahar-qwen2.5-1.5b)): **~91 tok/s prompt evaluation**, **~30 tok/s unconstrained decode**, and **~12–15 tok/s with a GBNF grammar** (p50 ~4.0 seconds).

Instrument a single Python benchmark script (`scripts/bench_scenarios.py`) that logs exact metrics from `llama-cpp-python`’s `usage` dict, `time.perf_counter()` per stage, and `psutil.Process().memory_info().rss` across three distinct scenarios, then embed your real local measurements into your PPT and README:

| Scenario | LLM Tokens (In / Out) | Deterministic + RAG | Prefill (~91 tok/s) | GBNF Decode (~12–15 tok/s) | Expected E2E Latency |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 9 PM Call Block** (mask hit) | `0 / 0` (no LLM call) | ~180 ms | 0 ms | 0 ms | **~0.18 s** |
| **2. Compliant Morning Nudge** | `~410 / ~48` | ~120 ms | ~450 ms | ~3,530 ms | **~4.1 s** |
| **3. Conflict + Waiver Escalation** | `~500 / ~55` | ~150 ms | ~550 ms | ~4,000 ms | **~4.7 s** |

*Note: Keeping `max_tokens=80` ensures even worst-case CPU runs stay under 6 seconds and ~1.6–2.2 GB total process RAM. Replace these modeled baselines with your own local runs on Friday, 4 Dec.*

---

## Q7. No Open-Source Lending Repo Combines Conflict Detection, Outcome Calibration, and Error Attribution

A targeted search across GitHub for fintech and credit-decision audit repositories surfaces five strong open-source projects—several specifically targeting Indian lending and RBI/DPDP compliance. Every single one stops at either static explainability (SHAP + policy logs) or cryptographic governance primitives. None closes the loop with evidence conflict detection, post-decision outcome calibration, and signal-level error attribution.

| Repository | Domain & Stack | Audit & Policy Strength | Missing vs. SNH-AI-05 |
| :--- | :--- | :--- | :--- |
| [finserv-agent-audit](https://github.com/linus10x/finserv-agent-audit) | Regulated FSI agents (zero-dep Python) | DEFCON risk machine, sovereign veto, hash-chain + external anchor catching 4 tamper attacks. | No evidence conflict detection, no confidence calibration, no error attribution. |
| [ECR-Engine](https://github.com/AayushBeura/ECR-Engine) | India credit risk (FastAPI, LightGBM, SHAP, DiCE) | Monotonic LightGBM, SHAP reason codes, DPDP consent ledger, immutable `audit_log`. | Static origination scoring only; no conflict flags, no online outcome feedback loop. |
| [CredLens AI](https://github.com/mehakgoel20/credlens-ai) | Credit decisioning (FastAPI, ChromaDB, RAG) | Combines ML risk score with RAG policy retrieval, evidence verification, and audit logging. | No cryptographic hash chain, no outcome-grounded confidence updates or attribution. |
| [LoanGuard AI](https://github.com/himanshu-jadhav108/LoanGuard-AI) | Real-time loan approval (ML + 5-rule engine) | Policy override transparency when business guardrails override ML outputs. | No provenance graph, no multi-feed conflict detection, no tamper verification. |
| [SealVera](https://github.com/SealVera/sealvera-go/blob/main/README.md) | Regulated AI SDK (Go stdlib, SaaS dashboard) | Cryptographically hashed decision logs wrapping any LLM client with drift alerts. | Wrapper-level logging; does not enforce pre-decision policy masks or attribute errors. |
| **TrustChain AI (Ours)** | **India loan recovery (FastAPI, SQLite, Qwen 1.5B)** | **Pre-decision RBI mask + HMAC hash chain + GBNF citation gate + 100% local CPU.** | **Closes the full loop: conflict flags + Beta-Binomial outcome updates + error attribution.** |

**Two concrete ideas to borrow before Friday:**
1. From [finserv-agent-audit](https://github.com/linus10x/finserv-agent-audit), add a one-line `head_hash` export/anchor check so your tamper demo catches not just an in-place SQLite edit, but also a deleted trailing row (head truncation).
2. From [ECR-Engine](https://github.com/AayushBeura/ECR-Engine), keep a dedicated `consent_ledger` table for RBI after-hours consent so missing consent is a first-class provenance node rather than a hardcoded boolean.

---

## Q4 + Approach & Direction: Script Three Live Proof Moments to Win Technical 25% and Innovation 20%

Hackathon rubrics weight **Technical Implementation (25%)** and **Innovation (20%)** highest, and judges evaluate them ruthlessly: does the live system actually work without crashing, do multiple subsystems integrate cleanly, and does the demo prove a real mechanism rather than narrate slides ([Reskilll 2026](https://reskilll.com/blogs/what-hackathon-judges-look-for-complete-judging-criteria-breakdown-2026/); [Masai School 2026](https://www.masaischool.com/blog/how-to-win-an-ai-hackathon-in-2026-full-guide/))? For explainability projects, showing static SHAP charts or pretty JSON logs reads as *slideware*. Showing the engine **refuse an illegal action, reject a hallucinated waiver, detect database tampering, and visibly shift its own confidence after an outcome** reads as real engineering.

### The 5-Minute, 3-Beat Live Demo Arc

- **Beat 1 (0:45–2:00) — The 9 PM Call That Never Happened:** Meera’s 21:00 call is blocked deterministically by `RBI/2026-27/223` (`454Y(1)`), while her agent-note vs. payment-gateway conflict drops confidence to 62% (`medium`) and routes to a compliant morning WhatsApp nudge + human conflict queue.
- **Beat 2 (2:00–2:45) — Live Hallucinated-Waiver Refusal:** A borrower asks for a 30% principal/fee waiver; the Citation Gate intercepts the ungrounded claim in <2 ms, stamps `REFUSED: UNGROUNDED_WAIVER_CLAIM` in the trace viewer, and blocks the unauthorized promise.
- **Beat 3 (2:45–4:00) — Outcome Feedback + Tamper Red Alert:** Record Meera’s morning payment via the nudge link and watch her persona bucket’s Beta-Binomial confidence tick up on the calibration table. Then mutate one SQLite row via CLI and watch `verify_chain()` turn red and pinpoint the exact tampered block.

### Clean Error Attribution in 40 Lines of Python

Do not overcomplicate error attribution with causal graphs or Shapley permutations over LLM tokens. When an outcome misses (e.g., predicted `pay_within_48h`, actual `no_response`), score each evidence node in the trace by **directional surprise**:
1. Any node previously flagged in `conflicts[]` gets primary blame if the unverified Tier-3/4 source drove the optimistic score.
2. Any node older than its freshness TTL gets tagged `STALE_SIGNAL`.
3. Otherwise, run a 1-pass counterfactual ablation on the LightGBM feature vector—flip each feature to its median and name the single feature whose removal shifts the prediction most toward the actual outcome. Log `attributed_node` and decrement that source’s reliability weight.

### SNH §08 Disclosure & Originality Framing

Because SNH Rules §08 penalizes undisclosed prior work, include a crisp half-slide in your PPT titled **“Built 1–6 Dec vs. Reused Foundation”**: explicitly credit your earlier RecoverIQ engine for the FastAPI skeleton, LightGBM scorer, contextual bandit, and base hash-chain helper, and list the seven net-new TrustChain AI modules built during the 5-day window (Evidence Graph, 4-Rule Conflict Detector, Beta-Binomial Confidence Engine, 7-Key Trace Export, GBNF Citation Gate, Outcome Feedback Loop, and Counterfactual Error Attribution).

### 5-Day Execution & Strict Cut-Order Schedule

| Day | Primary Build Deliverables | Judging Weight Served | Strict Cut Order (If Behind) |
| :--- | :--- | :--- | :--- |
| **Wed 2 Dec** | Public GitHub repo, `evidence.py` (with `consent_ledger`), `trace.py` (7-key JSON + HMAC chain + head-hash check), seed `rbi_guidelines.json` with Aug 2026 circular IDs + 3 demo cases. | Technical 25% · Scalability 10% | Never cut trace JSON or tamper verifier. |
| **Thu 3 Dec** | `conflicts.py` (4 deterministic rules), `confidence.py` (rule prior + Beta-Binomial updater + 3-bin table), `citation_gate.py` (GBNF + waiver regex). Split morning for CodeAstra Round 1 PDF. | Innovation 20% · Technical 25% | Cut 20-case replay down to 8–10 seeded cases if CodeAstra takes longer. |
| **Fri 4 Dec** | `attribution.py` (conflict/staleness + LightGBM 1-feature ablation), Trace Viewer UI screen, run `bench_scenarios.py` to capture real CPU latency, tokens, and RAM. | UX 15% · Impact 20% | Cut dashboard styling polish first; keep attribution CLI/JSON if UI lags. |
| **Sat 5 Dec** | Official-format PPT with real benchmark numbers, calibration table, and §08 RecoverIQ disclosure; record crisp <5-min 3-beat demo video; clean README + `pytest` suite. | Presentation 10% · All criteria | Never cut the 3-beat video or live tamper check. |
| **Sun 6 Dec** | Submit via `snh.hiringspectov.com/submission/` by morning/afternoon; verify Drive PPT permissions, video link, and GitHub clone instructions in an incognito window. | Eligibility & Submission | Zero code changes on Sunday—freeze repo Saturday night. |

> “The old rules governed who the agent was. The new rules govern what happens, when it happens and whether you can prove it.”
> — [Trustt analysis of RBI’s 1 January 2027 recovery-agent rules](https://www.trustt.com/blog/rbi-recovery-agent-rules-2027/) (ideal opening framing for your PPT Problem slide).

---

## Sources

1. [scikit-learn 1.9.1 — CalibratedClassifierCV Documentation](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibratedClassifierCV.html)
2. [scikit-learn 1.9.1 — Probability Calibration Guide](https://scikit-learn.org/stable/modules/calibration.html)
3. [The Forecasting Machine — Brier Score and Calibration (Oct 2026)](https://www.theforecastingmachine.com/blog/brier-score-calibration-forecast-accuracy)
4. [Huang et al. — Calibration in Self-Improving LLMs (arXiv 2504.02902)](https://antarctic-labs.com/tower-of-babel/library/arxiv-2504-02902)
5. [Provenance Guard — Disagreement Penalty & Audit Log (GitHub)](https://github.com/ChinoUkaegbu/ai201-project4-provenance-guard)
6. [W3C — PROV-O: The PROV Ontology](https://www.w3.org/TR/prov-o/)
7. [W3C — The PROV-JSONLD Serialization (Aug 2024)](https://www.w3.org/submissions/2024/SUBM-prov-jsonld-20240825/)
8. [OpenTelemetry — GenAI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/)
9. [Decagon — OpenTelemetry GenAI Semantic Conventions Overview](https://decagon.ai/glossary/what-are-opentelemetry-genai-semantic-conventions)
10. [Semantica — Graph-Native Semantic Layer & Decision Provenance (GitHub)](https://github.com/semantica-agi/semantica)
11. [Semantica — Architecture & Truth-Maintenance Tiers (Nov 2026)](https://ai.miraheze.org/wiki/Semantica)
12. [Verdict — Multi-Agent Decision Reasoning & Audit Trail (GitHub)](https://github.com/bingdongni/verdict)
13. [Oracle — Latest Timestamp Conflict Detection and Resolution](https://docs.oracle.com/en/middleware/goldengate/core/19.1/ggcab/latest-timestamp-conflict-detection-and-resolution.html)
14. [AWS Database Blog — Timestamp & Delta Conflict Resolution for Financial Data](https://aws.amazon.com/blogs/database/implement-automatic-conflict-detection-and-resolution-for-oracle-goldengate-bi-directional-replication-between-amazon-rds-for-oracle-databases/)
15. [llama.cpp — GBNF Grammars Documentation (GitHub)](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)
16. [Safeguard.sh — Force Valid JSON with llama.cpp GBNF Grammars (Oct 2026)](https://safeguard.sh/resources/blog/constrain-local-model-output-with-gbnf-grammars)
17. [Citation-Grounded Verification via Regex Post-Processing (arXiv 2512.12117)](https://arxiv.org/html/2512.12117v1)
18. [learnwithparam — RAG Hallucination Detection & Claim Grounding (Mar 2026)](https://www.learnwithparam.com/blog/fact-checking-rag-grounding)
19. [Bahar SLM — Qwen2.5-1.5B-Instruct Q4_K_M CPU Benchmarks (Oct 2026, Hugging Face)](https://huggingface.co/persuasivepost/bahar-qwen2.5-1.5b)
20. [MachineLearningMastery — Local Qwen2.5-1.5B Q4_K_M Footprint & Benchmarking (Nov 2026)](https://machinelearningmastery.com/running-1-bit-llms-locally-a-practical-guide-to-bitnet-inference/)
21. [Reserve Bank of India — Circular RBI/2026-27/223 on Recovery Agents (6 Aug 2026)](https://www.rbi.org.in/scripts/BS_CircularIndexDisplay.aspx?Id=13665)
22. [iTuring — RBI Guidelines for Recovery Agents Effective 1 Jan 2027](https://ituring.ai/rbi-recovery-agent-guidelines-compliance/)
23. [Trustt — RBI Recovery Agent Rules from 1 January 2027 (Nov 2026)](https://www.trustt.com/blog/rbi-recovery-agent-rules-2027/)
24. [finserv-agent-audit — FSI Agent Governance & Tamper-Detecting Audit Chain (GitHub)](https://github.com/linus10x/finserv-agent-audit)
25. [ECR-Engine — Explainable Credit Risk Engine for India (GitHub)](https://github.com/AayushBeura/ECR-Engine)
26. [CredLens AI — Policy-Grounded Credit Decisioning System (GitHub)](https://github.com/mehakgoel20/credlens-ai)
27. [LoanGuard AI — Real-Time Loan Decision Engine with Explainability (GitHub)](https://github.com/himanshu-jadhav108/LoanGuard-AI)
28. [SealVera — Tamper-Evident Audit Trails for AI Agents (GitHub)](https://github.com/SealVera/sealvera-go/blob/main/README.md)
29. [Reskilll — What Hackathon Judges Look For in 2026](https://reskilll.com/blogs/what-hackathon-judges-look-for-complete-judging-criteria-breakdown-2026/)
30. [Masai School — How to Win an AI Hackathon in 2026](https://www.masaischool.com/blog/how-to-win-an-ai-hackathon-in-2026-full-guide/)
