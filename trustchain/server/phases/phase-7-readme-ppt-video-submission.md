# Phase 7 — README, PPT Outline, Video Script, Submission Package

**Goal:** All submission artifacts written from MEASURED numbers: README (3 commands + honest claims), PPT outline (official 5-section format + AI checklist), video script (<5 min, 3 beats + insurance beat, exact clicks), submission checklist verified.

**Deadline:** 5 Dec 2026 (night — repo freezes)
**Estimated effort:** 4–5 hours (PPT + video recording cannot compress below ~3 h).

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5`. `uv run pytest -q` — the suite must be green BEFORE you document it.
3. Read `../docs/benchmark.md` — **only measured numbers may be quoted anywhere**. If a cell is blank, the artifact says "measured on submission machine" or omits the line. Never model.
4. Copy stage checklist into `.forge/plan.md`.

---

## 1. Orient

| File | Why |
|---|---|
| `../docs/submission-checklist.md` | The 11 form fields + pre-submit checks — normative |
| `../docs/rubric-coverage.md` | §1 rubric weights, §4 AI checklist, §5 rival table, §9 honesty guardrails |
| `../docs/benchmark.md` | The ONLY source of numbers for PPT/video/README |
| `../requirements/01-prd.md` | §9 demo script, §10 differentiation, §12 originality, §13 grading |
| `../requirements/06-snh-exact-rules.md` | Official submission mechanics (formats, links) |
| `../requirements/07-snh-problem-statements.md` | SNH-AI-05 verbatim (quote the 11 requirements on a slide) |
| `../docs/frontend-design.md §8` | The 9-point test — reference it as the UX proof |

---

## 2. Plan — Deliverables with Time Estimates

### Task 7.1 — `README.md` final (45 min)

Structure (write the file, do not just plan it):

```markdown
# TrustChain AI
Self-auditing AI decision engine — SNH SpectoV 2026, AI track, SNH-AI-05.

## What it does
<2–3 sentences: evidence graph → 4 deterministic conflict checks → rule-prior +
Beta-Binomial confidence → RBI policy mask → hybrid RAG (bm25s+FastEmbed+RRF) →
Ollama draft behind a deterministic citation gate → HMAC-SHA256 chained trace with
a __head__ anchor → outcome feedback into calibration buckets.>

## Run in 3 commands
git clone https://github.com/<you>/trustchain-ai && cd trustchain-ai
uv sync --frozen
bash demo.sh            # seeds, runs 3 demo cases, verifies the chain, tampers, shows red

## Serve the viewer
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000   # http://127.0.0.1:8000

## Tests
uv run pytest -q

## Honest claims
- 100% synthetic data (labelled SYNTHETIC everywhere); no real bank or borrower data.
- Compliance-by-design — NOT "guaranteed compliant".
- The only one of the five surveyed repos that closes the loop
  (evidence → conflict → confidence → mask → citation-gated LLM → audit chain → outcome feedback).
- The LLM writes text only; deterministic Python decides, blocks, approves, scores.
- Local-only: no cloud, no API keys, nothing leaves the laptop.
- 100% built 2–6 Dec 2026 in this repo.

## AI disclosure checklist
- Models: Qwen2.5-1.5B (Ollama, local); embeddings BAAI/bge-small-en-v1.5 (FastEmbed).
- Fine-tuning: none. Training time: none.
- RAG: bm25s + FastEmbed + reciprocal rank fusion over 26 verbatim RBI rules (RBI/2026-27/223).
- Measured (see docs/benchmark.md): <paste 3 scenario latencies + tokens + RAM or "measured at submission">.
- Coding agent used for implementation, disclosed.

## Stack
Python 3.12 · uv · FastAPI · SQLite WAL · bm25s · FastEmbed · numpy · Ollama · pytest.

## V2 roadmap (post-hackathon)
FlashRank reranker, LangGraph review workflows, PostgreSQL, Qdrant, Next.js/MUI viewer,
Langfuse observability — see docs/trustchain-ai-updated-tech-stack.md.

## License
MIT
```

`LICENSE` and `THIRD_PARTY_NOTICES.md` are created in Phase 0.8 — verify they exist, do not recreate.

### Task 7.1b — `docs/provenance.md` (15 min)

One page, judge-facing, that answers the originality question before it is asked:

```markdown
# Provenance and disclosure
- Build window: 2–6 Dec 2026. Repo history starts 2 Dec 2026 (first commit a8ee92c).
- Fresh slate: no earlier codebase reused. (PRD decision log, 2 Dec 2026.)
- AI coding assistant used for implementation — disclosed; every module is explainable from this repo.
- Third-party components: Qwen2.5-1.5B (Apache-2.0, local via Ollama),
  BAAI/bge-small-en-v1.5 (MIT, FastEmbed), bm25s (MIT), FastAPI/Starlette/Pydantic (MIT/BSD), NumPy (BSD).
- Data: 100 % synthetic, labelled SYNTHETIC. No real bank or borrower data.
- Rule corpus: 26 verbatim clauses of RBI/2026-27/223, cited by exact ID.
- No fine-tuning, no training data, no cloud model calls.
```

The PPT section 03 quotes the first two lines verbatim; the AI checklist carries the rest.

### Task 7.2 — `docs/ppt-outline.md` (60 min)

One slide per section, SNH format. Per-slide: title (takeaway-led, ≤8 words), body bullets (≤25 words each), visual, source-of-numbers.

| # | Slide title (takeaway-led) | Content | Numbers source |
|---|---|---|---|
| 1 | **TrustChain catches the conflict before the decision** | PS name/track/ID; one-line pitch (PRD §1); screenshot of viewer hero | — |
| 2 | **Five rivals audit later — none close the loop** | Rival table with **repo links and survey date** (from `requirements/04-deep-research.md`), then the "only one of five" claim; one line per repo on what it lacks | rubric §5 (qualitative, links included) |
| 3 | **Deterministic engine, caged LLM, provable ledger** | 6-stage architecture diagram; conflict checks; D19 confidence; mask rules with rule IDs; citation gate; HMAC+anchor; **one line on what was built 2–6 Dec and that no earlier codebase was reused** | PRD §7, design.md, `docs/provenance.md` |
| 4 | **It blocks, refuses, learns — live** | 3 beats summary + measured table: 21:00 block p50 <200 ms 0 tokens; nudge p50 + tokens; waiver refusal; calibration before/after | **benchmark.md §1 only** |
| 5 | **Same engine, second domain** | C-0004 insurance screenshot: BALANCE_MISMATCH → escalate_human; mask no-op proof | design.md §0 |
| 6 | **Runs on a laptop, scales to Postgres** | Local-only; measured RAM; V2 roadmap one-liner | benchmark.md |
| 7 | **AI checklist (required)** | From rubric §4 verbatim; disclosure line | rubric §4 |

**Slide rules:** no purple/gradient templates; cream/ink palette from DESIGN.md tokens if the template allows; every number footnoted `docs/benchmark.md`; never "world's first"; never "guaranteed compliant".

Export: PDF + native format into Google Drive; link set to "anyone with the link – viewer".

### Task 7.3 — `docs/video-script.md` (30 min) + record (60–90 min)

Script table (already structured in the previous draft — keep it) with these hardening rules:
- **Show, don't claim:** every beat ends on a screen that proves it (blocked hero, REFUSED card, red verify).
- Beat 2 uses **C-0005** (seeded waiver case) — click it, run, show `REFUSED: UNGROUNDED_WAIVER_CLAIM` + routed to human. Do NOT "simulate" anything live.
- Beat 3 tamper: run `bash demo.sh` on screen (it ends red) OR manually: copy the exact `sqlite3` UPDATE command from `demo.sh` step 7.
- Beat 4 insurance: click C-0004 → hard BALANCE_MISMATCH → escalate_human.
- Voiceover ≤ 150 wpm; total ≤ 4:50; no background music under voice.
- Record at 1920×1080; use any local recorder (OBS/Xbox Game Bar on Windows); microphone near-mouth.
- Upload **YouTube — unlisted**, title "TrustChain AI — SNH SpectoV 2026 (SNH-AI-05)"; add chapter timestamps matching the beats; test playback in an incognito window.
- Keep the raw recording until winners announced (14 Dec).

### Task 7.4 — Test Requirements: submission package verification (30 min)
Walk `../docs/submission-checklist.md` field by field. Fill every field; the two unknowns (Project ID format, exact cut-off time) get the PRD defaults recorded as assumptions: submit by **noon IST 6 Dec**, Project ID = registration ID `SNH-YLVDNAQT` unless the portal says otherwise — mark both as assumptions in the checklist, not facts.

Pre-submit gate (run all):
```bash
git clone <repo> /tmp/fresh && cd /tmp/fresh
uv sync --frozen && bash demo.sh && uv run pytest -q   # all green on fresh clone
# links in incognito: repo, video, drive PPT
# secret scan: git log --all --full-history -- .env  → empty; grep -r "TRUSTCHAIN_HMAC_KEY=" --include='*' -l → only .env.example (empty value)
```

---

## 3. Acceptance Criteria

```bash
cd trustchain-ai
test -s README.md && grep -q "100% built 2–6 Dec 2026" README.md
test -s LICENSE
test -s docs/ppt-outline.md && grep -q "AI checklist" docs/ppt-outline.md
test -s docs/video-script.md && grep -qi "454Y(4)" docs/video-script.md
test -s ../docs/provenance.md && grep -q "2–6 Dec 2026" ../docs/provenance.md
# every number quoted in ppt-outline.md appears in docs/benchmark.md (manual check, note in plan)
# drive link + youtube link recorded in ../docs/submission-checklist.md
```

---

## 4. Constraints (honesty guardrails — rubric §9)

- "Synthetic test data", never "real bank data"
- "Compliance-by-design", never "guaranteed compliant"
- "The only one of the five surveyed that closes the loop", never "world's first"
- "100% built 2–6 Dec 2026 in this repo"
- No measured number appears that isn't in `docs/benchmark.md`
- Disclose the coding agent
- Keep 6 Dec noon-IST target visible in the checklist

---

## 5. Verification Steps

1. Fresh-clone rehearsal green (§2.4).
2. PPT exported; opens in incognito Drive; 7 slides render; numbers match benchmark.md.
3. Video uploaded unlisted; plays in incognito; chapters work; ≤ 5:00.
4. Submission checklist: 11/11 fields filled; assumptions flagged.
5. `git commit -m "docs: phase 7 submission package (README, PPT outline, video script, checklist)"`.

---

## 6. Review Checklist

- [ ] README: 3 commands, honest claims, AI checklist, V2 roadmap, license
- [ ] PPT: 7 slides, takeaway titles, numbers footnoted to benchmark.md, rival table honest
- [ ] Video script: exact clicks incl. C-0005 waiver and C-0004 insurance; ≤4:50; proof frames specified
- [ ] Submission checklist: all fields; assumptions marked; incognito tests done
- [ ] No secrets in history; synthetic labels everywhere
- [ ] Guardrails respected verbatim

---

## 7. Rollback

```bash
rm README.md LICENSE docs/ppt-outline.md docs/video-script.md   # and revert checklist edits
```

---

## 8. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .`

---

## 9. Update `../current-update.md` §8

Evidence rows: fresh-clone result, links tested incognito, video length. Flip §7 Phase 7 → **DONE**.

---

## 10. Next Phase

**Phase 8 — Freeze + fresh-clone final test + submit (no code).**