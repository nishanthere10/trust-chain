# Critical Feature Audit — SNH-AI-05

**Audit date:** 5 Dec 2026
**Target submission:** 6 Dec 2026; project target is **12:00 IST**. The organizer's exact cutoff time and timezone remain unconfirmed.
**Registration:** `SNH-YLVDNAQT` · **Problem:** `SNH-AI-05`
**Scope:** Requirements-folder review, feature-fit audit, implementation/test evidence review, and release/submission blockers. This is a critical product and engineering audit, not legal advice or a claim of regulatory compliance.

## Executive verdict

**The software appears technically substantial; the SNH-AI-05 problem fit is now demonstrable for the featured synthetic workflow, but this workspace is not submission-ready.** SNH-AI-05 asks for a self-auditing **decision engine** whose decisions expose evidence, reasoning, uncertainty, conflicts, policy, outcome, and learning from outcomes. The additive Python caller now explicitly links the existing synthetic decision/outcome flow to the generic SDK trace and real viewer. This makes the featured workflow a direct problem fit; it does not turn the generic SDK into a decision engine or complete every PRD sub-requirement.

At the time of this audit, the decision-engine example had substantial functional breadth but unresolved source-attribution, corpus-mutation, outcome-integrity, viewer, and release-evidence gaps. The following follow-up table records what subsequent local remediation has closed and what remains open. Passing tests alone do not prove legal compliance, truthful outcomes, complete instrumentation, or full SNH-AI-05 conformance.

**Do not present the current state as a guaranteed-compliant decision engine, a fully verified 11/11 SNH implementation, or a finished submission.** P0 attribution/mutation and stored outcome-integrity fixes are implemented. Generic SDK-to-decision correlation is now verified for one explicit caller-side example; it is not universal auto-instrumentation. Attribution remains partial/heuristic, exact-candidate reproducibility is unproven, and external submission gates remain open.

## Follow-up status after approved remediation (5 Dec 2026)

The findings below describe the state observed during the audit. These later checks supersede only the specific statuses listed here; they do not close the remaining submission gates.

| Finding | Latest status and evidence | Still open |
|---|---|---|
| P0: RBI rule attribution | Corrected unsupported controls to `INTERNAL/...`; canonical rule mutation is disabled and non-RBI packs cannot claim `RBI/` IDs. Current full server suite passes with a synthetic test key. | Fresh exact-candidate review is still required; no blanket legal/compliance claim. |
| P1: main product story weaker than registered problem | The synthetic decision/outcome flow is now explicitly linked to a generic Python SDK trace by `examples/rbi-decision-agent/`; the real viewer journey passed 23/23 browser checks. The problem fit for this featured workflow is **yes**: evidence/provenance → reasoning/uncertainty/conflict/policy → decision → synthetic outcome → verified calibration. Both SDKs remain generic and the chatbot remains separate compatibility evidence. | This is a verified example, not automatic semantics for arbitrary apps. Attribution is still partial/heuristic; actual PPT/video and external submission gates remain open. No award/impact claim. |
| P1: outcome integrity | Additive append-only HMAC outcome ledger binds decision HMAC and calibration inputs; separate verifier, legacy-unverified labeling, verified-only calibration, and tamper/migration tests are implemented. Real outcome viewer flow passed 6/6, including an empty-calibration state that renders “Not reported” rather than zero. The caller-side SDK-to-decision correlation is separately verified in one linked workflow. | The explicit bridge is not universal auto-instrumentation. HMAC does not prove outcome truth or actor identity. |
| P1: viewer findings | Previously reported markup/provenance/font/contrast issues were corrected. The latest generic trace viewer passed 60/60; outcome UI 6/6; linked decision/outcome flow 23/23; isolated decision/API 46/46; and legacy canvas 86/86 on two repeated runs. The reset/pan animation race is fixed and exact reset bounds remain asserted. | Preserve these results against the exact frozen candidate; final-candidate/source-access review remains open. |
| P1: attribution | Not upgraded to causal attribution. | Partial/heuristic semantics remain; avoid “root cause” claims and explicitly disclose scope. |
| P1: submission/source reproducibility | No submission freeze or external action is claimed. | Clean checkout, exact candidate, actual PPT/video, logged-out access, Project ID/identity fields, and organizer cutoff remain open. |
| P2: benchmark methodology | p50 now uses arithmetic median; p95 uses nearest-rank `ceil(0.95 × N)` with deterministic tests. Historical legacy percentile values are withdrawn; app RSS remains not measured. | Fresh benchmark required before new values are presented. |
| P2: suite totals | Latest full server run: 183 passed, 3 skipped (Ollama unavailable); Python SDK 4, linked-demo tests 6, TypeScript SDK 10 with typecheck/build, and chatbot 7 passed. | Exact-candidate/frozen-checkout totals still required. |
| P2: Graphify | Still stale and intentionally untouched. | Refresh only with explicit owner opt-in. |

The approved narrative retains both SDKs, leads with the synthetic decision/outcome workflow, and uses the isolated RAG application only as compatibility evidence. The verified caller stores the actual legacy decision ID as an explicit generic event attribute and the viewer links the saved records read-only. Do not imply that the SDK automatically infers these semantics for other connected apps.

## Severity key

- **P0 — stop-ship correctness/trust issue:** fix or remove the affected claim/surface before demonstrating it as authoritative.
- **P1 — high-risk fit, integrity, or release gap:** materially weakens judging credibility or leaves the submission incomplete.
- **P2 — important quality/evidence debt:** fix before relying on the affected metric or claim; otherwise label it unavailable.

## What the requirements actually ask for

### SNH-AI-05 in the requirements pack

`requirements/07-snh-problem-statements.md` describes TrustChain AI as a self-auditing AI decision engine: a decision should carry its evidence, reasoning, uncertainty, conflicting evidence, policy rules, decision, and outcome, and learn from what actually happened. The SNH rules also say an idea without a functional implementation may receive limited consideration. The submission asks for a PPT/PDF, a demo video under five minutes, a GitHub/source link, and required owner/form fields (`requirements/06-snh-exact-rules.md`).

The PRD's eleven-row mapping in `requirements/01-prd.md` turns that broad statement into an evidence/conflict/confidence/policy/trace/outcome/learning/attribution checklist. That mapping is the project's implementation contract; it should not be confused with eleven separately quoted clauses in the official statement.

### The deliberate product pivot

The same authoritative PRD now defines the **generic trace debugger** as the primary product: passive TypeScript/Python instrumentation, recorded-only playback, and integrity verification. It explicitly retains the loan-recovery decision engine as a synthetic example/compatibility surface and says generic TrustChain does not decide, score, or evaluate answers (`requirements/01-prd.md` §§1, 3, 6.0). `docs/rubric-coverage.md` likewise says generic traces must not be represented as making decisions or learning outcomes.

This is a valid product-scope choice, but it remains a **hackathon-fit risk**: the generic debugger is still the product's primary surface, while the legacy engine demonstrates the decision → outcome-feedback loop. The approved submission narrative has since been changed to lead with that synthetic decision/outcome path and position the SDK as a reusable audit layer; the RAG chatbot is supporting compatibility evidence. The PPT/video files themselves are still unproduced. Judges may reasonably ask how this synthetic workflow relates to the generic product unless the separation is explained plainly.

## Critical findings

### P0 — RBI rule IDs are attached to behavior the canonical corpus does not say

**Evidence:** `trustchain/server/app/domain/mask.py:13-17,78-101`, `trustchain/server/app/domain/graph_store.py:648-658`, `trustchain/server/app/domain/citation_gate.py:16-19`, and the canonical `requirements/05-rbi-guidelines.json`.

The implementation maps:

| Implemented behavior | ID emitted | What that corpus entry says | Audit result |
|---|---|---|---|
| DND block | `454Y(5)` | Place of contact chosen by the borrower/guarantor | **Mismatch** |
| Three contacts in seven days | `454P` | Recording/documentation and six-month preservation of recovery calls | **Mismatch** |
| Automatic outreach freeze during an active grievance | `454AA` | Grievance-redressal mechanism and officer contact details | **Mismatch** |
| Tier-1 waiver approval as authority gate | `454Z(8)` | Prohibition on false or misleading representations about debt/consequences | **Mismatch** |
| Prior bank approval for a written waiver message | `454Y(8)` also appears in waiver refusal IDs | Prior bank approval and sender details for written communications | **Narrower rule; does not establish substantive waiver authority** |
| Contact-hours window | `454Y(4)` | The recorded contact-hours provision | Appears aligned with the corpus entry and existing docs |

These may be conservative **product policies**, but the cited IDs currently make them appear to be regulatory requirements. The first four attributions are not supported by the corpus text. The DND, weekly cap, and grievance behavior must not be described as RBI mandates on the strength of these IDs. `454Y(8)` is relevant only to approval/sender details for written communications; it does not itself establish a waiver authorization rule. The `454Z(8)` authority-gate counterfactual is also a false attribution.

**Why this is P0:** A policy gate that blocks an action for a reason its cited source does not support undermines the core “self-auditing” claim and creates a regulatory-trust problem. This is more serious than a cosmetic citation bug.

**Tests do not catch it:** `trustchain/server/tests/test_deterministic.py` explicitly asserts the DND/weekly-cap/grievance IDs above. `test_v2_features.py` and `scripts/e2e_live.py` also use caller-created `CUSTOM-*` rule IDs. The green suite therefore partly locks in incorrect behavior rather than validating it against the corpus.

**Required action:** For every displayed policy result, verify the exact clause text in `requirements/05-rbi-guidelines.json`. Correct supported citations. Where no corpus provision supports the behavior, either remove the claim or label the control clearly as an internal/demo policy with no invented RBI ID. Update the tests to assert source-text alignment—not just the current constant.

### P0 — The canonical RBI corpus can be changed at runtime

**Evidence:** `trustchain/server/app/api/routes.py:624-636` checks the admin token and then forwards caller-supplied rule data to `index.add_rule`; `trustchain/server/tests/test_v2_features.py` adds `RBI/2026-27/CUSTOM-99`, and `trustchain/server/scripts/e2e_live.py` adds `RBI/2026-27/CUSTOM-E2E`.

This is not an unauthenticated-public endpoint finding: the route requires the configured admin token. The issue is that an authorized client can add arbitrary IDs and text to the same policy retrieval/index path. That violates the project invariant that `requirements/05-rbi-guidelines.json` is the sole RBI rule corpus and makes citations/search results mutable outside the declared source of truth.

**Required action:** Make the RBI corpus immutable at runtime or validate any ingest against the canonical IDs and exact source text. If custom knowledge is a real feature, store and display it in a separate namespace/type that can never be presented as an RBI provision. Replace custom fake-rule tests with a clearly separate non-RBI fixture path.

### P1 — The main product story is weaker than the registered problem statement

**Evidence at audit time:** `requirements/01-prd.md:6,12-22,69-83`; `docs/README.md:54-64`; `docs/rubric-coverage.md:25-46`; the then-current `docs/ppt-outline.md` and `docs/video-script.md` were chatbot-first. The approved 5 Dec follow-up changed both outlines to lead with the synthetic decision/outcome workflow; actual presentation/video files remain unproduced.

The generic debugger records explicitly instrumented events and replays/verifies stored traces. The chatbot demonstrates that integration. Neither generic feature set is itself a decision engine, confidence mechanism, policy gate, or outcome learner. Those behaviors live in the legacy synthetic decision flow. The PRD is candid about that separation, but the current primary framing can still under-prove SNH-AI-05.

**Required action:** Decide the submission narrative explicitly. To prove AI-05, lead with the legacy synthetic decision → evidence/conflict/confidence/policy → recorded outcome → updated calibration bucket, then position generic tracing as the differentiator/extension. Keep the chatbot subordinate and do not imply that it decides or learns. If instead the generic debugger remains the whole submission story, clearly explain the deliberate scope divergence and accept the corresponding problem-fit risk; do not claim full AI-05 coverage.

### P1 — Recorded outcomes and calibration updates are not covered by the trace HMAC

**Evidence:** `trustchain/server/app/domain/trace.py` signs a payload with both `integrity` and `outcome` excluded; `get_trace()` reconstructs outcome fields from the separate `outcomes` table. `trustchain/server/app/schema.sql:91-107` gives outcomes no signature/hash fields. `trustchain/server/app/domain/outcomes.py:48-89,91-162,190-255` uses those rows to update Beta buckets and compute calibration.

As designed, trace HMAC verification proves integrity of the signed **decision record**, not of the later outcome row. A changed `actual`, `success`, `brier_error`, or attribution field can affect displayed feedback/calibration without making the decision-chain verification fail. This is a known boundary in the current docs (`docs/rubric-coverage.md` architecture decision D3), but it conflicts with the strongest reading of an auditable decision → actual outcome → learning loop unless disclosed and protected separately.

**Required action:** Add integrity protection for post-decision feedback—e.g. an append-only, keyed outcome event chained to the decision trace, with recorded time and actor/provenance—or narrow the user-facing claim and visibly state that only decision records are signed. Add tamper tests that alter outcome fields and confirm either detection or an explicit “outcome integrity not verified” state. Do not claim that the current trace HMAC covers outcomes.

### P1 — Error attribution is present but does not meet the PRD's full attribution contract

**Evidence:** `trustchain/server/app/domain/attribution.py:13-30,50-99` and the PRD mapping in `requirements/01-prd.md:116-118`. `current-update.md` and `docs/rubric-coverage.md` mark F8 as cut/deferred for Phase A/V2.

Specific limitations:

- Conflict blame accepts Tier-3/4 nodes even when `is_verified` is true; it prefers unverified nodes but does not enforce “unverified only.”
- The loan counterfactuals replace rule inputs with zero (or remove all contact events), rather than exercising the PRD's stated input-flip comparison. The selected feature is a heuristic scorer delta, not a causal root-cause proof.
- Insurance attribution uses a fixed contribution ranking (15/25/30) rather than evaluating outcome-directed counterfactuals.
- The original PRD explicitly cuts F8 from Phase A, so this is not an undocumented miss against the current product plan. It **is** a gap against the PRD's original eleven-item SNH mapping and must not be represented as fully delivered.

**Required action:** Either complete and test the specified attribution contract, including verified-vs-unverified handling and outcome-directed counterfactuals, or explicitly mark attribution partial/deferred in the demo and requirements map. Avoid “root cause” language for heuristic attribution.

### P1 — The latest recorded viewer verification is failing, and prior UI correctness issues remain

**Evidence:** `current-update.md` §§18–19. The 5 Dec record reports `.forge/trace-replay-cdp.mjs` at **59/60**, with a contrast assertion at **1.14:1** for “Refresh traces”, “Verify again”, and “Next” at 1440px/light. This supersedes earlier 60/60 evidence for that surface. The same status log records malformed markup around `viewer.html:1140`, a provenance badge that calls Policy Rule Lookup synthetic although it uses real public RBI text (`viewer.html:1473-1475`), and a remote Google Fonts request at `viewer.html:8-10`. The docs website's later 49/49 browser check is a different artifact and does not close the viewer gate.

No fresh browser or screen-reader run was performed for this audit. These are recorded findings, not newly reproduced results.

**Required action:** Fix the contrast failure and rerun the viewer browser suite. Correct the markup and provenance label (public-source text versus synthetic interaction/demo data); decide whether the remote font request is acceptable or replace it with a local/system font. Re-run the relevant responsive, keyboard, contrast, console/network, and synthetic-provenance checks on the actual `viewer.html` before claiming the UI gate is closed.

### P1 — The submission package and external access gates are incomplete

**Evidence:** `docs/submission-checklist.md:7-22,46-63`; `docs/verification.md:38-44`; `requirements/06-snh-exact-rules.md:6-19,42-46`.

As of the recorded status, the actual PPT/PDF and demo video are not produced/uploaded; the Project ID source/format and owner-only identity fields require owner/organizer action; GitHub visibility and judge access have not been verified in a logged-out session; the fresh-checkout/reproduction gate remains open. The SNH rules state 6 Dec but do not establish a cutoff time/timezone. Noon IST is the project's target, not a confirmed organizer cutoff.

**Required action:** Export and upload the actual presentation, record/upload a video under five minutes, resolve the Project ID and owner fields, and test the repository and media links logged out. Run the final frozen-checkout and artifact/secret hygiene checks. Save the organizer's answer about the cutoff if available. Do not confuse scripts/outlines with submitted assets.

### P1 — The working tree is not a reproducible release snapshot

**Evidence:** `git status --short --branch` during this audit showed `main` one commit ahead of `origin/main`, extensive modified files, old `trustchain-ai/` and SDK paths deleted, and active `trustchain/`, `apps/`, and docs paths untracked.

This may represent an intentional folder migration and ongoing work; it is not evidence of lost code. It does mean the remote branch and current working tree are materially different, and an evaluator cloning the remote may not receive what local tests exercised. Do not “clean up” or revert this state blindly—the working tree contains pre-existing user work.

**Required action:** Review the diff and untracked tree as a release change set, prove the active files are included in the intended submission source, and run the documented clean-checkout/fresh-clone workflow against the exact version to be submitted. Preserve existing edits. Do not commit or push without explicit owner authorization.

### P2 — Legacy benchmark percentile and memory fields are not trustworthy as currently measured

**Evidence:** `trustchain/server/scripts/bench_scenarios.py:108-111,154-180`.

- For 10 observations, `p95()` calculates index `int(10 * .95) - 1 == 8`, i.e. the ninth sorted sample. This is not a defensible p95 under the common nearest-rank definition and understates the upper tail. The percentile convention must be chosen, documented, and tested.
- `app_rss_mb` is assigned `None` unconditionally. The script measures Ollama process RSS only; it does not measure the application process RSS required by the old PRD benchmark description.
- The currently documented legacy p95 values should not be repeated as freshly valid p95 measurements until the algorithm is corrected and the benchmark is rerun. The chatbot's one-query timing is separately and correctly labelled as a smoke observation, not a percentile (`docs/benchmark.md`).

**Required action:** Add deterministic percentile tests (including 10 and small sample counts), implement/document the selected estimator, measure application RSS or report it explicitly as not measured, then rerun and replace only the affected claims with actual recorded evidence. Do not retrofit numbers from memory.

### P2 — Test totals and project evidence are not perfectly synchronized

**Evidence:** `docs/verification.md:18-28` and `current-update.md` report a server run of **166 passed, 3 skipped**; the prior audit session summary recorded a later server run of **167 passed, 3 skipped**. The prior run also recorded Python SDK **4 passed**, TypeScript SDK **10 passed** plus typecheck/build, chatbot **7 passed**, and matching canonical/server/chatbot corpus hashes. These earlier runs were not rerun for this report.

At audit time the server counts conflicted. The follow-up status table above now records the latest active-tree server run (183 passed, 3 skipped), SDK/chatbot totals, and the remaining exact-candidate limitation. In any case, green tests do not establish legal compliance, truthful outcomes, complete instrumentation, or correct behavior beyond their assertions.

**Required action:** Run tests from the exact release checkout, record exact commands and output, update the evidence docs once, and retain a separate list of semantic/security assertions that tests need to add.

### P2 — Graph report is stale; do not use it as current implementation evidence

**Evidence:** `graphify-out/GRAPH_REPORT.md` identifies itself as built **3 Dec 2026** from commit `2f2b2041`; it predates the 5 Dec docs portal and the current workspace state. `current-update.md` and `AGENTS.md` make Graphify refresh owner-opt-in. It was intentionally not refreshed for this audit.

**Required action:** Treat the report as navigation only until the owner explicitly requests a refresh. Do not hand-edit generated Graphify output or treat its stale graph as evidence of current code coverage.

## SNH-AI-05 feature-fit matrix

| SNH/PRD capability | Current evidence | Critical qualification | Verdict |
|---|---|---|---|
| Evidence and provenance | Synthetic legacy evidence graph; the linked demo records the actual legacy decision ID in a generic SDK event and opens the saved decision from the trace | The caller explicitly supplies the link; generic SDK records what the app instruments and does not infer missing evidence or prove capture completeness | **Present, linked example** |
| Reasoning trace | Deterministic reason codes and recorded generic spans | LLM text is not a decision; chatbot output is not a decision trace | **Present in legacy / traceable events in generic** |
| Uncertainty/confidence | Legacy confidence formula and outcome-conditioned bucket | Not a generic debugger capability; synthetic evidence only | **Present in legacy** |
| Conflicting evidence | Legacy deterministic conflict checks | Synthetic example only; attribution remains heuristic | **Present in legacy; scoped** |
| Policy rules | Legacy pre-action mask and canonical RBI corpus | Unsupported controls use internal IDs; runtime mutation is disabled. This is not a legal compliance certification. | **Source-attribution fixes implemented; exact-candidate review open** |
| Decision | Legacy deterministic decision/action route | Current main product is generic-first and the legacy data are synthetic | **Present in legacy only** |
| Actual outcome | Legacy endpoint plus append-only signed outcome event linked to decision HMAC | HMAC covers stored outcome payload, not outcome truth or actor identity; legacy rows are unverified | **Present, integrity verified for new events** |
| Learning from outcomes | Verified signed events drive Beta-Binomial calibration buckets | Calibration update is not model training and does not apply to generic traces; legacy outcomes excluded | **Narrow verified loop in legacy** |
| Error attribution | Conflict/stale/ablation implementation exists | Heuristic limits; PRD says F8 cut/deferred; not full original mapping | **Partial/deferred** |
| Auditable recorded replay | Generic SDK/API/viewer captures, replays stored events, and verifies signed records; one caller-side example links that trace to a signed decision and outcome | Only signed records are covered; playback does not establish correctness/completeness, and the link is explicit rather than inferred | **Strong generic differentiator; linked in the featured example** |

## Hackathon judging lens

The official weights are Technical Implementation 25%, Innovation & Originality 20%, Problem Solving & Impact 20%, User Experience 15%, Scalability & Feasibility 10%, and Presentation & Demo 10% (`requirements/06-snh-exact-rules.md`). This is a qualitative risk read, not a predicted score.

| Criterion | What helps | What hurts / evidence gap |
|---|---|---|
| Technical Implementation (25%) | Generic API/SDK/viewer, canonical-rule safeguards, signed outcomes, and the linked synthetic decision workflow have automated and real-browser evidence | Exact-candidate clean-checkout/reproducibility and submission artifact/access checks remain open |
| Innovation & Originality (20%) | Recorded-only replay plus integrity verification is a clear differentiator, now shown alongside the AI-05 decision/outcome loop | Do not claim broad “first” or superiority beyond the narrow documented comparison |
| Problem Solving & Impact (20%) | The real viewer links evidence, reasoning, confidence, conflicts, policy, decision, synthetic outcome, and verified calibration through one explicit SDK caller | Synthetic cases only; no demonstrated real-user impact or chatbot quality evaluation; attribution remains partial/heuristic |
| User Experience (15%) | Generic viewer 60/60, outcome UI 6/6, linked journey 23/23, and legacy canvas 86/86 twice | Preserve these local checks against the exact frozen candidate; they do not establish judge access or user impact |
| Scalability & Feasibility (10%) | Local-first implementation is feasible to run and inspect | SQLite/local prototype evidence is not multi-tenant or production-scale evidence; keep scalability claims narrow |
| Presentation & Demo (10%) | Decision/outcome-first PPT outline and video script reflect the approved narrative | The actual presentation and under-five-minute video are not produced/uploaded; scripts are not deliverables |

### Bottom-line answer to “does the solution meet SNH-AI-05?”

**Yes for the featured synthetic workflow; partial for the full PRD/SNH capability set.** The real viewer journey explicitly links evidence/provenance, reasoning and uncertainty, conflicts, policy, decision, a synthetic outcome, and verified calibration through the caller-side SDK trace. Attribution remains partial/heuristic, the SDK does not infer semantics for arbitrary apps, and synthetic evidence does not demonstrate real-world impact. Do not claim complete 11/11 conformance or a guaranteed judging result.

## Audit-time fix order — status after approved remediation

### Product strategy: keep the SDK; make it serve the AI-05 proof

**Do not remove the SDK.** Its reusable, domain-agnostic capture/replay/integrity layer differentiates TrustChain from a one-off decision demo. The SDK remains the **auditing layer**, not the AI-05 decision engine. The approved example now shows the synthetic decision workflow through evidence → conflict/confidence → policy → decision → synthetic outcome/calibration update → trace replay/verification. This preserves both SDKs and the separate RAG compatibility app.

The caller-side bridge was exercised through the actual SDK wheel, generic trace API, signed decision/outcome APIs, and real viewer. The stored correlation ID and separate signatures were verified, and browser navigation did not rerun the decision. This proves one explicit integration pattern—not universal instrumentation or full causal attribution. Keep MCP as an optional supporting detail only if it helps demonstrate this same path; do not spend remaining time on unrelated features.

1. **RBI attribution and corpus immutability — addressed locally:** tested rule attribution uses the canonical corpus; unsupported controls are namespaced `INTERNAL/...`; canonical runtime mutation is disabled. Preserve exact-candidate verification and do not claim legal compliance.
2. **AI-05 narrative and explicit correlation — addressed for the featured workflow:** lead with the synthetic decision/outcome journey and position the SDK as the reusable audit layer. Do not blend the chatbot's LLM answer with a decision/learning claim or imply automatic semantics for other apps.
3. **Outcome integrity — addressed for stored records:** the append-only outcome HMAC chain is independently verified and only verified events affect calibration. This does not prove outcome truth or actor identity.
4. **Viewer defects — local checks green:** markup/provenance/contrast findings were corrected and the viewer suites passed; rerun against the exact frozen candidate.
5. **Evidence reproducibility — partially addressed:** estimator logic/tests and test totals were corrected; withdrawn historical metrics remain withdrawn and app RSS is not measured. Exact-source clean-checkout reproduction is still open.
6. **Owner/external submission actions — open:** produce PPT/PDF and video, verify Project ID/identity fields and logged-out repo/media access, and confirm the organizer's cutoff before submission.

## Claims and demo guardrails

- Say **“compliance-by-design”** only as a design intent; never “guaranteed compliant.” Tested rule-attribution fixes do not constitute legal advice or a claim of regulatory correctness.
- Say **“synthetic test data”** for cases and interactions; the RBI source corpus is real public text, not synthetic.
- Say **“the only one of the five surveyed that closes the loop”** only if the narrow legacy five-repository comparison is used; never say “world’s first.”
- Do not say the generic SDK makes decisions, estimates confidence, scores answers, learns outcomes, or observes uninstrumented events.
- Do not imply the decision HMAC alone covers outcome records. Outcome-chain verification proves stored-record integrity, not outcome truth, actor identity, or complete instrumentation.
- Do not present the legacy benchmark p95 or missing app-RSS values as current reliable measurements until rerun.
- Treat noon IST as the submission target, not a confirmed official cutoff.

## Evidence and audit limitations

- Source-of-truth requirements reviewed: `requirements/01-prd.md`, `requirements/06-snh-exact-rules.md`, `requirements/07-snh-problem-statements.md`, and the sole-corpus rule `requirements/05-rbi-guidelines.json`.
- Supporting reviewed records: `current-update.md`, `docs/README.md`, `docs/rubric-coverage.md`, `docs/verification.md`, `docs/benchmark.md`, `docs/submission-checklist.md`, and `docs/trace-debugger-acceptance.md`.
- The original audit recorded server counts of **166/3** and **167/3** in separate historical reports. The later 5 Dec remediation rerun supersedes those with **183 passed, 3 skipped** on the active local tree; it does not establish a frozen-checkout result.
- The initial audit did **not** rerun product tests, benchmarks, browser/screen-reader checks, a fresh clone, a logged-out repository access check, or the organizer's submission flow. Later local product/browser reruns are recorded in the follow-up table and `docs/verification.md`; clean-checkout, logged-out access, and organizer gates remain open.
- Graphify was not refreshed: it is stale as of 3 Dec, and project rules require owner opt-in.
- The working tree was already extensively modified before this report. No product code, test, submission artifact, or Graphify output was changed as part of the audit.

## Primary source references

- [`requirements/01-prd.md`](requirements/01-prd.md) — authoritative product scope and legacy functional requirements.
- [`requirements/06-snh-exact-rules.md`](requirements/06-snh-exact-rules.md) — submission rules, rubric, deadline uncertainty, required fields.
- [`requirements/07-snh-problem-statements.md`](requirements/07-snh-problem-statements.md) — SNH-AI-05 summary and submission format.
- [`requirements/05-rbi-guidelines.json`](requirements/05-rbi-guidelines.json) — canonical RBI text corpus.
- [`trustchain/server/app/domain/mask.py`](trustchain/server/app/domain/mask.py), [`trustchain/server/app/domain/graph_store.py`](trustchain/server/app/domain/graph_store.py), [`trustchain/server/app/domain/trace.py`](trustchain/server/app/domain/trace.py), [`trustchain/server/app/domain/outcomes.py`](trustchain/server/app/domain/outcomes.py), [`trustchain/server/app/domain/attribution.py`](trustchain/server/app/domain/attribution.py) — policy, attribution, signature, and feedback implementation.
- [`trustchain/server/app/api/routes.py`](trustchain/server/app/api/routes.py), [`trustchain/server/app/schema.sql`](trustchain/server/app/schema.sql), [`trustchain/server/scripts/bench_scenarios.py`](trustchain/server/scripts/bench_scenarios.py) — ingest API, persistence schema, and benchmark implementation.
- [`docs/rubric-coverage.md`](docs/rubric-coverage.md), [`docs/verification.md`](docs/verification.md), [`docs/benchmark.md`](docs/benchmark.md), [`docs/submission-checklist.md`](docs/submission-checklist.md) — current recorded evidence and release blockers.
