# Phase 7.5 — Rehearsal & Failure Drills (judge-readiness)

**Goal:** Rehearse the demo under the conditions that actually break demos, and be able to answer the questions judges ask. No new features. Every drill produces evidence in `.forge/plan.md`.

**Why this phase exists:** the build is proven on the build machine. A judge may run it on a laptop with no network, no Ollama, port 8000 taken, or a cold clone. The video may need a second take. Presentation is 10 % of the score and the technical gate is "functional implementation" — a demo that dies live is worse than a slightly less polished one.

**Deadline:** 5 Dec 2026 (evening, before the freeze), 6 Dec morning as buffer.
**Estimated effort:** 2 h.

**Forge Flow:** Orient → Drill → Record → Fix → Verify → Review → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. `git log --oneline -5` (expect the Phase 7 commit). `uv run pytest -q` green.
2. Read `../docs/submission-checklist.md` §3–§5 and `../docs/verification.md`.
3. Copy the drill checklist into `.forge/plan.md`.

---

## 1. Drill matrix — each drill has a pass condition

| # | Drill | How to induce | Pass condition |
|---|---|---|---|
| D1 | **Cold clone, no network** | `git clone` to a temp dir; disable Wi-Fi / `set HTTP_PROXY=http://127.0.0.1:9`; `uv sync --frozen` (may need cache), `bash demo.sh` | demo.sh completes; `health.rag_mode == "bm25_only"`; log line says dense index unavailable; **no crash, no hang** |
| D2 | **Ollama absent** | `ollama stop` or rename the binary; run C-0001 morning decision | 200 OK; `telemetry.model == "deterministic_template"`; viewer shows the amber "LLM unavailable" banner; decision still renders fully |
| D3 | **Port 8000 busy** | start a dummy listener on 8000, then `bash demo.sh` | script either picks another port (`PORT=8001`) or prints an actionable message — never a silent failure |
| D4 | **DB missing** | delete `data/trustchain.db`, start server, hit `/health` | `db: ok` after schema init; `/cases/C-0001` → 404 (not 500) until seeded |
| D5 | **HMAC key absent** | unset the env var, POST a decision | 500 `HMAC_KEY_MISSING`; `/health` still 200 with `hmac_key_loaded:false`; viewer shows the error state, not a blank page |
| D6 | **Double-click race** | click "Run decision" twice fast in the viewer | two traces, distinct `seq`, chain still verifies; UI does not interleave renders |
| D7 | **Tamper mid-demo** | `sqlite3` edit during a live run | verify turns red and names the block; re-seed restores green in < 10 s |
| D8 | **Fresh machine timing** | stopwatch the full golden path (seed → 3 beats → tamper) | under 4:30, i.e. fits the video budget |

**D1 is the most important.** If a judge clones the repo on a machine with no network, FastEmbed cannot download `bge-small-en-v1.5`. The system must degrade to `bm25_only` and keep working — that path is built in Phase 3 but never drilled. If it hangs on a model download instead of failing fast, add a short timeout to the embedder init and prove D1 again.

---

## 2. Tasks

### Task 7.5.1 — Run D1–D8 and record results (60 min)

One row per drill in `.forge/plan.md`: drill, command, observed output, PASS/FAIL. Fix any FAIL in the same session; re-run the drill after the fix. **Do not proceed with a failing drill that a judge could trigger.**

### Task 7.5.2 — `docs/qa.md` — judge Q&A sheet (30 min)

Ten questions, each answered in ≤ 3 sentences, each pointing at a file/command that proves it:

| # | Question | Answer skeleton | Proof |
|---|---|---|---|
| 1 | "Where is the ML? Did you train anything?" | No training — the PS asks for an engine, confidence and attribution; training on 50 synthetic cases would be fake. Deterministic-first is the defensible choice; the only model writes text. | `docs/rubric-coverage.md` §4, `docs/verification.md` F2 |
| 2 | "How do you know the LLM didn't make the decision?" | Route, mask and confidence are computed before the LLM is called; the LLM returns `message_text` only; the gate can refuse but never approve. | `app/domain/pipeline.py` order, `telemetry.model`, trace key order |
| 3 | "Why Beta-Binomial?" | Conjugate, small-sample-safe, interpretable α/β, no training data required; bucket = persona × action. | `schema.md` §4.6, `confidence.py` |
| 4 | "What if three sources disagree?" | Weighted median + spread → Agreement; strong-signal rule (0.85 vs 0.15) forces `escalate_human`. | `design.md` §3.2–3.4, `test_confidence_strong_signal_escalates` |
| 5 | "Isn't this a JSON printer?" | Tamper evidence, conflict detection, pre-decision mask, outcome loop, and the same engine on insurance. | `demo.sh`, `docs/verification.md` |
| 6 | "Is the hash chain real?" | HMAC-SHA256 over canonical payload minus outcome/integrity, plus a `__head__` anchor that catches truncation. | `schema.md` §5, `docs/threat-model.md` |
| 7 | "Which numbers are measured?" | Only those in `benchmark.md`: p50/p95 over 10 runs, tokens from Ollama's response fields, RSS via psutil. | `benchmark.md`, `bench_scenarios.py` |
| 8 | "Is this RBI-compliant?" | Compliance-by-design, not guaranteed; 26 verbatim rules, deterministic checks, human review on conflict. | `requirements/05-rbi-guidelines.json` |
| 9 | "Does it scale?" | Deterministic core is stateless; SQLite → Postgres seam; calibration table is small; Qdrant is the V2 retrieval swap. | `docs/techstack.md`, V2 doc |
| 10 | "What did you build in the 6 days vs reuse?" | Fresh build 2–6 Dec; commit history is the evidence; AI coding agent disclosed. | `docs/provenance.md`, `git log` |

Write these as prose in `docs/qa.md`, not as a table of stubs.

### Task 7.5.3 — Timed walkthrough of the 9-point judge test (20 min)

Run `docs/frontend-design.md §8` start to finish with a stopwatch, narrating aloud as if to a judge. Record the time per point. Any point that needs a sentence you have not written down becomes a line in `docs/qa.md` or a label in the viewer.

### Task 7.5.4 — Backup set (10 min)

Create `../backup/` (gitignored) with:
- `repo-<sha>.zip` (frozen tree),
- `trustchain.db` snapshot after a green verify,
- `ppt.pdf`, `video.mp4`,
- `links.txt` (repo, video, Drive) with the access setting used for each.

Rules say the participant is solely responsible for lost links. This is the insurance policy.

### Task 7.5.5 — Second recording, if the first has a flaw (optional, 30 min)

Keep take 1. If any beat stumbles, record take 2 and keep both until winners are announced (14 Dec).

---

## 3. Test Requirements — Acceptance Criteria

```bash
cd trustchain-ai
test -s ../docs/qa.md && grep -c "^## Q" ../docs/qa.md | grep -q 10
test -s .forge/plan.md && grep -c "PASS" .forge/plan.md | grep -qE '^[5-9]$|^[1-9][0-9]$'
# offline mode proven
grep -q "bm25_only" .forge/plan.md
# template path proven
grep -q "deterministic_template" .forge/plan.md
# backup exists and is not committed
test -d ../backup && ! git check-ignore -q ../backup || true
```

Manual: D1–D8 all PASS, walkthrough timed, Q&A sheet complete.

---

## 4. Constraints

- No feature work in this phase. If a drill fails, the fix is the smallest change that makes the failure mode graceful.
- Every fix still ends with `pytest -q` green and a fresh `demo.sh` run.
- `docs/qa.md` answers must be true — no answer may promise something the code does not do.
- Backup stays out of git.

---

## 5. Review Checklist

- [ ] D1 offline clone: `bm25_only`, no hang, demo completes
- [ ] D2 Ollama absent: template path + amber banner
- [ ] D3 port busy: actionable behaviour
- [ ] D4 missing DB: 404 not 500
- [ ] D5 key absent: 500 on run, health ok
- [ ] D6 double-click: unique seq, valid chain
- [ ] D7 tamper + restore under 10 s
- [ ] D8 full path under 4:30
- [ ] `docs/qa.md` has 10 real answers with proof pointers
- [ ] Backup set exists outside git

---

## 6. Rollback

```bash
git revert HEAD          # drills are verification-only; revert any small fix the same way
```

## 7. Graph update

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```
Confirm `docs/qa.md` and any drill-driven fix appear in the report and the report is newer than every edit.

## 8. Update `../current-update.md`

Evidence rows for D1–D8, walkthrough time, backup path. Flip §7 Phase 7.5 → DONE.

---

## 9. Next Phase

**Phase 8 — Freeze, fresh-clone final test, submit.**
