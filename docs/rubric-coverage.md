# TrustChain AI — Rubric Coverage & Gap Audit

**Status:** audit of the doc set against the official SNH SpectoV 2026 rubric, the PRD's 12 features, and the problem statement's 11 requirements.
**Date:** 2 Dec 2026.
**Rule:** a row is only `READY` when a command can prove it. Everything else is `BUILD PENDING` or `BLOCKED`.

---

## 1. Official rubric

| Criterion | Weight | What the judge is scoring | Our proof | Status |
|---|---|---|---|---|
| Technical Implementation | **25 %** | Working system, integrated subsystems, real mechanism | FastAPI + SQLite + HMAC chain + 4 conflict checks + Beta-Binomial + citation gate; 6 tests; `demo.sh` | BUILD PENDING |
| Innovation & Originality | **20 %** | Novelty vs the five rivals; second-domain proof | Full-loop differentiation table; same engine on one insurance claim | BUILD PENDING |
| Problem Solving & Impact | **20 %** | Real problem, real rules, real user | RBI/2026-27/223, 26 verified rules, 1 Jan 2027 deadline, borrower protection | READY (rules corpus locked) |
| User Experience | **15 %** | Can a judge follow it without explanation? | One-page timeline, 9-point UX test, `frontend-design.md` | BUILD PENDING |
| Scalability & Feasibility | **10 %** | Can this ship beyond a demo? | Deterministic-first, local-only, 6-table SQLite, swap-to-Postgres seam | READY (one slide) |
| Presentation & Demonstration | **10 %** | Video + PPT quality | 3-beat script, 5-section PPT, AI checklist | BUILD PENDING |
| **Gate** | — | “Merely presenting an idea without a functional implementation may receive limited consideration.” | The working demo is the gate, not a bonus. | MUST SHIP |

**Focus order (PRD §13):** Technical → Innovation → UX → Presentation → Impact → Scalability. Never spend a Scalability hour while Technical or UX is undone.

---

## 2. Feature matrix (PRD F1–F12)

Commands assume `uv run` and a seeded DB. `$B` = `http://127.0.0.1:8000`.

| ID | Feature | PRD acceptance | Checkable command / test | Doc | Status |
|---|---|---|---|---|---|
| F1 | Evidence graph | 4+ items, 3+ sources, source + ts + tier | `curl $B/api/v1/cases/C-1042` → `len(evidence) >= 4`, `len({e.source}) >= 3`, every `trust_tier` in 1–4 | schema §4.2 | BUILD PENDING |
| F2 | Rule-based scorer | Every decision carries reason codes; rules readable in one file | `GET /trace/{id}.json` → `reasoning_path.scorer_reason_codes` non-empty; `app/domain/scorer.py` under 150 lines | techstack §1 | BUILD PENDING |
| F3 | Conflict detector | Conflict demo → exactly one `ledger_vs_note`; ₹5 diff → `MINOR_DRIFT` only | `pytest -k conflict`; `POST` the ₹5 case → `len(conflicts) == 1` and `flag == "MINOR_DRIFT"` | api §1 | BUILD PENDING |
| F4 | Confidence engine | Meera ≈ 62 % medium → `verify_and_nudge`; prior + Beta-Binomial posterior; **Brier + 3-bin table are V2** | `POST` Meera → `band == "medium"`, `route == "verify_and_nudge"`, `confidence.prior`, `confidence.posterior`, `confidence.final` present; `GET /calibration` returns structure (empty until outcomes) | api §8 | BUILD PENDING |
| F5 | Policy mask | 21:00 call → `blocked: true`, `454Y(4)`, < 200 ms, no LLM | `time curl -X POST …` → `blocked`, `rule_ids` contains `RBI/2026-27/223:454Y(4)`, `telemetry.model == "deterministic_template"` | techstack §3 | BUILD PENDING |
| F6 | Decision trace | 11-key export; edit a row → fail + name block; delete last → fail | `GET /trace/{id}.json`; `sqlite3` edit `payload_json` → `verify.verified == false`, `broken_at` set; delete head → `head_truncated` | schema §5/§6 | BUILD PENDING |
| F7 | Outcome feedback | Paid outcome moves Meera's bucket up (alpha/beta update) | Read bucket before/after `POST /outcomes` → `alpha_after == alpha_before + 1`, posterior increases; `GET /calibration` → bucket shows updated posterior | api §7/§8 | BUILD PENDING |
| F8 | Error attribution | **V2 (deferred per PRD cut order)** | **Cut for hackathon** — `attribution.py` not in Phase A | schema §4.5 | **CUT** |
| F9 | Citation gate | 30 % waiver → `REFUSED: UNGROUNDED_WAIVER_CLAIM`, < 2 ms gate, human | `pytest -k waiver`; response `policy.final_action == "human_review"`, `citation_gate_passed == false`, `citation_gate_result == "REFUSED: UNGROUNDED_WAIVER_CLAIM"`, `reasoning_path.refusal_rule_ids` contains `RBI/2026-27/223:454Y(8)` and `RBI/2026-27/223:454Z(8)` | api §4 | BUILD PENDING |
| F10 | Trace viewer | Judge follows Meera on one screen, no explanation | `frontend-design.md` §8 nine-point checklist, manual | frontend-design §8 | BUILD PENDING |
| F11 | Demo data | **79 cases** (50 base + 9 demo/fixture + 20 replay); calibration non-empty after replay | `uv run python scripts/seed.py`; `uv run python scripts/validate_seed.py`; `GET /calibration` non-empty | schema §7 | BUILD PENDING |
| F12 | Bench, delivery, tests | Real measured numbers; `demo.sh` end-to-end; `pytest` green | `bash demo.sh`; `uv run pytest`; `python scripts/bench_scenarios.py` | techstack §8 | BUILD PENDING |

---

## 3. Problem statement — 11 requirements

| # | Requirement | Feature | Proof | Status |
|---|---|---|---|---|
| 1 | Identify evidence | F1 | `GET /cases/{id}` evidence list | BUILD PENDING |
| 2 | Track provenance | F1 | every node has `source`, `ts`, `trust_tier` | BUILD PENDING |
| 3 | Detect conflicting evidence | F3 | 4 checks; conflict demo | BUILD PENDING |
| 4 | Estimate confidence | F4 | `confidence{prior, posterior, band}` | BUILD PENDING |
| 5 | Identify missing information | F4 | `missing_fields` | BUILD PENDING |
| 6 | Machine-readable decision trace | F6 | `GET /trace/{id}.json` | BUILD PENDING |
| 7 | Compare predicted vs actual | F7 | `outcome{predicted, actual}` | BUILD PENDING |
| 8 | Update future confidence | F7 | Beta-Binomial bucket update | BUILD PENDING |
| 9 | Engine + graph + confidence + audit | all | the system | BUILD PENDING |
| 10 | Outcome feedback | F7 | `POST /outcomes` | BUILD PENDING |
| 11 | Error attribution | F8 | `attributed_node` | BUILD PENDING |

All 11 are mapped. No requirement is orphaned.

---

## 4. AI checklist (PPT section 04 + checklist)

| Checklist item | Answer | Source |
|---|---|---|
| Models used | `Qwen2.5-1.5B-Instruct` (Ollama tag `qwen2.5:1.5b`); `BAAI/bge-small-en-v1.5` embeddings | techstack §3 |
| Model / provider | Ollama, **local**, CPU-only | techstack §3 |
| Dataset(s) | 79 synthetic, labelled cases; 26 verbatim RBI rules | schema §7 |
| Fine-tuning details | **None** | PRD §12 |
| Training time | **None** | PRD §12 |
| Token usage (2–3 scenarios) | Scenario 1: `0 / 0`; Scenario 2: measured; Scenario 3: measured | techstack §3; fill after Friday bench |
| End-to-end latency | Mask hit target < 200 ms; full target < 6 s; measured per scenario | techstack §8 |
| GPU + VRAM / memory | **No GPU.** Budget 1.6–2.2 GB total RAM; report the **measured** app RSS + Ollama RSS from `benchmark.md` (blank until measured) | techstack §8, benchmark.md |
| Embedding / vector DB | FastEmbed BGE-small 384-d; **in-memory NumPy cosine**, no vector DB | techstack §3 |
| RAG / agent / multimodal | RAG over the 26-rule corpus (bm25s + FastEmbed + RRF); **FlashRank + policy reranker are V2**; **no agent framework**; **no multimodal** | techstack §3 |
| Error attribution | **V2 (deferred per PRD cut order)** | PRD §14 cut order |

> Do not write modelled numbers. Every token/latency/RAM cell is copied from `bench_scenarios.py` output on the build machine.

---

## 5. Rival differentiation table (Innovation 20 %)

**Survey date: 1 Dec 2026.** Links and per-repo findings: `../requirements/04-deep-research.md` §rival survey (lines ~165–169). Reproduce the table only from that source — do not add a repo that was not read.

| Repo | Link | Hash chain | Conflict detection | Confidence calibration | Error attribution | Pre-decision mask | Outcome loop |
|---|---|---|---|---|---|---|---|
| finserv-agent-audit | github.com/linus10x/finserv-agent-audit | ✓ | ✗ | ✗ | ✗ | partial | ✗ |
| ECR-Engine | github.com/AayushBeura/ECR-Engine | partial | ✗ (SHAP only) | ✗ | ✗ | ✗ | ✗ |
| CredLens AI | github.com/mehakgoel20/credlens-ai | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| LoanGuard AI | github.com/himanshu-jadhav108/LoanGuard-AI | ✗ | ✗ | ✗ | ✗ | rules only | ✗ |
| SealVera | github.com/SealVera/sealvera-go | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| **TrustChain AI (Phase A)** | **this repo** | **✓** | **✓** | **✓ Beta-Binomial (prior+posterior)** | **V2** | **✓ RBI mask** | **✓ (alpha/beta update)** |

**Claim (Phase A):** “the only one of the five surveyed that closes the loop on evidence→conflict→confidence→mask→citation-gated LLM→audit chain→outcome feedback.” Attribution and calibration table are V2. Never “world’s first”, never “guaranteed compliant”.

---

## 6. Architecture decisions — re-verified

| ID | Decision | Evidence / verification | Status |
|---|---|---|---|
| D1 | Trace has **11 top-level keys**, not 7 | Every PRD JSON sample lists 11; the “7-key” label names the 7 signed sections. `api-design §5`, `schema §6`. | **LOCKED** |
| D2 | Soft vs hard conflict routing | PRD §6.4 says “any conflict → escalate”; §6.4 acceptance says Meera (with a conflict) → `verify_and_nudge`; Beat 1 says nudge + human queue. **Locked:** hard = `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`, or `CONFLICTING` with `tier_delta = 0` and `highest_tier <= 2`; soft = all other conflicts; any conflict blocks `act`; soft caps at `verify_and_nudge`; hard escalates. Meera (Tier 1 vs Tier 3) is soft. `design.md §1`, `api-design §1`. | **LOCKED** |
| D3 | HMAC excludes `outcome` + `integrity`; `__head__` anchor row | Outcome is post-decision; `verified` is self-referential; anchor catches truncation without a 7th table. `schema §5`. | **LOCKED** |
| D4 | `α₀ = β₀ = 2`, `persona × final_action` bucket | Prior strength 4; no outcome → posterior 0.50. The PRD’s `62 → 64` example is arithmetically impossible under its own formula; docs use the formula. `schema §4.6`. | **LOCKED** |
| D5 | Exactly 6 tables | PRD §8. Contact history as evidence rows; source weight computed from outcomes. `schema §1`. | **LOCKED** |
| D6 | Integer paise, ISO IST timestamps | Avoids float drift in the ₹10/1 % checks. `schema §1`. | **LOCKED** |
| D7 | `sqlite3` stdlib, no ORM, no migrations | PRD §7. `techstack §1`. | **LOCKED** |
| D8 | Ollama JSON mode first; templates last | PRD §7/§3; 30-min box. Ollama API confirms `format: "json"`, `prompt_eval_count`, `eval_count`. | **LOCKED** |
| D9 | Insurance case via `domain = 'insurance_claim'`, mask no-op | PRD wants one second-domain case; the 4 checks are loan-specific. **Locked 2 Dec** in `design.md §0`: source-role mapping (`policy_document`→ledger, `claims_adjuster_note`→note, `claimant_statement`→self-report), mask no-op, seed case C-0004. | **LOCKED** |
| D10 | Add `GET /api/v1/calibration` | F7/Beat 3 need the table; the PRD endpoint list omits it. `api-design §8` (route 8). **Locked 2 Dec.** | **LOCKED** |
| D11 | Viewer hardcodes the demo case IDs | No `GET /cases` list in the PRD; adding one is a 9th route. **Locked 2 Dec:** 5 buttons `C-0001`..`C-0005`. | **LOCKED** |
| D12 | Borrow `DESIGN.md` tokens, not Clay assets | `DESIGN.md` is a third-party analysis; Plain Black and 3D assets are licensed/commissioned. `frontend-design §1`. | **LOCKED** |
| D13 | Verify hashes stored `payload_json` bytes | Float re-serialisation would false-fail the chain. `schema §5`. | **LOCKED** |
| D14 | HMAC key absent is a request error, not a startup crash | `/health` must report `hmac_key_loaded: false`. `techstack §7`. | **LOCKED** |
| D15 | `outcome.predicted` mapping | **Locked 2 Dec:** automated contact (`whatsapp_message`, `sms`, `outbound_call`) → `pay_within_48h`; `human_review`, `no_action`, `in_person_visit`, `demand_notice` → `no_prediction`. `api-design G11`. | **LOCKED** |
| D16 | Conflict penalty table | **Locked 2 Dec:** `CONFLICTING 18` · `PENDING_SETTLEMENT 0` · `MINOR_DRIFT 5` · `BALANCE_MISMATCH 20` · `DISTRESS_OVERRIDE 25`. `api-design G12`, `design.md §3.4`. | **LOCKED** |
| D17 | Freshness TTLs + weekly cap | **Locked 2 Dec:** 24 h money/payment status · 720 h consent · 168 h contact event · 72 h generic; cap 3 per 7 days. `api-design G13`, `design.md §3.3`. | **LOCKED** |
| D18 | Balance-delta operator | **Locked 2 Dec:** minor only when **both** `< ₹10` and `< 1 %`; mismatch when **either** is at/above. `api-design G14`. | **LOCKED** |
| D19 | Confidence components | `Completeness`, `Agreement`, `Freshness`, and the 0.85-vs-0.15 rule are undefined in the PRD. **Locked 2 Dec** in `../requirements/design.md §3`: per-field normalization table, weighted-median Agreement, TTL table, strong-signal +20. Schema stores only the result. | **LOCKED** |
| D20 | Hybrid retrieval + RRF (Phase A) + FlashRank/policy reranker (V2) | Dense-only RAG is too weak. **Phase A locked:** `bm25s` + FastEmbed + RRF (k=60) top-5; **V2 adds** FlashRank + deterministic policy reranker after benchmark. RAGAS dev-only. `../requirements/design.md` §4, `techstack` T12–T13. | **LOCKED** |

### 6.1 Behaviour constants and locked routing rules

The first two rows are **locked** by D2. The remaining rows are still missing from the normative docs; they are listed here so the build cannot quietly invent a second set.

| Constant | Proposed default | Used by |
|---|---|---|
| Conflict severity | hard = `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`, or `CONFLICTING` with `tier_delta = 0` and `highest_tier <= 2`; soft = all other conflicts | routing |
| Conflict route cap | any conflict → `route != act`; soft conflicts cap at `verify_and_nudge`; hard conflicts always `escalate_human` | routing |
| Conflict penalties | `CONFLICTING 18`, `PENDING_SETTLEMENT 0`, `MINOR_DRIFT 5`, `BALANCE_MISMATCH 20`, `DISTRESS_OVERRIDE 25` | confidence |
| Completeness | fraction of 7 required fields present (`missed_emis`, `dpd`, `outstanding_paise`, `payment_status`, `balance_paise`, `after_hours_consent`, `distress_note`) | confidence |
| Agreement | `1 − normalized tier-weighted disagreement`; a 0.85-vs-0.15 pair forces human review | confidence |
| Freshness | mean of `max(0, 1 − age / ttl)` across evidence nodes | confidence |
| Disagreement penalty | sum of the penalties of all conflicts on this decision | confidence |
| Freshness TTL | balance 24 h; consent 30 d; contact 7 d; generic evidence 72 h | completeness |
| Weekly contact cap | 3 contacts in 7 days | mask |
| Balance mismatch | `≥ ₹10` **or** `> 1 %` → `BALANCE_MISMATCH`; PRD's minor line says `or`, so use `AND` for minor (`< ₹10` and `< 1 %`) to keep the two outcomes disjoint — **G14** | conflict |
| Settlement lag | claim within last 4 h and ledger sync older than claim | conflict |
| Minor drift | `diff < ₹10` **and** `diff < 1 %` (see G14) | conflict |
| Confidence bands | low `[0,50)`, medium `[50,75)`, high `[75,100]` | route |
| Route thresholds (no conflict) | `≥ 75` act; `50–74` verify; `< 50` escalate; soft conflicts cap at verify | route |
| Posterior prior | `α₀ = β₀ = 2` | calibration |
| Score blend | `0.60 × prior + 0.40 × posterior` | confidence |
| Waiver regex | `waive|waiver|forgive|zero interest|settle for \d+%` | citation gate |
| Waiver bypass | Tier-1 `approved_waiver_token` in evidence skips the regex refusal | citation gate |
| Gate budget | 2 ms | citation gate |
| LLM timeout | 20 s connect + 20 s read; `num_predict 80` | Ollama |
| Retrieval candidates | BM25 top 10 + dense top 10 | retrieval |
| RRF constant | `k = 60` | retrieval |
| **Phase A: Final retrieval output** | **top 5 rule IDs by RRF score** | retrieval |
| **V2: FlashRank model** | `ms-marco-TinyBERT-L-2-v2`, `max_length 256` | reranker (V2) |
| **V2: Policy rerank weights** | exact ID 1.0; clause family 0.5; domain 0.25; modal verb 0.1; generic-only −0.2 | reranker (V2) |
| **V2: Rerank blend** | `0.7 × flashrank_norm + 0.3 × policy_score` | reranker (V2) |
| RAGAS scope | dev-only in `scripts/eval_rag.py`; never in `app/` | evaluation |
| Mask-hit budget | 200 ms | demo |

If `../requirements/design.md` disagrees with any row, it wins and this table is updated — not duplicated in code.

---

## 7. Rubric risk register

| Risk | Rubric impact | Mitigation | Severity |
|---|---|---|---|
| No working demo by Sat | Gate → limited consideration | Skeleton tonight; mask-hit path before LLM path | **Critical** |
| Viewer is a JSON dump | UX 15 % lost | `frontend-design.md` nine-point test; timeline first | High |
| Ollama install fails | Technical/Innovation narrative weak | 30-min box → template path; engine works without LLM | Medium |
| “Where’s the ML?” | Innovation doubt | One slide: PS asks for engine/confidence/attribution; training on 50 synthetic cases is fake ML | Medium |
| Insurance case feels bolted on | Innovation 20 % | Same engine, same viewer, one seeded case, 30-sec video beat | Medium |
| Numbers invented | Honesty/credibility | `bench_scenarios.py` measured only; blank if not measured | High |
| Phase A RAG (RRF only) looks like a tutorial | Innovation/technical credibility | Hybrid BM25+dense+RRF + golden retrieval eval; FlashRank+policy reranker are **V2 with benchmark comparison** | Medium |
| RAGAS judge unreliable on 1.5B model | Honesty/credibility | Deterministic golden metrics are the release gate; leave RAGAS columns blank rather than fake them | Medium |
| Attribution missing (PRD cut order) | Innovation/Technical | Explicitly cut for hackathon; documented as V2 in `trustchain-ai-updated-tech-stack.md` | Low |
| Design copied from Clay | Originality/legal | Tokens only; no brand/assets/mascots; disclose inspiration if asked | Medium |
| Routing contradiction visible in trace | Technical credibility | D2 locked; test `any conflict → route != act` and keep `route` + `resolution` consistent | Medium |
| Calibration table has no endpoint | F7/Beat 3 cannot be shown | D10 locked; route 8 | High |
| 6-table schema can’t hold source weights | F8 weak | Computed weight from outcomes (S1) | Low |

---

## 8. What is still missing from the doc set

| Artifact | Why it matters | Owner / phase |
|---|---|---|
| `../requirements/design.md` | **D2, D9, D19, D20 all locked.** | DONE |
| `requirements/feats.md` | **Retired** — behaviour lives in `design.md`; the F1–F12 acceptance matrix is `../docs/verification.md` (Phase 6.5). | retired |
| `docs/verification.md` | F1–F12 with pasted output — the judge-facing proof | Phase 6.5 |
| `docs/threat-model.md` | 8 tamper/abuse scenarios, tested or documented | Phase 6.5 |
| `docs/qa.md` | 10 judge questions with proof pointers | Phase 7.5 |
| `docs/provenance.md` | Fresh-slate statement + AI disclosure | Phase 0.8 / 7 |
| `THIRD_PARTY_NOTICES.md`, `LICENSE` | Public-repo legal hygiene | Phase 0.8 |
| `docs/ppt-outline.md` | 5-section SNH format + AI checklist slide | Phase 7 |
| `docs/video-script.md` | 3 beats + proof, < 5 min, exact clicks | Phase 7 |
| `docs/benchmark.md` | Measured tokens/latency/RAM | template written; numbers blank until measured |
| Repo `README.md` | Product front door, run in 3 commands | Phase 0.8 (root) / 7 (`trustchain-ai/`) |
| `data/rbi_guidelines.json` | The 26-rule corpus inside the app | Phase 3 |
| `pyproject.toml`, `schema.sql`, tests | The build itself | Phases 1–6 |

**Doc-set verdict:** stack/schema/API/UI are internally consistent and rubric-mapped for **Phase A scope**. D2, D9, D19, D20 are locked. The remaining work items are **build artifacts**, **three submission artifacts** (PPT outline, video script, measured benchmark numbers), and the **audit artifacts** introduced in Phases 0.8/6.5/7.5.

---

## 9. Honesty guardrails (copy into README/PPT)

- Say “synthetic test data”, never “real bank data”.
- Say “compliance-by-design”, never “guaranteed compliant”.
- Say “the only one of the five surveyed that closes the loop”, never “world’s first”.
- Say “100 % built 2–6 Dec 2026 in this repo”.
- Never publish a latency/token/RAM number that did not come from a measured run.
- Never claim the LLM’s confidence is used.
- Disclose the coding agent and the open-source stack on the AI checklist.
