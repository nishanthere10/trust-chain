# Phase 0.8 — Public Repo Hygiene & Provenance (do TODAY, before Phase 1)

**Goal:** The repo at `https://github.com/nishanthere10/trust-chain` is **already public** and currently contains internal strategy notes that contradict the PRD's originality position. Fix that, make the repo's first impression a product (not a docs dump), and resolve the two submission blockers that need a human (Project ID, cut-off time).

**Why this is a phase and not a task:** the exposure is live now, it is a rules §08 originality risk, and it changes what every later phase publishes. ~60–90 minutes.

**Deadline:** 2 Dec 2026, before any code lands.
**Estimated effort:** 60–90 min.

**Forge Flow:** Orient → Plan → Fix → Test (grep/link checks) → Verify → Review → Graph → Update

---

## 0. Startup Ritual

1. cwd = repo root (`trustchain-agent-context-pack/trustchain-agent-context-pack`).
2. Read `../current-update.md`, `AGENTS.md`, and this file.
3. `git status` must be clean; `git log --oneline -3`.
4. Copy the stage checklist into `.forge/plan.md`.

---

## 1. The problem, stated precisely

| # | Finding | Risk |
|---|---|---|
| P1 | `requirements/07-snh-problem-statements.md` says *"It is RecoverIQ's engine, reframed… He reuses the scorer + mask + ledger + RAG evidence work instead of starting from zero."* | **Rules §08:** submitting previously developed work **without disclosure** is a listed disqualification ground. The PRD decision log (2 Dec 02:01) says *"RecoverIQ dropped; fresh slate"*. A public repo that says the opposite is self-incriminating evidence. |
| P2 | `requirements/06-snh-exact-rules.md` contains a "Safe way to reuse RecoverIQ" paragraph | Same risk; also implies the build is not new. |
| P3 | Root `README.md` is a copy of `docs/README.md` with `../` links that are broken at root | Judge's first screen is a broken docs index. Presentation 10 % + UX 15 % first impression. |
| P4 | `docs/DESIGN.md` is a third-party (Clay.com) analysis in a public repo | IP/optics. Tokens are already adapted in `docs/frontend-design.md`. |
| P5 | No `LICENSE`, no third-party notices for Qwen2.5 / BGE-small / bm25s / FastAPI / Ragas | A public repo without a license is "all rights reserved"; model licenses require attribution. |
| P6 | Project ID field is required but its source is unknown; two different fallbacks exist in the docs (`TRUSTCHAIN-AI05` vs `SNH-YLVDNAQT`) | Submission form cannot be completed. |
| P7 | No `.gitattributes`; `demo.sh` will be checked out with CRLF on Windows | `bash demo.sh` fails with `$'\r': command not found`. Breaks the one-command demo. |

---

## 2. Tasks

### Task 0.8.1 — Fix the provenance contradiction (20 min)

In `requirements/07-snh-problem-statements.md`, replace the "Why AI-05 is the pick (to win)" paragraph body with the current, true position:

```markdown
## Why AI-05 is the pick

SNH-AI-05 asks for a self-auditing decision engine. This repo is a **fresh build, 2–6 Dec 2026**
(see the PRD decision log: RecoverIQ was dropped on 2 Dec). Nothing from an earlier codebase is
reused. The engine, confidence model, mask, citation gate, HMAC ledger and viewer in
`trustchain-ai/` were written in this repository during the hackathon window.
```

In `requirements/06-snh-exact-rules.md`, replace the "Safe way to reuse RecoverIQ" block with:

```markdown
- **Resolved 2 Dec 2026:** the build is a fresh slate — no earlier codebase is reused, so no
  reuse disclosure is required. Originality rests on the code in this repo and its commit history.
```

**Rule:** no file in the public repo may claim code reuse that did not happen, and none may claim "100 % new" if reuse did happen. Pick one truth and make every doc match it.

### Task 0.8.2 — Root `README.md` becomes the product front door (20 min)

The repo root is a context pack with the product in `trustchain-ai/`. A judge must land on the product. Write a new root `README.md`:

```markdown
# TrustChain AI

Self-auditing AI decision engine — SNH SpectoV 2026, AI track, **SNH-AI-05**.
Every decision carries the evidence used, the conflicts found, a calibrated confidence,
the RBI rule that blocked it, a citation-gated draft, and a tamper-evident audit record.

**The product lives in [`trustchain-ai/`](trustchain-ai/).**

## Run it (3 commands)
```bash
git clone https://github.com/nishanthere10/trust-chain
cd trust-chain/trustchain-ai
uv sync --frozen && bash demo.sh
```

## See it
```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000   # http://127.0.0.1:8000
```

## What is in this repo
| Path | What |
|---|---|
| `trustchain-ai/` | The application, tests, phase plans, `demo.sh` |
| `docs/` | Normative design docs (schema, API, UI, rubric coverage) |
| `requirements/` | PRD, RBI rule corpus (26 rules), SNH rules |
| `current-update.md` | Live build state and evidence log |

## Honest claims
- 100 % synthetic data, labelled `SYNTHETIC`; no real bank or borrower data.
- Compliance-by-design — not "guaranteed compliant".
- The only one of the five surveyed repos that closes the loop on
  evidence → conflict → confidence → mask → citation-gated LLM → audit chain → outcome feedback.
- The LLM writes text only; deterministic Python decides, blocks, approves and scores.
- Built 2–6 Dec 2026 in this repository.

**License:** MIT (see `LICENSE`).
```

Keep `docs/README.md` as the doc index (fix its `../` references only if the file is at root — it is not; `docs/README.md`'s `../` links are correct, leave them).

### Task 0.8.3 — `docs/DESIGN.md` decision (5 min)

Choose one and record it in `current-update.md`:
- **(A, recommended)** Keep it — it is a design reference, not copied code; `docs/frontend-design.md §9` already records that only tokens were borrowed.
- **(B)** Remove from the public tree: `git rm --cached docs/DESIGN.md`, add `docs/DESIGN.md` to `.gitignore`, and leave a one-line note in `docs/README.md` that the visual language was adapted from a public design-system analysis.

### Task 0.8.4 — `LICENSE` + `THIRD_PARTY_NOTICES.md` (15 min)

- `LICENSE` — MIT, `Copyright (c) 2026 Nishant Shetty`.
- `THIRD_PARTY_NOTICES.md` — one line per dependency with its license:

| Component | License |
|---|---|
| Qwen2.5-1.5B-Instruct (Ollama) | Apache-2.0 |
| BAAI/bge-small-en-v1.5 (FastEmbed) | MIT |
| bm25s | MIT |
| FastAPI / Starlette / Pydantic / Uvicorn | MIT / BSD-3-Clause / MIT / BSD-3-Clause |
| NumPy / psutil / pytest / httpx | BSD-3-Clause / BSD-3-Clause / MIT / BSD-3-Clause |
| Ragas (dev-only, optional) | Apache-2.0 |

Verify each from the package metadata (`uv run python -c "import importlib.metadata as m; print(m.metadata('bm25s')['License'])"`) — do not guess. If a license is ambiguous, write "see package metadata" rather than inventing one.

### Task 0.8.5 — `.gitattributes` (5 min)

```
* text=auto
*.sh text eol=lf
*.py text eol=lf
*.sql text eol=lf
*.md text eol=lf
*.json text eol=lf
*.html text eol=lf
*.db binary
*.db-wal binary
*.db-shm binary
*.png binary
*.pdf binary
```
This is what makes `bash demo.sh` work on a fresh Windows clone.

### Task 0.8.6 — Repo settings (10 min, gh CLI)

```bash
gh repo view nishanthere10/trust-chain --json visibility,description,repositoryTopics
gh repo edit nishanthere10/trust-chain \
  --description "Self-auditing AI decision engine: evidence → conflict → calibrated confidence → RBI policy mask → citation-gated LLM → HMAC audit chain → outcome feedback (SNH-AI-05)" \
  --add-topic hackathon --add-topic ai --add-topic fastapi --add-topic audit-trail --add-topic rag --add-topic sqlite
```
**Visibility decision (D24):** the repo stays **PRIVATE** until Phase 8, then flips to public once, after the freeze tag. Do **not** flip it here. The submission form only stores a URL, so the flip is a hard gate in Phase 8 (`phase-8-freeze-submit.md`, Task 8.2b) with a logged-out clone test. History was scanned on 2 Dec — no `.env`, key, or DB was ever committed — so deferring exposes nothing retroactively. Set description and topics now; confirm `"visibility":"private"` in the output.

### Task 0.8.7 — Resolve the two human blockers (15 min)

Send one email to `support@spectov.in` (and check inbox + spam):

> Subject: SNH SpectoV 2026 — Project ID and submission cut-off (Reg SNH-YLVDNAQT)
>
> Body: I am registered in the AI track (Registration ID SNH-YLVDNAQT). Two details are not stated on the site: (1) where the **Project ID** required by the submission form comes from, and what format it takes; (2) the **exact cut-off time and timezone** on 6 Dec 2026. Could you confirm both?

Record in `current-update.md`: date sent, date answered, answer. Until answered, use **`SNH-YLVDNAQT`** as the Project ID placeholder (the only ID the participant actually holds) and delete the other fallback (`TRUSTCHAIN-AI05`) from every doc so two different values can never reach the form.

---

## 3. Test Requirements — Acceptance Criteria (all must exit 0)

```bash
cd <repo root>

# P1/P2: no reuse claim anywhere in the public tree (exclude this plan file, which quotes the bad string)
! grep -rn "It is RecoverIQ's engine" --include='*.md' --exclude='phase-0.8-public-repo-hygiene.md' .
! grep -rn "He reuses the scorer" --include='*.md' --exclude='phase-0.8-public-repo-hygiene.md' .
grep -rn "fresh slate" requirements/07-snh-problem-statements.md requirements/06-snh-exact-rules.md

# P3: root README is product-facing and has no broken ../ links
grep -q "trustchain-ai/" README.md
! grep -n "](\.\./" README.md
grep -q "SNH-AI-05" README.md

# P4: decision recorded
grep -q "DESIGN.md" current-update.md

# P5: licence + notices exist and are non-empty
test -s LICENSE && grep -qi "MIT" LICENSE
test -s THIRD_PARTY_NOTICES.md && grep -qi "Apache-2.0" THIRD_PARTY_NOTICES.md

# P6: one Project ID value only
! grep -rn "TRUSTCHAIN-AI05" --include='*.md' --exclude='phase-0.8-public-repo-hygiene.md' .
grep -q "SNH-YLVDNAQT" docs/submission-checklist.md

# P7: line endings pinned
grep -q '\*.sh text eol=lf' .gitattributes

# repo intentionally PRIVATE until Phase 8 (decision D24); description + topics set
gh repo view nishanthere10/trust-chain --json visibility -q .visibility | grep -q PRIVATE
```

---

## 4. Constraints

- Do not delete `requirements/` wholesale — the PRD and the RBI corpus are evidence of rigor. Fix statements, do not hide history.
- Never write a real email address, phone number or key into a doc that ships publicly; check `requirements/07` for personal contact details before publishing.
- No claim stronger than the truth: if any code is later reused, the doc changes the same day.
- `docs/DESIGN.md` stays out of the PPT regardless of (A)/(B).
- Commit message: `docs(repo): fix provenance, add licence and notices`.

---

## 5. Review Checklist

- [ ] No doc in the public tree claims RecoverIQ reuse
- [ ] Root README runs from a fresh clone with the exact 3 commands
- [ ] `LICENSE` + `THIRD_PARTY_NOTICES.md` present; licenses verified, not guessed
- [ ] `.gitattributes` pins `*.sh` to LF (prove it: `git ls-files --eol trustchain-ai/demo.sh` once demo.sh exists)
- [ ] Repo visibility PUBLIC, description + topics set
- [ ] Support email sent; blockers logged in `current-update.md`
- [ ] Only one Project ID value exists in the docs

---

## 6. Verification

1. Run §3; paste output into `.forge/plan.md`.
2. Open the repo URL in an incognito window — root README renders, links resolve, no `../` 404s.
3. `git push`; confirm the GitHub page reflects the new README within a minute.

---

## 7. Rollback

```bash
git revert HEAD          # doc-only phase; nothing else to undo
```

## 8. Graph update

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```
Confirm the new `README.md`, `.gitattributes` and `LICENSE` are indexed and the report is newer than the edits.

## 9. Update `../current-update.md`

- Flip §7 Phase 0.8 → DONE.
- Add evidence rows: provenance fix, repo public confirmed, support email sent (date), DESIGN.md decision (A/B).

---

## 10. Next Phase

**Phase 1 — Skeleton** (`phase-1-skeleton.md`).
