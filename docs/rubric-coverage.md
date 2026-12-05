# TrustChain AI — Rubric Coverage & Gap Audit

**Status:** updated for the approved generic trace debugger, signed legacy outcome ledger, and fictional local RAG showcase.
**Date:** 5 Dec 2026.
**Rule:** a row is only `VERIFIED` when an actual test/run proves it. Product-code readiness is separate from external submission readiness.

---

## 1. Official rubric

| Criterion | Weight | Current evidence | Status |
|---|---:|---|---|
| Technical Implementation | **25 %** | Generic trace API/storage, Python + TypeScript passive SDKs, isolated chatbot integration, and separately signed legacy outcome events; see `verification.md` | **Local reruns pass; frozen-checkout gate remains** |
| Innovation & Originality | **20 %** | Explicit passive capture + recorded-only replay + stored-record integrity; no broad “first” claim | **Scope documented; judge assessment unknown** |
| Problem Solving & Impact | **20 %** | Developer trace inspection/debugging; fictional local RAG app demonstrates a caller | **Demo path verified; impact claims limited** |
| User Experience | **15 %** | Real viewer CDP suite covers metric honesty, pointer/keyboard arrangement, disclosures, contrast, themes, responsiveness | **60/60 browser checks passed** |
| Scalability & Feasibility | **10 %** | Local SQLite, Python/TypeScript packages, single-operator deployment; limitations in `threat-model.md` | **Prototype evidence only; no multi-tenant claim** |
| Presentation & Demonstration | **10 %** | Updated decision/outcome-first PPT outline and browser video script | **Narrative updated; actual PPT/video not produced** |
| **Gate** | — | Functional system and reproducible run required | **Code path verified; external submission gates remain** |

**Focus order (PRD §13):** Technical → Innovation → UX → Presentation → Impact → Scalability. Never spend a Scalability hour while Technical or UX is undone.

---

## 2. Current product acceptance

The current primary product remains the generic trace debugger. The synthetic legacy decision/outcome workflow is the AI-05 proof surface and is not inferred from generic SDK traces. Current evidence and commands are listed in [`verification.md`](verification.md) and [`trace-debugger-acceptance.md`](trace-debugger-acceptance.md). Legacy metric/evaluation results must not be presented as chatbot or generic-SDK metrics.

| ID | Acceptance | Evidence | Status |
|---|---|---|---|
| G1 | Python/TypeScript SDKs record explicit generic events without gating host behavior | SDK unit suites and `.forge/trace-replay-cdp.mjs` live captures | Verified in final local phase rerun |
| G2 | Metadata-only default and secret redaction | Backend/SDK tests; isolated chatbot trace excludes prompt/answer | Verified; not comprehensive PII detection |
| G3 | Ordered, parent-linked signed events with explicit partial/completion state | Server tests and live verify endpoint | Verified |
| G4 | Read-only trace selection/playback and integrity verification | Real viewer browser E2E; no model/tool re-execution | **60/60 checks passed on 5 Dec rerun** |
| G5 | Missing telemetry is not shown as zero; synthetic data is identified | Viewer tests and browser assertions | Verified |
| G6 | Generic node layout can be arranged/reset without changing signed event data | Pointer/keyboard browser checks and API event comparison | Verified |
| G7 | Local chatbot integration uses public SDK/API only | Isolated two-process verifier with temporary DB/key | Verified in BM25-only mode |
| G8 | Documentation states metrics, model, integrity, and submission limitations accurately | Developer guide, benchmark, threat model, QA, checklist, verification report | Updated for outcome ledger and estimator; external/frozen-candidate gates remain |

The original PRD F1–F12 engine features are retained under **Examples** as the separate synthetic AI-05 workflow. Its later outcomes are now written to an append-only HMAC ledger linked to the signed decision, independently verifiable, and used as the source for calibration. Pre-ledger outcomes remain readable but unverified and excluded from calibration. The SDK does not infer or create decision/outcome semantics. See `requirements/design.md` and the legacy API/schema docs for the workflow's behavior.

---

## 3. Original SNH-AI-05 requirement mapping (legacy compatibility scope)

The original eleven SNH-AI-05 requirements are mapped to the separate synthetic legacy decision-engine workflow. New outcomes are appended to the signed outcome ledger and verified before affecting calibration; pre-ledger outcomes remain explicitly unverified and excluded. Execution evidence is in the server tests and `docs/verification.md`; error attribution remains partial/deferred. These requirements do not describe generic SDK behavior, and the generic product must not claim to make decisions, estimate confidence, or learn outcomes.


---

## 4. AI checklist for the current local showcase

| Checklist item | Current verified statement | Source |
|---|---|---|
| Models used | BM25 active in the two-process run. Separate smoke probe used FlashRank `ms-marco-TinyBERT-L-2-v2`; FastEmbed BGE-small and Ollama were unavailable. | `benchmark.md` |
| Provider | Ollama command unavailable; no live generation was measured. | `verification.md` |
| Dataset | Real public RBI text corpus; synthetic demo question and answer fixtures; no real customer/borrower data. | Chatbot README |
| Fine-tuning / training | None claimed. | `provenance.md` |
| Token usage | `null` in the integrated chatbot run; no live provider usage returned. | `benchmark.md` |
| Latency / memory | One reranker query measured only; not p50/p95. No current chatbot RAM benchmark. | `benchmark.md` |
| Embeddings / vector DB | Dense retrieval unavailable in the isolated cache; no vector DB in this chatbot path. | Chatbot README, `benchmark.md` |
| RAG / agent / multimodal | BM25 + RRF in integration; optional FlashRank observed separately. No chatbot quality evaluation or multimodal flow claimed. | `benchmark.md` |
| Generic SDK | Explicit Python/TypeScript spans and user-provided attributes; no built-in generic RAG/answer evaluator. | `developer-guide.md` |

> Report only models/stages that were active in the recording. Do not convert missing metrics to zero or infer quality from ranking scores.

---

## 5. Legacy rival survey (not a generic observability comparison)

**Survey date: 1 Dec 2026.** Links and per-repo findings: `../requirements/04-deep-research.md` §rival survey (lines ~165–169). Reproduce the table only from that source — do not add a repo that was not read.

| Repo | Link | Hash chain | Conflict detection | Confidence calibration | Error attribution | Pre-decision mask | Outcome loop |
|---|---|---|---|---|---|---|---|
| finserv-agent-audit | github.com/linus10x/finserv-agent-audit | ✓ | ✗ | ✗ | ✗ | partial | ✗ |
| ECR-Engine | github.com/AayushBeura/ECR-Engine | partial | ✗ (SHAP only) | ✗ | ✗ | ✗ | ✗ |
| CredLens AI | github.com/mehakgoel20/credlens-ai | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| LoanGuard AI | github.com/himanshu-jadhav108/LoanGuard-AI | ✗ | ✗ | ✗ | ✗ | rules only | ✗ |
| SealVera | github.com/SealVera/sealvera-go | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| **TrustChain AI (1 Dec survey snapshot)** | **this repo** | **✓** | **✓** | **✓ Beta-Binomial (prior+posterior)** | **V2** | **✓ RBI mask** | **✓ (alpha/beta update)** |

This is a dated survey snapshot comparing five repositories against the optional legacy decision-engine workflow only. The TrustChain row reflects the 1 Dec survey state; the current implementation later added signed outcome events and verified-only calibration, as described above. This follow-up did not re-audit the surveyed repositories. If the narrow historical claim is used, say exactly: “the only one of the five surveyed that closes the loop.” It is not a comparison against LangSmith, Langfuse, or the broader observability market. Never say “world's first” or “guaranteed compliant”.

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

### 6.1 Normative behavior references

The legacy engine's routing, confidence, retrieval, and policy constants are specified in [`../requirements/design.md`](../requirements/design.md) and [`api-design.md`](api-design.md). This audit intentionally does not duplicate those values; the generic SDK does not inherit those domain-specific rules.

---

## 7. Current rubric risk register

| Risk | Impact | Mitigation / current state |
|---|---|---|
| Optional model stages unavailable on demo machine | A diagram could be mistaken for a live run | Read `/api/health` and stage telemetry; narrate only active stages. Current dense and Ollama paths are unverified. |
| Missing telemetry appears as a real zero | Credibility and debugging errors | Viewer displays “Not reported”; zero-vs-missing browser regression passes. |
| Ranking score mistaken for quality | Unsupported evaluation claim | Keep labels/judges separate; no chatbot quality score is claimed. |
| Prompt/answer accidentally captured | Privacy risk | Metadata-only SDK default; integration check confirms no event input/output. Attributes still require review. |
| Integrity mistaken for truth/completeness | Misleading audit claim | Explain HMAC verifies stored records only; capture completeness is a separate state. |
| Public package availability assumed | Developer cannot install from registry | Document local checkout build/install; registry publication remains unverified. |
| Legacy examples mistaken for product core | Domain confusion | Keep Examples collapsed and identify them as optional compatibility demos. |
| External submission assets/permissions absent | Submission incomplete | PPT/video outline/script are ready; actual files, Project ID, and repo access remain owner/external blockers. |

---

## 8. Submission and evidence gaps

| Artifact | State | Remaining action |
|---|---|---|
| `developer-guide.md` | Present; final SDK and evaluation boundaries reviewed | Keep aligned if the public package release changes |
| `verification.md`, `threat-model.md`, `qa.md` | Present; final local test and evidence results recorded | Re-run only if code changes before freeze |
| `benchmark.md` | Historical legacy data separated from chatbot evidence | Do not present one-query smoke timings as percentiles |
| `ppt-outline.md`, `video-script.md` | Updated to decision/outcome-first narrative with SDK and chatbot boundaries | Produce/export actual files and test links |
| `submission-checklist.md` | Owner/external blockers identified | Project ID, identity fields, repo visibility, upload links |
| `provenance.md`, `THIRD_PARTY_NOTICES.md`, `LICENSE` | Present | Verify final packaged distribution |
| Root `README.md` and SDK READMEs | Present; local SDK install documented | Confirm actual package publication before using registry commands |
| `trace-debugger-acceptance.md` | Generic trace acceptance evidence | Final local suite totals recorded; frozen-checkout gate remains |

**Doc-set verdict:** developer integration, metric provenance, verification, threat model, QA, decision/outcome-first PPT/video plans, and submission checklist now exist. Documentation and code are distinct from actual exported/uploaded PPT/video and organizer/repository actions, which remain pending.

---

## 9. Honesty guardrails (copy into README/PPT)

- Say “synthetic test data”, never “real bank data”.
- Say “compliance-by-design”, never “guaranteed compliant”.
- Say “the only one of the five surveyed that closes the loop”, never “world’s first”.
- Scope “the only one of the five surveyed that closes the loop” to the legacy five-repository decision-engine survey only; do not generalize it to LangSmith/Langfuse or the observability category.
- Never publish a latency/token/RAM or quality number that did not come from a measured run.
- Do not claim the LLM's confidence is used or that the generic SDK computes evaluation scores.
- Disclose coding-agent use and the actual packages/models/datasets on the AI checklist.
