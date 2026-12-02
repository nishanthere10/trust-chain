# Phase 8 — Freeze, Fresh-Clone Final Test, Submit (No Code)

**Goal:** Zero code changes after Saturday night. One final fresh-clone verification. Submit by **noon IST, Sunday 6 Dec 2026**.

**Deadline:** 6 Dec 2026 (submission only)
**Estimated effort:** 1–2 hours.

**Forge Flow:** Orient → Verify → Review → Polish → Graph → Update → **SUBMIT**

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` (evidence log must show Phases 1–7 DONE).
2. `git status` — must be clean; `git log --oneline -3` — expect the Phase 7 docs commit.
3. If anything is uncommitted → commit it NOW, then freeze.

---

## 1. Orient

- `../docs/submission-checklist.md` — the 11 fields + pre-submit checks (normative)
- `../requirements/06-snh-exact-rules.md` — official mechanics
- `../docs/benchmark.md` — the numbers the PPT/video quote

---

## 2. Plan — Final Steps

### Task 8.1 — Saturday-night freeze (5 Dec, by 22:00 IST)
```bash
uv run pytest -q                      # entire suite green — run one final time
bash demo.sh                          # one last clean golden path
git add -A
git commit -m "freeze: submission-ready"
git tag -a v1.0.0-submission -m "SNH SpectoV 2026 submission (SNH-AI-05)"
git push origin main --tags
```
After this commit: **no code changes. Not even whitespace. Docs-only edits if a submission form demands a correction — never code.**

### Task 8.2 — Test Requirements: Sunday fresh-clone verification (morning, ~20 min)
On a clean directory (not the dev tree):
```bash
git clone https://github.com/<you>/trustchain-ai && cd trustchain-ai
git describe --tags                                    # v1.0.0-submission
uv sync --frozen
bash demo.sh                                           # 7 steps, ends with red tamper proof
uv run pytest -q                                       # 0 failed
uv run uvicorn app.main:app --port 8000 & sleep 2
curl -sf http://127.0.0.1:8000/api/v1/health | grep -q '"status":"ok"'
curl -sf http://127.0.0.1:8000/ | grep -q 'TrustChain AI'
git log --all --full-history -- .env                   # MUST be empty
python - <<'EOF'
import sqlite3, subprocess, sys
subprocess.run(["uv","run","python","scripts/seed.py"], check=True)
c = sqlite3.connect("data/trustchain.db")
labels = {r[0] for r in c.execute("SELECT DISTINCT data_label FROM cases")}
assert labels == {"SYNTHETIC"}, labels
print("synthetic-only OK")
EOF
kill %1
```
All green → the tag is submission-grade.

### Task 8.2b — Make the repo public (hard gate, do not skip)

Decision D24: the repo stays **private** during the build and flips to **public** here, once, after the freeze tag. The submission form only stores a URL, so a still-private repo is a 404 for every judge and the rules put working-link responsibility on us.

```bash
gh repo edit nishanthere10/trust-chain --visibility public --accept-visibility-change-consequences
gh repo view nishanthere10/trust-chain --json visibility      # must print PUBLIC
```

Then prove it the way a judge sees it:

```bash
cd "$TEMP" && rm -rf judge-check && git clone --depth 1 https://github.com/nishanthere10/trust-chain judge-check
cd judge-check/trustchain-ai && uv sync --frozen && bash demo.sh && uv run pytest -q
```

Run this from a **logged-out** context (incognito browser for the repo page; a machine/user with no GitHub credentials for the clone). History was scanned on 2 Dec: no `.env`, key, or DB was ever committed, so the flip exposes nothing sensitive. Once public, treat it as permanent.

### Task 8.3 — Submit (by noon IST)
Fill the portal with the 11 fields from `../docs/submission-checklist.md` (assumptions already flagged there: Project ID = `SNH-YLVDNAQT` unless the portal specifies; cut-off assumed noon IST — submit early regardless):
1. Project name: **TrustChain AI**
2. Problem statement: **SNH-AI-05**
3. Track: **AI**
4. Registration ID: **SNH-YLVDNAQT**
5. Team: solo — Nishant Shetty
6. GitHub repo URL
7. Demo video URL (YouTube unlisted)
8. PPT / Drive link
9. Tech-stack summary (one line from README)
10. Key innovation: full-loop closure — evidence → conflict → confidence → mask → citation-gated LLM → HMAC chain → outcome feedback
11. Honesty declaration (synthetic data; compliance-by-design; local-only; LLM never decides)

**Incognito test every link immediately before clicking Submit.** Screenshot the confirmation; save the email.

### Task 8.4 — Record final evidence
Append to `../current-update.md` §8:
| Date | Command / check | Result |
|---|---|---|
| 6 Dec 2026 | Fresh-clone test | demo.sh + pytest green on clean clone at tag v1.0.0-submission |
| 6 Dec 2026 | Submission | submitted <time> IST; confirmation <id/screenshot path> |
| 6 Dec 2026 | Freeze | tag v1.0.0-submission; no code changes after |

Flip `current-update.md §7` Phase 8 → **DONE**.

---

## 3. Acceptance Criteria

- Fresh clone: `uv sync --frozen && bash demo.sh && uv run pytest -q` all exit 0
- Repo visibility is **PUBLIC** and an unauthenticated `git clone` succeeds
- `git log --all --full-history -- .env` empty; `data_label` distinct = `{SYNTHETIC}`
- Submission form: 11/11 fields, all links pass incognito, confirmation captured

---

## 4. Constraints (non-negotiable)

- ZERO code changes after the freeze commit
- No secrets in history; synthetic labels only; measured numbers only
- Guardrails in every artifact ("compliance-by-design"; "only one of five surveyed…"; "100% built 2–6 Dec 2026")
- Submit before noon IST even if something is imperfect — a working submission beats a perfect non-submission

---

## 5. Verification Steps

1. Tag push visible on GitHub (`/tags`).
2. Fresh-clone block fully green (paste).
3. Incognito link checks (paste URL list + OK).
4. Confirmation screenshot stored (path in evidence log).

---

## 6. Review Checklist

- [ ] Freeze commit tagged + pushed
- [ ] Fresh clone green end-to-end
- [ ] No `.env` in history; no keys anywhere
- [ ] All data SYNTHETIC
- [ ] 11/11 fields; incognito-verified links
- [ ] Evidence log + phase map updated

---

## 7. Rollback

Not applicable — final phase. If submission fails at the portal, retry before the assumed noon-IST cut-off; only correct **docs** if required.

---

## 8. Graph Update (final snapshot)

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — final graph for the record.

---

## 9. After Submission — Phase B (V2) Entry Point

Per `../docs/trustchain-ai-updated-tech-stack.md` (read it fully before starting):
1. **Stage 1** — reliability/observability: OpenTelemetry spans, optional Langfuse (sanitized), Promptfoo local regression, Hypothesis invariant tests
2. **Stage 2** — Next.js/TypeScript/MUI viewer; PostgreSQL + SQLAlchemy 2.x + Alembic migration of the 6 tables
3. **Stage 3** — LangGraph workflows around the existing domain services + `langgraph-checkpoint-postgres` (HMAC ledger stays independent)
4. **Stage 4** — Qdrant hybrid retrieval; benchmark against the Phase-A RRF baseline (Recall@5, MRR, latency, RAM) before adopting
5. **Stage 5** — Docker Compose deployment hardening; secrets management; tenant isolation

**Preserve the deterministic domain modules** — they are the moat. Evaluation-first: rerun `scripts/eval_rag.py` and `bench_scenarios.py` after every V2 change; adopt nothing the numbers don't justify.

---

**SUBMITTED. Keep the raw video and the DB snapshot until results on 14 Dec.**