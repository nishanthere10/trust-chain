# TrustChain AI — Phase Execution Guides

**Hackathon Deadline:** 6 December 2026 (noon IST)  
**Current Phase:** 1 — Skeleton (tonight)

**Every phase file gives an agent everything it needs in a fresh session:** a startup ritual, an ordered read list, task breakdowns with time estimates, **code contracts (exact signatures + critical fragments)**, edge cases, given/when/then tests, checkable acceptance commands, a review checklist, rollback, and the Graphify/current-update steps. No phase requires information that is not in this repo.

---

## Behaviour decisions already locked (the agent must not re-derive them)

| Decision | Where | One-line summary |
|---|---|---|
| D2 conflict severity + routing | `../requirements/design.md §1` | hard/soft predicate; any conflict → route ≠ act; soft caps at verify_and_nudge |
| D9 insurance mapping | `../requirements/design.md §0` | `domain='insurance_claim'`; source mapping table; mask no-op; seed case C-0004 |
| D19 confidence components | `../requirements/design.md §3` | 7 completeness fields; per-field normalization table; weighted-median Agreement; TTL table; strong-signal +20 → escalate |
| D20 retrieval (Phase A) | `../requirements/design.md §4` | bm25s + FastEmbed + RRF(k=60) → top-5; FlashRank/policy-reranker are V2; RAGAS dev-only |
| D15 predicted label | `phase-4` Task 4.1 | automated contact → `pay_within_48h`; human_review/no_action/visit/notice → `no_prediction` |
| D16 penalties / D17 TTLs / D18 delta | `design.md` + `phase-2` | 18/0/5/20/25; 24h/720h/168h/72h; minor only when both < ₹10 AND < 1% |

---

## Phase Order (Must Execute Sequentially)

| Phase | File | Scope | Deadline |
|-------|------|-------|----------|
| 0 | *Done* | Context pack, docs, rubric audit, graph | 2 Dec ✅ |
| 0.8 | `phase-0.8-public-repo-hygiene.md` | **Public repo is already live** — fix provenance (no RecoverIQ reuse claim), product root README, LICENSE + notices, `.gitattributes` (LF for `demo.sh`), repo settings, email support for Project ID + cut-off | **2 Dec, before Phase 1** |
| 1 | `phase-1-skeleton.md` | Repo skeleton, `pyproject.toml`, `schema.sql`, `db.py`, `main.py`, `seed.py` (79 cases incl. C-0004 insurance + C-0005 waiver), `viewer.html` shell, `/health`, `validate_seed.py` | **Tonight (2 Dec)** |
| 2 | `phase-2-deterministic-core.md` | Evidence + DomainConfig, Scorer, 4 Conflicts, Confidence (D19), Mask, pipeline; 4 new edge fixtures C-0006..C-0009 | **3 Dec** (reduced hrs) |
| 3 | `phase-3-rag-citation-ollama.md` | RAG (bm25s+FastEmbed+RRF), citation gate, Ollama JSON mode + prompt template + template fallback; health probe | **3–4 Dec** |
| 4 | `phase-4-trace-api-tamper.md` | HMAC chain + `__head__` anchor, 11-key payload, D15 mapping, per-outcome Brier, 8 API routes, RFC 9457, **concurrent-append safety** | **4 Dec** |
| 5 | `phase-5-viewer-ui.md` | Full viewer timeline; the 11 UI checks inlined; 9-point judge test; **contrast checker** | **4–5 Dec** |
| 6 | `phase-6-seed-replay-benchmark-tests.md` | 20-case replay, 3 measured benchmarks, 20-query golden RAG set (listed), 6 core tests, full `demo.sh`, **offline-mode proof** | **5 Dec AM** |
| 6.5 | `phase-6.5-verification-audit.md` | **New** — F1–F12 verification matrix with pasted output, threat model, adversarial chain tests (row swap, wrong key, concurrency), seed validator, stale-claim sweep | **5 Dec, before packaging** |
| 7 | `phase-7-readme-ppt-video-submission.md` | README, 7-slide PPT outline, video script + recording, submission checklist | **5 Dec PM** |
| 7.5 | `phase-7.5-rehearsal-drills.md` | **New** — 8 failure drills (offline, no Ollama, port busy, missing DB, no key, double-click race, tamper, timing), 10-question judge Q&A sheet, backup set | **5 Dec evening** |
| 8 | `phase-8-freeze-submit.md` | Freeze tag, fresh-clone test, submit by noon IST | **6 Dec** |

---

## Forge Flow (Every Phase)

```
Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update
```

**Never skip a stage.** If skipped, keep in plan with reason.

---

## Phase File Contract

Each phase file contains:

1. **Orient** — Exact files to read before starting
2. **Plan** — Detailed task breakdown with subtasks
3. **Acceptance Criteria** — Checkable commands (must exit 0)
4. **Constraints** — Non-negotiables from PRD/techstack
5. **Test Requirements** — What tests to write
6. **Verification Steps** — Real artifact evidence
7. **Review Checklist** — Code review items
8. **Rollback** — How to undo
9. **Graph Update** — `graphify update .` command
10. **Update current-update.md** — Evidence log entry

---

## Non-Negotiables (All Phases)

- `requirements/05-rbi-guidelines.json` = only rule corpus
- All data synthetic, `SYNTHETIC` label everywhere
- No secrets in repo (`TRUSTCHAIN_HMAC_KEY` from env)
- LLM writes text only; never decides, blocks, approves, scores
- Every demo number measured, never modelled
- "Compliance-by-design" not "guaranteed compliant"
- "Only one of five surveyed that closes the loop" not "world's first"
- 6 Dec 2026 deadline, noon IST submission target visible

---

## Quick Start (historical phase guides)

From the repository root:

```bash
cd trustchain/server
cat phases/phase-1-skeleton.md
# Follow Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update
```

---

## Phase Dependencies

```
Phase 1 (Skeleton)
    ↓
Phase 2 (Deterministic Core) ← requires D19 locked (done)
    ↓
Phase 3 (RAG + Citation + Ollama)
    ↓
Phase 4 (Trace + API + Tamper)
    ↓
Phase 5 (Viewer UI) ← run UI loop from current-update.md §5
    ↓
Phase 6 (Seed + Replay + Bench + Tests)
    ↓
Phase 7 (README + PPT + Video + Submission)
    ↓
Phase 8 (Freeze + Submit)
```

**No parallel execution.** Each phase must complete (all acceptance criteria) before next starts.

---

## Emergency Cut Order (If Behind)

Per PRD §14 — **not optional**:

1. Error attribution → **already CUT** (V2; per-outcome Brier stays — schema requires it)
2. 20-case replay → reduce to 8–10 cases
3. Viewer polish (keep the 9-point judge test passing)
4. **Never cut:** Trace JSON, Conflict demo, Tamper check, Video

---

## Graphify Protocol

After **every** code/doc change:
```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```
(run from `trustchain-ai/` once that repo has code; from the context-pack root for doc-only changes)
Read refreshed `graphify-out/GRAPH_REPORT.md`. Stale graph = blocker.

---

## Current Status (2 Dec 2026)

- ✅ Phases 0, 0.5, 0.6, 0.7 — Documentation complete; D2/D9/D19/D20 locked
- 🔄 **Phase 1 — STARTING NOW**
- ⏳ Phases 2–8 — Not started

---

## Key Documents (Read Order)

1. `../current-update.md` — Live phase state
2. `../graphify-out/GRAPH_REPORT.md` — Current graph
3. `../requirements/01-prd.md` — Authoritative PRD
4. `../requirements/02-agent-prompt.md` — Build instructions
5. `../docs/techstack.md` — Locked stack
6. `../docs/schema.md` — 6-table SQLite
7. `../docs/api-design.md` — 8 routes
8. `../docs/frontend-design.md` — Viewer spec
9. `../requirements/design.md` — D2, D19, D20 locked
10. `../requirements/05-rbi-guidelines.json` — 26 rules