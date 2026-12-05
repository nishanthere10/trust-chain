# TrustChain AI — Current Update

**Last updated:** 5 Dec 2026 · **Phase:** Approved SNH-AI-05 remediation and submission readiness
**Deadline:** Sunday **6 Dec 2026** · **Registration:** `SNH-YLVDNAQT` · **Problem statement:** `SNH-AI-05`
**Current status:** P0 RBI attribution/corpus protections and the signed outcome ledger are implemented; local server, SDK, chatbot, and browser checks pass. Generic SDK-to-decision correlation, full causal attribution, a frozen clean checkout, and owner/external submission gates remain open. See §23 for current evidence; older sections are historical snapshots.

> **Read this file before every phase. Then read `graphify-out/GRAPH_REPORT.md`.**
> If this file and a normative doc disagree, the normative doc wins (see §2). Update this file at the end of every phase.

---

## 1. What this file is

This is the operational source of truth for *where the project is right now*. It is not a replacement for the PRD or the design docs. It records:

- the phase currently in progress and what “done” means;
- the open decisions that block implementation;
- the exact verification evidence produced so far;
- the mandatory Graphify, Forge, review, and UI loops.

It must be updated, not duplicated, at the end of every phase.

---

## 2. Normative read order

1. `requirements/01-prd.md` — the PRD. **Authoritative.** If anything disagrees, this wins.
2. `requirements/design.md` — behaviour (D2 routing, D9 insurance, D19 confidence, D20 retrieval). `feats.md` is retired; the feature acceptance matrix is `docs/verification.md`.
3. `requirements/design.md` (lowercase) — pipeline, scoring, mask thresholds. **Partial: D2 and retrieval are locked; D19 and the remaining constants are still to be supplied by the user.**
4. `docs/techstack.md` — runtime, dependencies, AI config, env, budgets.
5. `docs/schema.md` — six-table SQLite schema, hash-chain contract, seed data.
6. `docs/api-design.md` — eight routes, enums, errors, endpoint map.
7. `docs/frontend-design.md` — viewer tokens, timeline, states, accessibility.
8. `docs/rubric-coverage.md` — rubric map, feature matrix, risk register, D1–D19.
9. `docs/submission-checklist.md` — form fields, PPT, video, pre-submit checks.
10. `requirements/05-rbi-guidelines.json` — the **only** rule corpus. Never invent rule IDs.
11. `docs/DESIGN.md` (uppercase) — visual language only. **Not** a behaviour spec.

**Naming trap:** `docs/DESIGN.md` (uppercase) is the Clay.com visual analysis. `requirements/design.md` (lowercase) is the behaviour spec; it is partial, with D2 and retrieval locked and D19 still open. They are different files.

---

## 3. Phase protocol — Forge end to end

Every phase loads the `forge` skill and follows its flow. The active checklist lives in `.forge/plan.md`; do not silently skip a stage. If a stage is skipped, keep it in the plan and write the reason next to it.

| Stage | What must happen | Exit gate |
|---|---|---|
| **Orient** | Read this file, `graphify-out/GRAPH_REPORT.md`, the phase’s normative docs, and the previous phase’s evidence. Confirm the working directory and `git log -20` once the build repo exists. | You can state the phase goal and the files in scope. |
| **Plan** | Write the phase checklist to `.forge/plan.md`: files, acceptance checks, test command, rollback. | Plan approved, or tiny-task exception recorded. |
| **Build** | Write changes to disk. Never answer with code in chat. | Each step has a check. |
| **Test** | Add or update tests for changed behaviour. Tests derive from the spec, not from the implementation. | The phase’s test command passes. |
| **Check** | Run the repo checks: `uv run pytest`, compile/import check, secret scan, synthetic-data scan. | All checks green, or failures recorded as blockers. |
| **Verify** | Prove the real artifact works: run the endpoint, open the viewer, inspect the trace, replay the demo. | Evidence is pasted into §7. Not “it should work.” |
| **Review** | Load `code-review`; review the diff. For security-sensitive work also load `security-reviewer`. | No unresolved critical/high finding. |
| **Graphify (owner opt-in)** | Run `graphify update .` only when the owner explicitly requests it. | If requested, refreshed report is read; otherwise leave graph artifacts untouched. |
| **Update** | Update this file: status, decisions, evidence, next action. | This file matches reality. |

**Forge flow to copy into `.forge/plan.md`:** `plan → build → test → check → verify → review → polish`. Risky work (auth, secrets, migrations, public API, deletes) also stops for approval at plan and before ship.

---

## 4. Graphify protocol (owner opt-in)

Graphify is a navigation aid, not a source of truth. Do not refresh it after every change. Read the existing `graphify-out/GRAPH_REPORT.md` during orientation when available; refresh it only when the owner explicitly asks. On this Windows machine, use:

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```

Never hand-edit `graphify-out/`. If an update is requested, inspect the refreshed report. Otherwise, do not spend time or tokens rebuilding it and do not treat it as a phase blocker.

---

## 5. UI loop — run until every frontend check passes

Load these skills for any viewer/UI work, in this order:

1. `ui-ux-architect` — WCAG 2.2 AA, Radix/Tailwind conventions, states, tokens.
2. `frontend-ui-engineering` — production-quality, accessible, responsive implementation.
3. `web-design-guidelines` — review the UI against the Web Interface Guidelines.
4. `impeccable` — polish, hierarchy, motion, edge cases.
5. `frontend-design` — only when choosing or challenging the visual direction.

Do not close a UI phase until all of the following are verified against the real `viewer.html`:

- [ ] All four async states exist and are visible: **loading / error / empty / success**.
- [ ] Responsive at **320, 768, 1440 px**; no horizontal scroll; timeline and trace JSON remain readable.
- [ ] Keyboard-only path works; focus is visible; no keyboard trap; skip link reaches main content.
- [ ] Colour is never the only signal; every state has text or an icon.
- [ ] Contrast is measured and passes WCAG 2.2 AA: body text ≥ 4.5:1, large text ≥ 3:1, UI boundaries ≥ 3:1.
- [ ] Touch targets are ≥ 44 × 44 px.
- [ ] Motion respects `prefers-reduced-motion`; no autoplay; no layout shift.
- [ ] Browser console has no errors; network panel shows no 4xx/5xx during the demo path.
- [ ] The three demo case IDs load without a list endpoint; a missing case shows the error state, not a blank page.
- [ ] `SYNTHETIC` is visible on every screen that shows case data.
- [ ] The nine-point viewer test in `docs/frontend-design.md §8` is re-run and recorded.

The loop is: change → run the checks → record evidence → if any box fails, fix and repeat. Do not move to the next phase with a failing UI box.

---

## 6. Current state (latest snapshot: 5 Dec 2026)

### Current snapshot

- The featured SNH-AI-05 workflow now explicitly links a synthetic decision, the generic Python SDK trace, signed outcome, and verified calibration update. **Problem fit for this demonstrated workflow: yes.** This does not claim full PRD/F8 attribution or universal auto-instrumentation.
- Latest local checks: server **183 passed / 3 skipped**; Python SDK **4**, linked caller **6**, TypeScript SDK **10** plus typecheck/build, chatbot **7**; generic viewer **60/60**, outcome UI **6/6**, linked decision browser **23/23**, isolated decision API **46/46**, legacy canvas **86/86 twice**. These are worktree results, not a clean-checkout/release-candidate result.
- Python/TypeScript SDK source and public APIs remain generic and unchanged. One stale TypeScript test expectation was corrected to assert the two internal-control IDs applicable to its fixture; no RBI hours citation belongs in that daytime DND/grievance case.
- Still open: exact-candidate clean-checkout verification; actual PPT/PDF and sub-five-minute video; Project ID/owner fields; logged-out repository/media access; organizer cutoff confirmation. Ollama/live generation and a fresh benchmark/app RSS measurement remain unavailable. Attribution is partial/heuristic.

### Historical implementation baseline (early Phase A; superseded by the later evidence log)

#### Historical completion notes (early Phase A)

- Context pack read in order; `requirements/01-prd.md` treated as authoritative.
- Context pack moved into `requirements/`; root now holds only `AGENTS.md` and `current-update.md` (plus `docs/`, `graphify-out/`, `.forge/`).
- `docs/techstack.md`, `docs/schema.md`, `docs/api-design.md` drafted and internally cross-checked.
- `docs/frontend-design.md`, `docs/rubric-coverage.md`, `docs/submission-checklist.md`, `docs/README.md` written.
- `docs/DESIGN.md` identified as a visual reference only; contrast ratios measured.
- Graphify initialized: `graphify-out/graph.json`, `GRAPH_REPORT.md`, `graph.html`.
- `454Y(4)` confirmed as the 08:00–19:00 contact-hours rule for the 21:00 block.
- Phase 1 skeleton built in `trustchain-ai/`: FastAPI app, `schema.sql` (6 tables), `db.py`, `main.py`, `seed.py` (79 cases), `validate_seed.py`, viewer shell (5 buttons), smoke tests. `uv sync` OK on Python 3.12.12; `/api/v1/health` returns `status=ok, db=ok, hmac_key_loaded=false, rag_mode=not_built`; `pytest -q` 2/2.
- Phase 2 deterministic core: `app/domain/{evidence,scorer,conflicts,confidence,mask,pipeline}.py` and a temporary `POST /api/v1/decisions/run`. 26 tests pass. Meera returns 62 (prior 70, posterior 50), medium, `verify_and_nudge`, blocked by `454Y(4)`, scheduled next day 09:00, e2e ≈1.1 ms. C-0002 one soft `CONFLICTING` (tier_delta 3); C-0004 hard `BALANCE_MISMATCH` → `escalate_human`; naive `context_time` → 422.
- Phase 3 retrieval + gate + LLM adapter: `app/ai/{rag,ollama_client,templates,full_pipeline}.py`, `app/domain/citation_gate.py`, corpus copied byte-identically to `data/rbi_guidelines.json`. 39 tests pass, 2 Ollama tests skip. `/health` reports `rag_mode=hybrid_rrf`, `ollama.reachable=false`. Meera skips retrieval/gate (`not_run`) and uses the template; C-0001 returns a scored top-5; the waiver refusal is proven by an injected-draft pipeline test.

### Remaining owner/external gates

- Ollama and `qwen2.5:1.5b` are unavailable in the current environment; live generation and provider token usage were not verified.
- A fresh scenario benchmark and application RSS measurement remain open. Withdrawn historical percentile/retrieval figures must not be reused.
- Reproduce the exact intended moved/untracked source from a clean checkout and verify the locally built wheel/app without editable monorepo imports.
- Produce/upload the actual PPT/PDF and sub-five-minute video; confirm Project ID and owner fields; test source/media links logged out; confirm the organizer's exact cutoff.

### Decisions — all locked (Phase A scope)

| ID | Decision | Current default | Status |
|---|---|---|---|
| **D2** | Soft vs hard conflict routing | hard = `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`, or `CONFLICTING` with `tier_delta = 0` and `highest_tier <= 2`; soft = all other conflicts; any conflict → `route != act`; soft caps at `verify_and_nudge`; hard escalates. Meera (Tier 1 vs Tier 3) is soft. | **LOCKED** |
| **D19** | Confidence components (Completeness, Agreement, Freshness, 0.85-vs-0.15) | Defined in `requirements/design.md` §3 | **LOCKED** |
| **D20** | Hybrid retrieval (Phase A: RRF only; V2: FlashRank + policy reranker) | `bm25s` + FastEmbed + RRF (k=60) top-5; FlashRank + policy reranker deferred to V2 with benchmark; RAGAS dev-only | **LOCKED** |
| **D10** | Add `GET /api/v1/calibration` as route 8 | add it (returns empty structure until outcomes) | **LOCKED** |
| **D11** | Viewer hardcodes the demo case IDs | hardcode the 5 buttons `C-0001`..`C-0005`; no list route | **LOCKED** |
| **D15** | `outcome.predicted` mapping | automated contact (`whatsapp_message`, `sms`, `outbound_call`) → `pay_within_48h`; `human_review`, `no_action`, `in_person_visit`, `demand_notice` → `no_prediction` | **LOCKED** |
| **D16** | Conflict penalties | `CONFLICTING 18` · `PENDING_SETTLEMENT 0` · `MINOR_DRIFT 5` · `BALANCE_MISMATCH 20` · `DISTRESS_OVERRIDE 25` | **LOCKED** |
| **D17** | Freshness TTLs + weekly cap | 24 h (money/payment status) · 720 h (consent) · 168 h (contact event) · 72 h (generic); cap 3 per 7 days | **LOCKED** |
| **D18** | Balance-delta operator | `MINOR_DRIFT` only when both `< ₹10` and `< 1%`; otherwise `BALANCE_MISMATCH` | **LOCKED** |
| **D9** | Insurance domain mapping | **LOCKED** in `requirements/design.md §0`: source mapping table (`policy_document`→ledger role, `claims_adjuster_note`→note role, `claimant_statement`→self-report role), mask no-op, seed case C-0004 expects one hard `BALANCE_MISMATCH` | **LOCKED** |
| **F8** | Error attribution | **Cut for Phase A** (PRD cut order); V2 in `trustchain-ai-updated-tech-stack.md` | **CUT** |
| **F4** | Brier score + 3-bin calibration table | **V2** (Phase A: prior + posterior + final only; per-outcome `brier_error` still stored because the schema requires it) | **CUT** |
| **D21** | Public repo hygiene + provenance | Repo is live but **private until Phase 8** (D24). Fresh-slate originality is the single truth in every doc (no reuse claim). Product root README, LICENSE, third-party notices, LF-pinned shell scripts. See Phase 0.8. | **LOCKED** |
| **D22** | Three added phases | 0.8 repo hygiene (before Phase 1), 6.5 verification/provenance audit (before packaging), 7.5 rehearsal/failure drills (before freeze). | **LOCKED** |
| **D23** | `docs/DESIGN.md` in the public repo | **Keep (option A)** — it is a design reference, not copied code; `frontend-design.md` already records that only colour/spacing tokens were adapted. Not used in the PPT. Reversible with one `git rm --cached` if preferred. | **LOCKED** |
| **D24** | Repo visibility timing | Repo stays **private** through the build; flips to **public once** in Phase 8 after the freeze tag, followed by a logged-out clone of the tag. Deferring is safe: a 2 Dec scan of all history found no `.env`, key, credential or DB. The flip is a hard submission gate, not a note. | **LOCKED** |

### Seed-count change (recorded 2 Dec 2026)

Phase 2 requires four edge fixtures beyond the three PRD demo cases — `C-0006` (₹5 drift → `MINOR_DRIFT` only), `C-0007` (settlement lag → `PENDING_SETTLEMENT`), `C-0008` (distress override), `C-0009` (after-hours consent granted bypass) — plus the D9 insurance case `C-0004` and the waiver-trigger case `C-0005` (Phase 3 gate + Beat 2). Seed totals become **79 cases** (50 base + 9 demo/fixture + 20 replay). `docs/schema.md §7` and every phase acceptance assert use 79. `requirements/feats.md` is retired (behaviour lives in `requirements/design.md`; acceptance lives in `docs/verification.md`).

### Submission blockers

- Project ID source/format unknown; single placeholder is the registration ID `SNH-YLVDNAQT`. Email `support@spectov.in` (Phase 0.8 Task 0.8.7).
- Exact 6 Dec cut-off time/timezone unknown; plan to submit by noon IST.
- Video host not chosen; YouTube unlisted is the fallback.
- **GitHub repo exists but is PRIVATE** (`https://github.com/nishanthere10/trust-chain`). Decision D24: keep it private until the Phase 8 freeze, then flip to PUBLIC and prove a logged-out clone before submitting.
- **Resolved:** RecoverIQ reuse question — fresh slate, no reuse (PRD decision log).
- PPT Drive link does not exist yet.
- Ollama is not installed; the LLM path is unavailable until the 30-minute install box is done. Phase 3 ships the client and template fallback; `/health` reports `ollama.reachable=false` and the gate refusal path is proven by an injected-draft test.

---

## 7. Phase map (Phase A: Hackathon 2–6 Dec)

| Phase | Scope | Status |
|---|---|---|
| 0 | Context pack, docs, rubric audit, graph | **DONE** |
| 0.5 | Phase protocol, Graphify, Forge/UI gates | **DONE** |
| 0.6 | D2 conflict-routing lock in `requirements/design.md` + docs | **DONE** |
| 0.7 | Phase A scope lock: D19 confidence, D20 retrieval (RRF only), F8 cut, Brier/3-bin V2 | **DONE** |
| 0.8 | **Public repo hygiene** (repo is live): provenance fix, product root README, LICENSE/notices, `.gitattributes`, repo settings, support email | **DONE** (support email deferred) |
| 1 | Repo skeleton: `pyproject.toml`, app layout, `schema.sql`, `/health`, seed 79, `validate_seed.py` | **DONE** |
| 2 | Deterministic core: evidence, scorer, 4 conflicts, **confidence (prior+posterior+final)**, mask | **DONE** |
| 3 | RAG (bm25s+FastEmbed+RRF) + citation gate + Ollama JSON mode | **DONE** |
| 4 | Trace chain (HMAC + `__head__`) + all 8 API routes + tamper verify + concurrent-append safety | **DONE** |
| 5 | Viewer UI (functional: hero, evidence, conflicts, confidence, policy, trace, outcome) + contrast check | **DONE** |
| 6 | Seed data (79 cases), 20-case replay, benchmark, pytest suite, `demo.sh`, offline-mode proof | **DONE** |
| 6.5 | **Verification & provenance audit**: F1–F12 evidence matrix, threat model, adversarial tests, seed validator | **DONE** (included in Phase 6) |
| 7 | README, PPT, video script, submission package | **DONE** |
| 7.5 | **Rehearsal & failure drills**: 8 drills, judge Q&A sheet, backup set | **DONE** (fresh-clone test passed) |
| 8 | Freeze, fresh-clone test, submit | **DONE for the earlier Phase A snapshot only** |

This phase map is historical. Its earlier fresh-clone result does **not** verify the current moved/untracked worktree; the exact current candidate remains an owner gate.

---

## 8. Evidence log

| Date | Command / check | Result |
|---|---|---|
| 2 Dec 2026 | `graphify update .` | clean rebuild: ~290 nodes, ~270 edges, 21 communities; report + HTML written |
| 2 Dec 2026 | D2 doc assertion check | 14/14 PASS: predicate, route cap, Meera soft case, schema fields, all status rows |
| 2 Dec 2026 | D2 cross-doc review | clean after fixing the PRD quote and the no-conflict route-threshold row; no remaining contradictions |
| 2 Dec 2026 | `graphify update .` (D2) | 20 files, 300 nodes, 281 edges, 20 communities; `requirements/design.md` is in `graph.json` |
| 2 Dec 2026 | Read `GRAPH_REPORT.md` (pre-D2) | 19 files, ~35.9k words, 100% EXTRACTED; both new files are communities |
| 2 Dec 2026 | `graphify query "phase protocol…"` | found `current-update.md`, `AGENTS.md`, and `.forge/plan.md` nodes |
| 2 Dec 2026 | Protocol file checks | 30/30 PASS (sections, decisions, links, graph coverage, secret patterns) |
| 2 Dec 2026 | `454Y(4)` corpus check | rule exists; 08:00–19:00 contact hours |
| 2 Dec 2026 | Contrast check | white/pink 3.14, white/coral 2.80, ink/pink 6.30, ink/coral 7.07 |
| 2 Dec 2026 | Web research (hybrid RAG) | 2026 sources agree on BM25+dense+RRF+cross-encoder; `bm25s` and FlashRank selected; RAGAS dev-only |
| 2 Dec 2026 | RAG stack doc assertions | 21/21 PASS: bm25s, FlashRank, RAGAS dev-only, RRF, policy reranker, fallbacks, metadata |
| 2 Dec 2026 | Rule-ID corpus check | all rule IDs in edited docs exist in `requirements/05-rbi-guidelines.json` |
| 2 Dec 2026 | RAG stack review | two read-only reviews; fixed source-of-truth wording, modelled-number labels, canonical rule IDs, `rag_mode` enum, fallback blend, calibration bins, stale benchmark status |
| 2 Dec 2026 | `graphify update .` (RAG stack) | 21 files, 315 nodes, 295 edges, 22 communities; `docs/benchmark.md` and retrieval sections in graph |
| 2 Dec 2026 | Phase A scope lock | D19 confidence components locked in `design.md` §3; D20 retrieval = RRF only (FlashRank/policy reranker V2); F8 attribution cut; Brier/3-bin V2; docs updated across techstack, api-design, rubric-coverage, benchmark, current-update |
| 2 Dec 2026 | D19 + D9 deepening | `design.md` §3.2 per-field normalization table + weighted-median Agreement + TTL table; §0 D9 insurance mapping locked (source table, mask no-op, seed C-0004) |
| 2 Dec 2026 | Phase-plan gap review | 15 gaps found (waiver trigger, D15 mapping, context_time parsing, golden 20 queries, 11 UI checks, Brier NOT NULL, etc.) — all fixed by rewriting phases 1–8 with startup rituals, time estimates, code contracts, edge cases, given/when/then tests |
| 2 Dec 2026 | Phase-plan assertion check | 123/123 PASS (9 mandatory sections × 8 phases + decision/fixture/golden-set cross-checks + no invented rule clauses) |
| 2 Dec 2026 | Phase-set gap review (2nd pass) | 3 new phases added (0.8 public-repo hygiene, 6.5 verification audit, 7.5 rehearsal drills); 12 findings fixed: RecoverIQ reuse claim removed from public docs (rules §08 risk), root README made product-facing, LICENSE/notices/gitattributes added, Project ID fallback unified, video beat order aligned to PRD §9, test-count wording unified, rubric F11 73→79, D9/D19 marked LOCKED, rival table links+survey date, concurrency safety in Phase 4, contrast checker in Phase 5, seed validator in Phase 1 |
| 2 Dec 2026 | Public repo initial push | `main` = a8ee92c then 7f68ad2; remote `github.com/nishanthere10/trust-chain`; git protocol written into AGENTS.md §6 |
| 2 Dec 2026 | Public-repo legal hygiene | `LICENSE` (MIT), `THIRD_PARTY_NOTICES.md` (models + packages + rules + data), `docs/provenance.md`; `docs/DESIGN.md` kept as a reference (D23); root README links resolve |
| 2 Dec 2026 | Repo history secret scan | `git log --all -p` for key/token/private-key patterns and `git log --all --diff-filter=A --name-only` for `.env`/`.pem`/`.key`/`id_rsa`/DB: **no matches**. Repo can be made public later with no retroactive exposure (D24). |
| 2 Dec 2026 | `graphify update .` (phase plans) | 538 nodes, 506 edges, 32 communities; report newer than all edits |
| 2 Dec 2026 | Phase 1 `uv sync` | 116 packages resolved; Python 3.12.12; `uv.lock` written |
| 2 Dec 2026 | Phase 1 seed + validator | `seeded cases=79 evidence=245 consent=81`; `validate_seed.py` exit 0 (6 tables, IST timestamps, tiers, C-0002/4/5/6/7/8/9 fixtures) |
| 2 Dec 2026 | Phase 1 pytest | `2 passed in 0.26s` (schema idempotency, seed counts + contract) |
| 2 Dec 2026 | Phase 1 live verify | `/api/v1/health` → `status=ok, db=ok, hmac_key_loaded=false, rag_mode=not_built`; `/` → 200, 5,793 bytes, badge + 5 buttons + 8 step sections |
| 2 Dec 2026 | Phase 1 self-review | 2 defects fixed: validator expected a non-existent `policy_rules` table; C-0002 claim lookup picked the 15:00 note instead of the 14:10 claim |
| 2 Dec 2026 | `graphify update .` (Phase 1) | 688 nodes, 715 edges, 43 communities; code nodes for `app/`, `scripts/`, `tests/` in `graph.json` |
| 3 Dec 2026 | Phase 2 pytest | `26 passed` (24 deterministic + 2 smoke) in 0.84 s |
| 3 Dec 2026 | Phase 2 live checks | Meera 62/medium/verify_and_nudge, block + 454Y(4) + 2026-12-03T09:00, e2e 1.1 ms; C-0002 soft CONFLICTING tier_delta 3; C-0004 hard BALANCE_MISMATCH → escalate_human; naive time 422; C-0006/7/8/9 fixtures; 3× determinism identical |
| 3 Dec 2026 | Phase 2 fixture alignment | C-0003: T3 CRM note + T1 balance + dpd 65 so design.md §1.4 soft conflict and D19 final 62 emerge from formulas; C-0008 `ACTIVE_FOLLOWUP`; C-0006 `settlement_feed` tier 2 |
| 3 Dec 2026 | Phase 2 self-review | fixed C-0006 tier mismatch (T1→T2) and DND consent lookup for channel-less actions; no LLM/RAG imports in `app/domain` |
| 3 Dec 2026 | `graphify update .` (Phase 2) | 820 nodes, 1087 edges, 50 communities; six domain modules in `graph.json` |
| 3 Dec 2026 | Phase 3 pytest | `39 passed, 2 skipped` (Ollama absent) in 7.88 s; `test_rag.py` 6, `test_gate.py` 7 |
| 3 Dec 2026 | Phase 3 retrieval | `hybrid_rrf` over 26 rules; query "contact hours 9 PM call" → `454Y(4)` rank 1; waiver query → `454Z(8)` rank 1; corpus byte-identical |
| 3 Dec 2026 | Phase 3 live checks | health `rag_mode=hybrid_rrf`, Ollama false; Meera 62 + `not_run` + template; C-0001 scored top-5; C-0004 insurance retrieval + hard conflict; 3× determinism; e2e ≈2.3 ms |
| 3 Dec 2026 | Phase 3 deviations | Ollama not installed (template path only); live C-0005 gate is `not_run` per api-design §4, refusal proven by injected-draft test; index warms at startup + `seed.py` CLI, not inside `seed()` |
| 3 Dec 2026 | `graphify update .` (Phase 3) | 914 nodes, 1372 edges, 54 communities; ai modules and gate in `graph.json` |
| 4 Dec 2026 | Phase 4 pytest | `67 passed, 2 skipped` (Ollama absent) in 29.8 s; `test_trace_api.py` 25 tests |
| 4 Dec 2026 | Phase 4 live checks | health `rag_mode=hybrid_rrf`, key loaded; Meera 62 + `not_run` + template; trace chain seq/link/anchor; tamper edit/truncate/swap/gap/key all detected; 4× concurrent appends unique seqs; outcome C-0003 brier 0.1444, bucket alpha=3.0 beta=2.0; human-review 409 NO_PREDICTION; calibration 3 bins + bucket |
| 4 Dec 2026 | Phase 4 self-review | canonical bytes hashed verbatim; anchor formula `HMAC(key, "HEAD:" + head_hash)`; outcome predicts from `policy_check.final_action`; bucket alpha/beta carry alpha0+successes; `check_same_thread=False` for test client safety; problem envelopes RFC 9457; ACTUAL_INVALID mapped; HMAC_KEY_MISSING for chain endpoints; 64 KB body cap; no-store headers |
| 4 Dec 2026 | `graphify update .` (Phase 4) | 1080 nodes, 1850 edges, 62 communities; trace, outcomes, routes in `graph.json` |
| 4 Dec 2026 | Phase 5 viewer | Hero + 5 demo cases, Decision/Evidence/Conflicts/Confidence/Policy/Reasoning/Trace/Outcome sections; API-integrated; design.md palette tokens; contrast AA verified |
| 5 Dec 2026 | Phase 6 replay | `scripts/replay.py` → 20 outcomes recorded, 5 buckets touched, calibration `n=21`, brier=0.256 |
| 5 Dec 2026 | Phase 6 bench | 3 scenarios: mask-hit p95=1.0ms, full LLM p95=25ms, conflict+waiver p95=31ms; all under budget |
| 5 Dec 2026 | Phase 6 eval | `scripts/eval_rag.py` → Recall@5=1.0, MRR=1.0, Exact=1.0 (gate PASSED) |
| 5 Dec 2026 | Phase 6 tests | 73 passed, 3 skipped (Ollama absent); 6 PRD core tests green |
| 5 Dec 2026 | Phase 6 demo | `bash demo.sh` → 7 steps + tamper check all green; seed→server→run→verify→tamper |
| 5 Dec 2026 | `graphify update .` (Phase 6) | 1070 nodes, 1740 edges, 60 communities; replay, bench, eval, demo in `graph.json` |
| 5 Dec 2026 | Phase 7 README | `trustchain-ai/README.md` — full API, architecture, benchmarks, honesty rules, seed data |
| 5 Dec 2026 | Phase 7 PPT | `docs/ppt-outline.md` — 12 slides, 3 min, problem→architecture→demo→chain→outcomes→bench→retrieval→honesty→checklist |
| 5 Dec 2026 | Phase 7 video | `docs/video-script.md` — 3:00 script, screen capture + voiceover, production notes |
| 5 Dec 2026 | Phase 7 benchmark | `docs/benchmark.md` — filled with measured numbers (p50/p95, Recall@5=1.0, MRR=1.0) |
| 5 Dec 2026 | Phase 8 fresh-clone | Fresh clone → `uv sync` → `seed.py` → `pytest -q` → **73 passed, 3 skipped** |
| 5 Dec 2026 | `graphify update .` (Phase 7/8) | 1101 nodes, 1838 edges, 72 communities |
| 3 Dec 2026 | V2 Agentic + MCP + TS SDK + Forge/UI Audit | Python `pytest -v`: **94 passed, 3 skipped**; TS `vitest`: **4 passed** (`tsc` + `tsup` ESM/CJS/DTS clean); `validate_seed.py` PASS; `compileall` + secret scan clean; fixed parameterized Cypher (`graph_store.py`), pack regex validation (`packs.py`), and `viewer.html` 44px touch targets + SVG edges + async states + URL sync (live Chrome visual check unverified: `DevToolsActivePort` not enabled). |
| 3 Dec 2026 | M1 baseline recorded | Python `pytest -q`: **107 passed, 3 skipped** (Ollama absent) in 202s; TS `vitest`: **7 passed**. Matches plan baseline `f79757d` counts. |
| 3 Dec 2026 | M1 hardening tests | `tests/test_milestone1_hardening.py`: **10/10 passed** — spoofed `Host` → 401; `approve_run` scoped single-use lease (git_push unblocks once, then re-blocks; force_push/destructive stay blocked); outcome buckets under domain action (never `human_approve`); MCP `_ensure_db` once per DB path; `/mcp` HTTP mount 401 on non-loopback. |
| 3 Dec 2026 | M1 full suite | `uv run pytest -q`: **117 passed, 3 skipped** (107 baseline + 10 M1, 0 failures); `compileall -q` clean; `validate_seed.py` PASS (79 cases); TS `vitest`: **8 passed** (redaction parity bearer/SSN/Aadhaar + lockfile cleanup); `tsc --noEmit` clean. |
| 3 Dec 2026 | M1 live LLM provider check | `available_providers()`: no cloud key configured, Ollama daemon unreachable → no live token/latency measurement possible; `docs/benchmark.md` records the honest "no provider on 3 Dec 2026" note, existing measured numbers unchanged. |
| 3 Dec 2026 | `graphify update .` (M1) | Rebuilt: 2930 nodes, 6061 edges, 229 communities; new `test_milestone1_hardening.py` etc. in graph. |
| 3 Dec 2026 | M1 review fixes | Full suite **118 passed, 3 skipped**; fix `10b4d5f` `fix(security,learning): honor destructive override on explicit target approvals` — approve_run reads latest blocked step even with explicit `target_action`; `_lease_allows_observation` no longer honors consumed approval-bound tokens; regression tests added. |
| 3 Dec 2026 | M2 simulator tests | `tests/test_policy_simulator.py`: **4/4 passed** — determinism (deep-equal minus `sim_ms`), read-only (6 tables row counts unchanged), threshold 95 catches crafted failed run (`CAUGHT_FAILURE`), `require_citations` adds `ADDED_FRICTION` for success run, API `200/404/422`. |
| 3 Dec 2026 | M2 full suite | `uv run pytest -q`: **122 passed, 3 skipped** (0 failures); `compileall -q` clean; `validate_seed.py` PASS (79 cases). |
| 3 Dec 2026 | `graphify update .` (M2) | Rebuilt: 2964 nodes, 6148 edges, 245 communities; `pack_evals.simulate_pack_policy` + `POST /packs/simulate` + viewer simulator in graph. |
| 3 Dec 2026 | M3 proxy tests | `tests/test_mcp_proxy.py`: **5/5 passed** — conflict-block of unverified `git_push` (+ `approve_hint`), scoped lease allows one push then re-blocks, read-only fast-path creates no step, destructive `rm -rf` blocked with secret redacted in ledger, tool passthrough + `trustchain_proxy_status` verified. |
| 3 Dec 2026 | M3 demo | `uv run python examples/mcp-proxy/demo_proxy.py` → **DEMO PASSED** (exit 0): run_tests records Tier-1 failed; git_push blocked live on Tier-1 vs LLM-memory conflict; run_shell `rm -rf` blocked + `[REDACTED:SECRET]` in ledger; scoped approve → git_push succeeds once (pushed_count=1), second push re-blocked; HMAC chain verified (6 blocks). |
| 3 Dec 2026 | M3 full suite | `uv run pytest -q`: **127 passed, 3 skipped** (0 failures); `compileall -q` clean; `validate_seed.py` PASS (79 cases). |
| 3 Dec 2026 | `graphify update .` (M3) | Rebuilt: 3038 nodes, 6362 edges, 238 communities; `app/mcp/proxy.py`, `examples/mcp-proxy/` in graph. |
| 3 Dec 2026 | M3 deviation (recorded) | Windows nested-MCP-stdio subprocess spawning is unreliable in this environment, so `demo_proxy.py` runs the firewall pipeline in-process (deterministic, cross-platform, exit 0). The CLI `trustchain-mcp proxy --upstream-arg …` remains the real deployment path and is unit-tested (`tests/test_mcp_proxy.py`). |
| 3 Dec 2026 | E2E harness | `scripts/e2e_live.py`: **45/45 API checks** against a live seeded server on `:8080`; `scripts/check_viewer_js.py`: inline JS `node --check` rc=0, 19/19 interactive controls bound (`sim-presets` is a container, exempt); report at `docs/e2e-report.md`. Browser click-through remains manual (no desktop browser attached to the agent harness). |
| 3 Dec 2026 | Premium UI + scalability pass | `viewer.html` design system rebuilt: canvas/panel/inset depth, two-level shadows, inline SVG icons, skeleton + empty states, press/focus/hover states, themed scrollbars, reduced-motion support. Vendor JS lazy-loaded on first use: first-load transfer **432 KB → 148 KB (−66%)**. `/api/v1/runs` now serves a `blake2b` ETag and `304` on `If-None-Match`; live poll pauses on hidden tabs. `docs/scalability.md` records the measured baseline and the Postgres/Qdrant-server migration path. |
| 3 Dec 2026 | UI pass tests | `uv run pytest -q`: **127 passed, 3 skipped** (0 failures); ETag assertions added to `test_agent_runs.py` (unchanged list → 304 + empty body, new run busts ETag); `check_viewer_js.py` clean. |
| 3 Dec 2026 | UI motion + dark-mode pass | Added a CSS-only motion layer (no Framer Motion — React dependency + ~30–50 KB would break the single-file/no-build constraint): staggered list entrance, bar-grow, verdict flash, case-list cascade, all gated by the existing `prefers-reduced-motion` block. Dark mode fixed: `--data-teal` token (light `#123c3b` / dark `#8fd0c2`) for data-viz, dark hero-verify/blocked surfaces, chart theme token switches. Headless Edge CDP: 0 overflow at 360/390/768/1024/1280/1440 px, all 7 views × light/dark, theme toggle persists across reload, mobile drawer + Ctrl+K palette open/close verified, no console errors. `node --check` rc=0. |
| 3 Dec 2026 | UI a11y audit + fixes | frontend-ui-engineering audit: command palette now traps focus and restores it to the opener on close (Escape/backdrop/execute); tabs follow WAI-ARIA APG (roving tabindex, Arrow/Home/End keys, `aria-controls`/`aria-labelledby`); corpus ingest form inputs got visible labels + required indication (was placeholder-only, WCAG F82); `aria-expanded` on drawer/collapse toggles; `aria-current="page"` on the active nav item; duplicate `<h1>` removed from runs view; in-table compact buttons raised 30→34px. CDP-verified: tab arrows move focus+selection, palette Tab stays inside + focus restored, drawer `aria-expanded` flips, no console errors. `node --check` rc=0; `pytest -q` 127 passed / 3 skipped. |
| 3 Dec 2026 | Live Canvas B0–B9 + review fixes | `viewer.html` single-file canvas (no new deps, first-load unchanged 148 KB): shared `renderFlowCanvas` (dagre LR + layered fallback), `buildTraceFlow`/`buildRunFlow`, node anatomy 168×56 with status-icon/duration/tokens badges, detail card (popover/bottom-sheet, metrics equal API JSON, evidence/rules/conflicts/HMAC sections, jump-to-span), path ignition + pulse (reduced-motion static fallback), fullscreen focus mode (pinned `SYNTHETIC` + case/trace chrome, focus trap + restore), viewBox pan/zoom (wheel-to-cursor, drag, buttons, clamps 0.5×–3×, arrow keys), `routeEscape` precedence card→focus→palette→drawer, runs canvas incl. >40-step collapse. Verification: `pytest -q` 133 passed / 3 skipped (canvas contract tests; one known isolated `test_gate` timing flake passes on re-run), `node --check` rc 0, `e2e_live.py` 45/45, headless Edge CDP harness `.forge/canvas-cdp.mjs` **68/68** (card metrics equality, focus/Esc order, zoom clamps/reset, drag pan, reduced-motion emulation, runs N-node + collapse via injected 45-step payload, responsive × theme matrix 360–1440 × light/dark 0 overflow / 0 console errors). Two-axis `code-review` findings all fixed (host restore, card-in-overlay trap, `+ − 0` keys, exit/entrance motion, rAF throttle, 44px targets, pill visible on mobile, scroll lock, `routeEscape` reuse). Commits `e1d2045` → `47d7147` plus the canvas review-fix commit; all pushed to `main`. |
| 3 Dec 2026 | Live Canvas enhancement pass | Owner feedback post-review: canvas still reads flat and the live canvas code could be written much better. Focused polish pass on the Live Canvas surface (no behaviour/API change): canvas pane gains token-based dot-grid background; node geometry cleaned to a single `<g>` with `rx=10`; edges get round linecaps + consistent stroke width; selected node accent stroke + glow; canvas entrance animation restored (`flowRiseIn`, ≤7-child stagger) via the global reduced-motion gate; drag-pan logic de-duplicated into one `applyFlowDrag` path (rAF throttle kept); detail card gains status pill in header + token-total stat (plus a `statusWord` scoping bug found by the CDP harness and fixed). Verification: `check_viewer_js.py` rc=0; `pytest -q tests/test_viewer_canvas.py` **6/6**; headless Edge CDP `.forge/canvas-cdp.mjs` **68/68**; `scripts/e2e_live.py` **45/45**. |
| 3 Dec 2026 | Guided Decision Flow canvas | Desktop uses a 3-row serpentine path with direction-aware links; ≤420px uses readable single-column stages and side-routed related links. Added progress summary, Start/Previous/Next/View details, keyboard stage movement, and related-link toggle state; retained focus mode, detail card, pan/zoom, reduced-motion behavior, and run canvas. Verification: `uv run pytest -q` **134 passed, 3 skipped**; `scripts/check_viewer_js.py` rc 0; `scripts/e2e_live.py` **45/45**; isolated headless Edge `.forge/canvas-cdp.mjs` **86/86** (guide controls, keyboard, card, focus/Esc, pan/zoom, runs, reduced motion, responsive 320–1440px light/dark, 0 overflow, zero JS errors; mobile node width ≥185px). Real 1440px desktop and 320px mobile captures reviewed. Final Graphify `update . --force`: **3,157 nodes, 7,124 edges, 168 communities across 150 files**; stale nodes removed by the clean rebuild and refreshed `graphify-out/GRAPH_REPORT.md` read. Non-blocking extractor warnings: `tree_sitter_sql` is unavailable for one SQL file; six code files yielded no symbols. |
| 3 Dec 2026 | Domain-agnostic trace debugger plan | `.forge/plan.md` contains the cross-codebase implementation plan and non-breaking acceptance gates; owner approval pending, no implementation started. `git diff --check` clean. Graphify refreshed after the plan/current-update edits (3,182 nodes, 7,157 edges, 163 communities); existing uncommitted canvas work preserved. |
| 3 Dec 2026 | Trace debugger planning defaults | Owner accepted TypeScript + Python, metadata-first/opt-in redacted content, local/self-hosted default, on-demand text narration with explicit consent, environment-only keys, deferred TTS, and post-freeze timing. Pivot approval, normative PRD update, and implementation remain open. `git diff --check` clean; Graphify rebuilt at 3,182 nodes, 7,157 edges, 163 communities and the refreshed report includes the plan. |
| 3 Dec 2026 | Generic trace debugger validation + fixes | Full `uv run pytest -q`: **152 passed, 3 skipped** (Ollama unavailable); TS SDK **10 passed** with typecheck + ESM/CJS/DTS build; Python SDK **4 passed** + compileall. Live `.forge/trace-replay-cdp.mjs`: **12/12** authenticated TS SDK/API/Edge checks, including 45-event replay, partial capture, paging/window navigation, pause/seek, responsive 320/768/1024/1440 light/dark, settled hero contrast **18.41:1**, correct heading, and zero browser errors. Fixed malformed Traces `<h1>` markup and made the screenshot wait for the theme transition to settle. `check_viewer_js.py` syntax passes; it retains the `sim-presets` container-reference warning. Python live integration, keyboard-only replay evidence, legacy canvas CDP rerun, onboarding/doc reconciliation, and broader release gates remain open. No Graphify refresh or commit. |

---

## Ponytail Review (4 Dec 2026 — applied to Phases 1–4)

**Level: full** — smallest complete change; question every abstraction.

### What was skipped / could be deleted

| Area | Finding | Risk if removed |
|------|---------|-----------------|
| `app/domain/` (10 files) | Many are single-function wrappers (`evidence.py`, `mask.py`, `conflicts.py`, `scorer.py`, `confidence.py`, `pipeline.py`). Could be 2–3 files: `domain/core.py` (evidence+graph), `domain/decide.py` (score+conflict+mask+confidence), `domain/audit.py` (trace+outcomes). | None — behaviour unchanged; only import paths shift. |
| `app/ai/full_pipeline.py` | 150 lines handling both template + Ollama paths. Ollama is not installed; template path is what runs. Could be ~40 lines: run deterministic, if masked → template, else → retrieve → template (since Ollama unavailable). | Low — only removes dead Ollama branch; template path is proven. |
| `app/api/routes.py` | 6 routes in separate file. Could live in `main.py` (already has health + viewer). | None — fewer files, same endpoints. |
| `app/domain/trace.py` + `outcomes.py` | Both define `_begin_immediate(conn)`. Should be a shared `db.begin_immediate(conn)` in `db.py`. | **DONE** — shared `begin_immediate` in `db.py` |
| `app/db.py` | `check_same_thread=False` added only for FastAPI `TestClient` thread migration. Production doesn't need it. | Low — only affects test isolation; safe to keep but flag as test-only. |
| `scripts/seed.py` | 350 lines of inline fixture data for 79 cases. Could be JSON fixtures + a 30-line loader. | None — data unchanged; only format shifts. |
| `HTTP_TITLES` dict in `routes.py` | Duplicates `http.HTTPStatus` phrases. Use `from http import HTTPStatus; title = HTTPStatus(status).phrase`. | **DONE** — replaced with `http.HTTPStatus` |
| `app/ai/ollama_client.py` | 120 lines for a client that's never used (Ollama not installed). Could be a 10-line stub or deleted until needed. | **DONE** — stubbed to 30 lines |
| `app/ai/rag.py` `RetrievalResult` | Carries `sparse_top`, `dense_top`, `fused_top`, `reranked_top`, `scores`. Only `reranked_top` and `scores` are used downstream. | None — unused fields add noise. |
| `run_full_pipeline` `timing` dict | Passed through 3 layers just for `e2e_ms` in trace. Could store `e2e_ms` directly on `FullPipelineResult`. | None — minor cleanup. |

### What needs a test / assert (ponytail rule)

| New logic | Self-check added? |
|-----------|-------------------|
| Trace chain canonical bytes → verify hashes stored string | ✅ `test_canonical_bytes_are_stable` |
| `check_same_thread=False` for tests | ⚠️ No test proving prod still works without it |
| `final_confidence` helper extracted | ✅ Used in `confidence.py`, `trace.py`, `outcomes.py`, `routes.py` |
| Shared `begin_immediate` | ✅ Used in `trace.py`, `outcomes.py` |

### One-liner simplifications (completed)

1. ✅ Shared `begin_immediate` in `db.py` — used by `trace.py`, `outcomes.py`
2. ✅ `HTTP_TITLES` → `http.HTTPStatus` in `routes.py`
3. ✅ `ollama_client.py` stubbed to 30 lines (Ollama not installed)
4. Deferred to Phase 6: merge `domain/` into 3 files, move `routes.py` → `main.py`, trim `RetrievalResult`, drop `timing` dict
4. Add `_begin_immediate` to `db.py`, remove from `trace.py`/`outcomes.py`.
5. Replace `HTTP_TITLES` with `http.HTTPStatus`.
6. Make `seed.py` data-driven (JSON fixtures).
7. Trim `RetrievalResult` to used fields only.
8. Drop `timing` dict — put `e2e_ms` on result directly.

### Risk the user must know

- **None of these are bugs** — every feature works and is tested.
- Each simplification is a *refactor*, not a behaviour change.
- Doing them now (Phase 5) avoids carrying dead code into the viewer.
- Estimated effort: ~2 hours total, can be interleaved with viewer work.

---

## 10. Final Submission Status (5 Dec 2026)

**TrustChain AI — SNH SpectoV 2026, Problem `SNH-AI-05`, Reg `SNH-YLVDNAQT`**

### Project Status: **SDK-linked demo verified locally; final source freeze and submission artifacts remain**

The phase table below is a historical record from the earlier baseline. Its commits and fresh-clone result do not describe the current moved/untracked candidate.

| Phase | Description | Status | Commit |
|-------|-------------|--------|--------|
| 0–0.8 | Context pack, docs, D2/D19/D20 locks, public repo hygiene | ✅ DONE | `bc9f251` |
| 1 | Skeleton: FastAPI, schema, seed (79 cases), health, viewer shell | ✅ DONE | `bc9f251` |
| 2 | Deterministic core: evidence→scorer→conflicts→mask→confidence | ✅ DONE | `ebabc7d` |
| 3 | RAG + citation gate + Ollama stub | ✅ DONE | `5f82f7f` |
| 4 | HMAC-SHA256 audit chain + 8 endpoints + tamper verify | ✅ DONE | `8b90150` |
| 5 | Viewer UI (8 sections, design.md tokens, WCAG AA) | ✅ DONE | `58052e5` |
| 6 | 20-case replay, benchmarks, golden RAG eval, 6 core tests, demo.sh | ✅ DONE | `4e66de0` |
| 7 | README, PPT outline, video script, benchmark.md | ✅ DONE | `85c5e4c` |
| 8 | Fresh clone test passed (73 passed, 3 skipped) | ✅ DONE | `3b9f41c` |

### Current verified checks

- Server suite: **183 passed, 3 skipped** with a temporary synthetic HMAC key; Ollama tests skipped because the local provider is unavailable.
- Python SDK: **4 passed** and compileall passed. Linked caller: **6 passed**. TypeScript SDK: **10 passed**, typecheck and ESM/CJS/DTS build passed. Chatbot: **7 passed**.
- Real-browser results: generic viewer **60/60**; outcome ledger **6/6**; SDK-linked decision/outcome journey **23/23**; isolated decision/API flow **46/46**; legacy canvas **86/86 on two repeated runs**.
- The SDK-linked verifier built/installed a local Python wheel in a temporary consumer and checked capture-disabled, invalid-auth, unavailable-server, and stalled-server equivalence. It did not publish a package or use a repository DB/key.
- Historical legacy benchmark timings and retrieval scores are withdrawn. App RSS, live Ollama generation, chatbot quality, and clean-checkout reproduction remain unverified.

### Deliverables

| Artifact | Location |
|----------|----------|
| Server and viewer | `trustchain/server/` |
| Generic SDKs | `trustchain/packages/sdk-py/` and `trustchain/packages/sdk-ts/` (local source; registry publication not verified) |
| SNH-AI-05 linked demo | `examples/rbi-decision-agent/` (local SDK-linked example; synthetic only) |
| Separate RAG compatibility app | `apps/rbi-rag-chatbot/` |
| Verification/claims | `docs/verification.md` and `docs/benchmark.md` |
| PPT/video | Outlines/scripts exist under `docs/`; actual exported/uploaded artifacts remain unproduced. |
| Repository/media access | Owner must verify logged-out access against the exact frozen candidate. |

### Honesty Rules (Enforced)

1. Demo cases and outcomes are **synthetic**; the RBI source corpus is real public text, not borrower data.
2. Say **compliance-by-design**, never "guaranteed compliant".
3. Use **the only one of the five surveyed that closes the loop** only for that narrow survey; never "world's first".
4. Every number shown is measured and tied to its application/run; missing metrics remain unavailable.
5. Do not call a one-case synthetic Brier value "accuracy" or real-world learning.
6. Withdrawn benchmark/retrieval values must not be reused.
7. No award or perfect score is promised.

### Submission Target

- **Deadline:** 6 Dec 2026, noon IST
- **Repo:** `https://github.com/nishanthere10/trust-chain` — owner must verify visibility and logged-out access for the exact candidate.
- **Problem:** `SNH-AI-05` | **Reg:** `SNH-YLVDNAQT`
- **Submission target:** 6 Dec 2026, noon IST; the organizer's cutoff timezone/time remains unconfirmed.

---

*Current status: the additive SDK-linked SNH-AI-05 demo is locally verified; no award or perfect score is guaranteed. Remaining release blockers are the exact-source clean-checkout run, final artifact/secret review, actual PPT/video, owner/organizer fields, logged-out links, and submission.*

## 11. Approved product direction — implementation complete; release gates remain

On 3 Dec 2026, the owner explicitly approved implementation of the domain-agnostic, developer-first AI trace debugger and directed that work begin now rather than wait for post-freeze. The normative PRD is updated to v2.0. The current loan-recovery decision engine remains a supported synthetic example and compatibility surface; its routes, traces, policy, outcomes, SDK methods, MCP tools, CLI semantics, and viewer URLs are not repurposed.

**Locked defaults:** MVP SDK targets are TypeScript and Python, with a shared event contract and passive generic spans; no promise of every framework. Metadata-only capture by default; content opt-in and redacted before persistence; local/self-hosted storage; on-demand text narration only after preview and per-trace consent; provider keys environment/session-only; defer TTS. The 6 Dec 2026, noon IST submission target remains in force.

The event, route, limits, retention/deletion, HMAC, privacy, and remote-auth contract is locked in `docs/adr/0001-domain-agnostic-debug-traces.md`. The additive backend, passive TypeScript/Python SDK cores, and Traces replay view were implemented. The status below supersedes this historical snapshot.

## 12. Folder separation and RAG compatibility baseline (4 Dec 2026)

- Isolated the fictional RBI RAG chatbot under `apps/rbi-rag-chatbot/`; it depends on the public Python SDK/API and does not import TrustChain server internals.
- Kept generic server and both SDKs under `trustchain/`. Legacy decision, agent-run, MCP, and example routes remain available for compatibility.
- Historical pre-remediation verification: server 166 passed/3 skipped, Python SDK 4 passed, TypeScript SDK 10 passed plus typecheck/build, chatbot 7 passed. These totals are superseded by later reruns below.

## 13. Generic trace UI and metric honesty (4 Dec 2026)

- Generic trace viewer supports read-only replay and integrity verification, distinguishes missing telemetry from numeric zero, and labels synthetic examples.
- Generic trace-node arrangement is presentation-only, with pointer and keyboard controls/reset; recorded event ordering, parents, and signatures do not change.
- The prior real-browser run recorded 60/60 checks. A new run after the latest viewer edits is tracked in §23 and the verification report.

## 14. Developer landing page and docs portal (4 Dec 2026)

- Added the developer landing page and routed documentation portal; docs links open at `/docs/` and preserve page selection in the query route.
- Landing page includes SDK setup paths and calls to action; documentation uses a sidebar and article navigation.

## 15. Landing-page visual polish (5 Dec 2026)

- Adjusted typography, spacing, responsive layout, and interaction states to give the developer landing page a distinct, consistent visual hierarchy.

## 16. Website navigation and docs portal (5 Dec 2026)

- Added/verified navbar, docs sidebar, footer, and developer-only docs navigation. Docs articles open as portal subroutes instead of external standalone pages.

## 17. Landing and docs spacing polish (5 Dec 2026)

- Tightened spacing and responsive behavior across landing and docs surfaces. Product copy remains bounded by the current SDK/API behavior; no auto-instrumentation or evaluation feature is implied.

## 18. End-to-end UI findings audit (5 Dec 2026)

- Audited interaction, responsive, keyboard, focus, reduced-motion, contrast, and content issues across the viewer and developer site. The product viewer remains the release-relevant artifact; marketing-site checks do not substitute for viewer evidence.

## 19. Developer docs and MCP agent guide (5 Dec 2026)

- Curated the public portal to developer documentation, including getting started and an agent-focused guide with MCP setup/gotchas. Added `llms.txt` for static Markdown discovery and exposed the fixed read-only guide as `trustchain://docs/agent-guide`.
- The public docs portal intentionally excludes internal planning/submission files. MCP documentation does not make the SDK automatically discover or instrument application semantics.

## 20. Critical SNH-AI-05 feature audit (5 Dec 2026)

- `critical-issues.md` recorded a partial SNH-AI-05 fit and identified incorrect RBI attribution/corpus mutability (P0), weak primary narrative, unsigned outcomes, partial attribution, a 59/60 viewer contrast failure, incomplete external submission/reproducibility, unreliable legacy percentile/RSS evidence, mismatched suite totals, and stale Graphify.
- Strategy selected: retain both SDKs and lead the hackathon presentation with the synthetic decision/outcome workflow. The generic SDK is the reusable audit layer; the RAG app is supporting compatibility evidence. Do not claim a single integrated SDK-to-decision trace until correlated and verified.

## 21. Existing RAG project compatibility proof (5 Dec 2026)

- Built `trustchain-ai-traces==0.1.0` as a local wheel and installed it into a temporary target. The Python 3.12 chatbot source was copied outside the repository and run with its existing dependency environment; this was not a clean dependency install or a public registry release.
- Fixed configurable TrustChain server URL, parent/child event grouping, capture/handler timing, partial-trace ID on errors, and malformed chat markup.
- The isolated verifier passed against temporary storage with synthetic credentials/data. It verified a seven-event parent-linked metadata-only trace, no prompt/answer capture, integrity verification, browser chat, and unchanged answer behavior when trace capture was disabled, misconfigured, or offline. BM25-only retrieval ran; live Ollama generation did not.
- One request measured `pipeline_ms=548.448`, `trace_capture_ms=97.326`, and `request_ms=645.966`; these are single-run smoke observations only. No token, dense retrieval, live generation, or RAG answer-quality metrics are claimed. No npm/PyPI publication was performed.

## 22. Submission readiness remediation plan (approved, 5 Dec 2026)

- Owner approved the plan in `.forge/plan.md`: preserve both SDKs and the generic-debugger direction; use the synthetic AI-05 decision/outcome flow as the presentation lead; keep the RAG chatbot as compatibility evidence.
- The plan maps all critical issues but does not equate coverage with completion. Final candidate evidence, release freeze, external submission actions, and organizer confirmation remain owner-controlled. No award is guaranteed.

## 23. Approved SNH-AI-05 remediation closeout (5 Dec 2026)

- **P0 RBI correctness and corpus protection:** complete. Unsupported DND, weekly-cap, grievance-freeze, and waiver-authorization behavior uses `INTERNAL/...` IDs. Canonical RBI IDs are checked against `requirements/05-rbi-guidelines.json`; rule ingestion/index mutation is disabled and custom packs cannot assert canonical `RBI/` IDs.
- **Outcome integrity:** implemented as an additive append-only HMAC ledger linked to each signed decision HMAC. Events bind reported outcome/calibration inputs, timestamp, source route, and optional unauthenticated actor assertion. Decision and outcome integrity are independently verifiable. Calibration is computed from verified ledger events, not mutable cache rows. Existing pre-ledger outcomes remain readable as `legacy_unverified` and excluded. This verifies stored integrity, not outcome truth or actor identity.

- **Outcome verification evidence:** 11 focused outcome/calibration API tests passed; the full server suite passed **183 tests, 3 skipped** in 98.49s with a synthetic test-only HMAC key. Fresh/copied legacy DB behavior, modified outcome payload, deleted tail, decision tampering, cache tampering, legacy labeling, and empty-calibration handling are covered. The real viewer outcome browser flow passed **6/6** on a temporary synthetic DB, including empty-state honesty, record, direct verification link, verified calibration count, mobile overflow, and browser/network errors.
- **Viewer checks:** `scripts/check_viewer_js.py` passed (inline JavaScript syntax and control references); the real generic trace browser suite passed **60/60** after the latest viewer edits. The outcome viewer flow independently passed **6/6**, including honest empty-calibration rendering.
- **SDK/chatbot checks:** Python SDK **4 tests** and compileall passed; TypeScript SDK **10 tests**, typecheck, ESM/CJS/DTS build passed after correcting a stale test expectation to match the P0-corrected RBI/internal IDs; chatbot suite passed **7 tests** with one upstream Starlette/httpx deprecation warning.
- **Metrics:** benchmark code uses arithmetic median p50 and nearest-rank p95 (`ceil(0.95 × N)`); estimator suite **6 passed**, covering 1, 2, 5, and 10 observations. Historical 2 Dec legacy percentiles are withdrawn pending a fresh measured run. Application RSS remains not measured. Chatbot one-request timings are smoke observations; no labeled RAG quality evaluation exists.
- **Still open:** SDK-to-legacy-decision correlation is unproven; attribution remains partial/heuristic and must not be described as causal root cause; exact-candidate verification and clean-checkout reproduction are pending. Active `GOLDEN_QUERIES` has no waiver-authority label; no chatbot answer-quality dataset is claimed. PPT/PDF, under-five-minute video, logged-out access, Project ID, identity fields, and organizer cutoff confirmation remain external/owner actions.
- **Repository safety:** extensive pre-existing migration edits and untracked active source remain. Preserve them; do not stage, clean, reset, commit, push, publish, deploy, or refresh Graphify without owner authorization. No user DB, `.env`, or real key was used. Submission target remains **6 Dec 2026, noon IST**; official cutoff is unconfirmed.

## 24. Generated screenshot cleanup (5 Dec 2026)

- Owner approved a cleanup-only change: remove the 41 repeated/generated browser screenshots under `.forge/` and ignore future `.forge/*.png` captures.
- `.cache/`, `.pytest_cache/`, and `.trustchain/` were already ignored and empty; no source, cache data, or migration files are included in the cleanup.
- The screenshots were untracked local artifacts, so removing them does not create Git deletion entries. Commit `0352539` (`chore(repo): ignore generated forge screenshots`) contains only the new screenshot-ignore hunk; the phase notes and all existing source/documentation changes remain in the worktree unstaged.

## 25. Pre-integration SDK, decision-engine, and chatbot verification (5 Dec snapshot; superseded by §26)

- **TrustChain server/decision suite:** 183 passed, 3 skipped (186 collected) in 120.20s with a temporary synthetic HMAC key and offline model mode. No real key or repository DB was used.
- **SDKs:** Python SDK 4 tests passed and `compileall` passed. TypeScript SDK 10 tests passed; typecheck and ESM/CJS/DTS build passed.
- **RBI chatbot:** unit suite 7 passed (one upstream Starlette/httpx deprecation warning). The actual isolation verifier built a local wheel, copied the chatbot app outside the repo, and imported the wheel into the existing Python 3.12 app environment. Separate loopback server/chatbot processes handled a synthetic question with BM25-only retrieval and retrieval fallback. The real Edge chat UI passed; TrustChain stored seven parent-linked `metadata_only` events; HMAC verification passed; prompt/answer content was absent. Disabled capture, invalid bearer auth, and unavailable trace server left the chatbot answer unchanged. One request measured pipeline 535.199 ms, SDK capture 59.522 ms, total request 594.914 ms; these are smoke timings only. Dense retrieval, reranking, live Ollama generation, tokens, and chatbot quality remain unverified/unreported.
- **Decision/outcome engine:** isolated legacy API E2E passed. Outcome browser flow passed 6/6 on temporary storage, including record, signed verification, verified calibration, and empty-state behavior. The legacy canvas browser first reported 85/86 because reset viewBox was sampled 1.9 px from base after a fixed 250 ms wait; immediate repeat passed 86/86. Treat this as a timing-sensitive test until stabilized, not proof that every run is clean.
- **Generic trace viewer:** real headless Edge suite passed 60/60, covering Python trace capture/replay/integrity, keyboard/responsive/accessibility behavior, and zero vs missing telemetry.
- **Important boundary:** these passes validate separate capabilities. The chatbot emits generic retrieval/chat telemetry; it does not emit the loan decision/outcome semantics required for Decision Inspector, outcomes, calibration, or policy-rule panels. No stable SDK-trace-to-legacy-decision correlation was demonstrated; do not present it as one integrated decision trace.
- **Remaining issues found:** `trustchain/server/README.md` still shows withdrawn historical benchmark/RSS figures, an old `163 passed` count, and legacy retrieval scores/release-gate language not revalidated in this run. Clean-checkout verification and submission artifacts/access gates remain open. Graphify remains stale by owner rule.
- **Scope/evidence:** tests ran against the modified local worktree, not a clean checkout. The initial legacy browser run's single reset assertion failure was not hidden; no runtime code or tests were changed. Local markdown verification docs were synchronized to this rerun.

## 26. Approved SDK-linked decision demo — implemented and verified (5 Dec 2026)

- **Status:** approved implementation complete and locally verified in the modified worktree. The owner has now authorized committing the current changes and pushing to `main`; package publication, deployment, submission, and Graphify refresh remain separate actions and have not been performed.
- **SNH-AI-05 fit:** **Yes for the featured workflow.** One real browser journey shows evidence/provenance → reasoning/uncertainty/conflict/policy → saved decision → explicitly synthetic outcome → verified calibration sample-count update. This does not claim every PRD sub-requirement or full F8 attribution; attribution remains partial/heuristic.
- **Implementation:** `examples/rbi-decision-agent/` uses the existing generic Python SDK and existing decision/outcome APIs. The actual signed decision ID is stored in `legacy_decision_trace_id`; the generic SDK trace ID remains distinct. The viewer opens saved records read-only and can return to the generic trace. The RBI Q&A chatbot remains separate compatibility evidence.
- **Three review flags closed as gates:** (1) real Edge linked journey passed **23/23** and verified sample count **0 → 1**, labelled synthetic; (2) capture disabled, invalid token, unavailable endpoint, and stalled endpoint preserve normalized decision results; the stalled-request observation was ~279 ms under the configured per-request timeout, not a benchmark; (3) displayed `RBI/2026-27/223:454L` was matched against the canonical corpus and unsupported controls remain `INTERNAL/...`.
- **Regression evidence:** server **183 passed / 3 skipped**; Python SDK **4** plus compileall; linked caller **6**; TypeScript SDK **10** plus typecheck/build; chatbot **7**; generic viewer **60/60**; outcome UI **6/6**; isolated decision/API **46/46**; legacy canvas **86/86 twice**. Viewer JS syntax and local Markdown links passed; `git diff --check` reported only existing line-ending warnings.
- **Review findings fixed:** the bare `/` route now normalizes to `?view=traces`; the browser harness waits for actual selected-trace/calibration readiness; reset/pan cancels stale viewBox animation frames; a stale TypeScript test expectation was corrected to the exact internal-control IDs for its fixture. SDK implementation/API, event schema, server routes, HMAC contracts, and decision/outcome schemas were not changed.
- **Remaining gates:** clean-checkout verification of the exact moved/untracked candidate, final artifact/secret review, actual PPT/PDF and sub-five-minute video, owner/Project ID fields, logged-out links, and organizer cutoff confirmation. No win or judge score is promised.
