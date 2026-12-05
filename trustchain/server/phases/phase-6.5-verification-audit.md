# Phase 6.5 — Verification & Provenance Audit (before packaging)

**Goal:** Turn "it works on my machine" into evidence a judge can check without trusting us. Produce `docs/verification.md` (F1–F12 with pasted command output), `docs/threat-model.md`, and the missing adversarial tests (key rotation, row swap, concurrent writes, offline mode). Fix every stale claim in the doc set.

**Why this phase exists:** Phases 1–6 build; Phase 7 writes marketing. Nothing currently re-proves the PRD's 12 features against the finished system, and four failure modes are untested. Judges score Technical 25 % — a verification artifact is the cheapest way to earn it.

**Deadline:** 5 Dec 2026, after Phase 6, before Phase 7.
**Estimated effort:** 2.5–3 h.

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` (expect the Phase 6 commit). `uv run pytest -q` — must already be green.
3. Copy the stage checklist into `.forge/plan.md`.

---

## 1. Orient

| File | Why |
|---|---|
| `../docs/rubric-coverage.md` | §2 F1–F12 matrix (the rows you must prove), §5 rival table, §7 risk register |
| `../requirements/01-prd.md` | §6.1–6.12 acceptance criteria |
| `../requirements/04-deep-research.md` | §rival survey with repo links (source for the provenance table) |
| `../docs/schema.md` | §5 hash-chain contract, §4.2 evidence contract, §4.5 outcomes |
| `../docs/techstack.md` | §8 budgets (the numbers you assert) |

---

## 2. Tasks

### Task 6.5.1 — `docs/verification.md` — F1–F12 with pasted output (60 min)

For each row, run the command, paste the **actual output** (trimmed), and mark PASS/FAIL. No row may say "should work".

| ID | Command | Must show |
|---|---|---|
| F1 | `curl -s $B/api/v1/cases/C-1042` | `len(evidence) >= 4`, `len({sources}) >= 3`, every tier in 1–4 |
| F2 | `curl -s $B/api/v1/trace/$T.json` | `reasoning_path.scorer_reason_codes` non-empty; `wc -l app/domain/scorer.py` < 150 |
| F3 | `pytest -q -k conflict` + ₹5 case POST | `MINOR_DRIFT` only, exactly one conflict |
| F4 | POST Meera 21:00 | `band=medium`, `route=verify_and_nudge`, `prior`+`posterior`+`final` present |
| F5 | POST Meera 21:00 (timed) | `blocked=true`, `454Y(4)`, `telemetry.model=deterministic_template`, `e2e_ms < 200` |
| F6 | GET `.json` + tamper + verify | 11 keys; edit → `hash_mismatch`; delete head → `head_truncated` |
| F7 | POST outcome `paid` | `alpha_after = alpha_before + 1`; calibration `n` increments |
| F8 | — | **CUT** — print the one-line reason and the V2 pointer |
| F9 | POST C-0005 | `REFUSED: UNGROUNDED_WAIVER_CLAIM`, `policy.final_action=human_review`, gate ms < 2 |
| F10 | manual 9-point walkthrough | each of the 9 passes (link Phase 5 evidence) |
| F11 | `uv run python scripts/seed.py` | `79` cases, 5 demo fixtures present, `SYNTHETIC` only |
| F12 | `bash demo.sh` + `pytest -q` + `bench_scenarios.py` | all exit 0; numbers match `benchmark.md` |

Header of the file:
```markdown
# Verification — F1–F12
Build: <git describe --tags> · Date: <IST> · Machine: <CPU/RAM> · Commit: <sha>
Every row below was executed against the committed build; output is pasted verbatim.
```

### Task 6.5.2 — `docs/threat-model.md` (30 min)

| Threat | Attack | Detection | Test |
|---|---|---|---|
| T1 In-place edit | `UPDATE traces SET payload_json=...` | `hash_mismatch` at that seq | `test_tamper_edit_detected` |
| T2 Head truncation | `DELETE FROM traces WHERE seq=MAX(seq)` | `__head__` anchor mismatch → `head_truncated` | `test_tamper_delete_head` |
| T3 Middle deletion | delete a non-head row | `seq_gap` at the hole | `test_tamper_seq_gap` |
| T4 Row swap | swap `payload_json` between seq 1 and 2 | hash mismatch at seq 1 (prev_hash chain breaks) | **new** `test_tamper_row_swap` |
| T5 Wrong key | verify with a different `TRUSTCHAIN_HMAC_KEY` | every block fails | **new** `test_verify_wrong_key_fails` |
| T6 Forged outcome | rewrite `outcome.actual` in JSON | not signed → detected by recomputing the signed subset? **No** — outcome is outside the signature by design; the DB row is the authority. Document this limit explicitly. | documented, not tested |
| T7 Replay/double submit | same outcome twice | `409 OUTCOME_ALREADY_RECORDED` | `test_outcome_once_only` |
| T8 Concurrent decisions | two simultaneous POSTs | unique seq, chain still valid | **new** `test_concurrent_runs_unique_seq` |

**Honesty rule:** T6 is a real limitation — say so in the doc and in the PPT limitations line ("the signature covers the decision; the outcome is appended and attested by the DB row"). Do not imply the chain signs outcomes.

### Task 6.5.3 — Adversarial tests: confirm they exist and can fail (30 min)

Phase 4 owns these tests; this phase re-verifies them and records the output in `docs/threat-model.md`. If any is missing, add it now:

1. **`test_tamper_row_swap`** — run two decisions, `UPDATE` seq 1's `payload_json` to seq 2's value and vice versa; `verify` → `verified=false`, `broken_at=1`.
2. **`test_verify_wrong_key_fails`** — build a chain with key A, restart the app with key B, `verify` → `verified=false` (`hash_mismatch` at seq 1). Proves the key is load-bearing, not decorative.
3. **`test_concurrent_runs_unique_seq`** — `ThreadPoolExecutor` with 2–4 concurrent `POST /decisions/run`; assert all `seq` distinct and `verify` still green.
4. **Mutation check** — comment out the `prev_hash` assignment in `append_trace`, run the suite, confirm the chain tests go red, then revert. A test that cannot fail is not evidence.

### Task 6.5.4 — `scripts/validate_seed.py` (30 min)

A gate that fails loudly if a fixture drifts (fixtures are contract, not decoration):

```python
"""Assert the seed contract from docs/schema.md §7. Exit 1 on any drift."""
CHECKS = [
    ("case count",            "SELECT COUNT(*) FROM cases", 79),
    ("synthetic only",        "SELECT COUNT(*) FROM cases WHERE data_label!='SYNTHETIC'", 0),
    ("C-0002 claim ts",       "SELECT ts FROM evidence_items WHERE case_id='C-0002' AND field='payment_claim'", "2026-12-02T14:10:00+05:30"),
    ("C-0002 sync ts",        "SELECT ts FROM evidence_items WHERE case_id='C-0002' AND field='payment_status'", "2026-12-02T20:55:00+05:30"),
    ("C-0004 claim paise",    "SELECT value_json FROM evidence_items WHERE case_id='C-0004' AND field='claim_amount_paise'", "5000000"),
    ("C-0005 waiver text",    "SELECT COUNT(*) FROM evidence_items WHERE case_id='C-0005' AND value_json LIKE '%settle for 30%'", 1),
    ("missing consent row",   "SELECT COUNT(*) FROM evidence_items WHERE field='after_hours_consent' AND value_json='null'", ">=1"),
    ("tier1/2 verified",      "SELECT COUNT(*) FROM evidence_items WHERE trust_tier<=2 AND is_verified=0", 0),
    ("tier3/4 unverified",    "SELECT COUNT(*) FROM evidence_items WHERE trust_tier>=3 AND is_verified=1", 0),
    ("money is integer",      "SELECT COUNT(*) FROM evidence_items WHERE field LIKE '%paise' AND CAST(value_json AS INTEGER)!=value_json", 0),
]
```
Every timestamp in the DB must match `+05:30` (regex over `ts`, `ingested_at`, `created_at`).

### Task 6.5.5 — Re-run the contrast check (10 min)

Phase 5 owns `scripts/check_contrast.py` (it must read hex values from `app/static/viewer.html` `:root`, not a copy). Re-run it here and paste the ratios into `docs/verification.md` F10. If it does not exist, create it now:

```python
"""WCAG 2.2 contrast for every token pair the viewer uses. Exit 1 on any failure."""
PAIRS = [("ink on canvas", "#0a0a0a", "#fffaf0", 4.5), ("body on canvas", "#3a3a3a", "#fffaf0", 4.5),
         ("white on teal", "#ffffff", "#1a3a3a", 4.5), ("ink on pink", "#0a0a0a", "#ff4d8b", 4.5),
         ("ink on coral", "#0a0a0a", "#ff6b5a", 4.5), ("ink on ochre", "#0a0a0a", "#e8b94a", 4.5),
         ("ink on mint", "#0a0a0a", "#a4d4c5", 4.5), ("muted on canvas", "#6a6a6a", "#fffaf0", 4.5)]
```
Read the real hex values from `app/static/viewer.html` `:root` rather than duplicating them — if the CSS changes, the check must follow. Print each ratio; fail if any pair is below its threshold.

### Task 6.5.6 — Stale-claim sweep (15 min)

Grep the whole tree for numbers and statuses that changed, and fix them:
- `73` cases → `79` (rubric-coverage F11, schema §7, any phase acceptance, current-update).
- `D9` "GAP" → LOCKED (rubric-coverage §6, docs/README §1, §5).
- `feats.md` "to be added" → retired (design.md is the behaviour source; the F1–F12 matrix is `docs/verification.md`).
- `6/6 tests` → "entire suite green (N tests)".
- Any `pytest -q -k` example that no longer matches a test name.

### Task 6.5.7 — `requirements/feats.md` decision (10 min)

Either write a 40-line `requirements/feats.md` (F1–F12: behaviour in one sentence + the acceptance command) or retire the file. **Recommended:** retire it and amend `requirements/design.md`'s authority line to `subordinate to 01-prd.md`, because `docs/verification.md` now carries the acceptance matrix. A referenced-but-missing file is a credibility leak in a public repo.

---

## 3. Test Requirements — Acceptance Criteria

```bash
cd trustchain-ai
uv run python scripts/seed.py && uv run python scripts/validate_seed.py     # exit 0
uv run python scripts/check_contrast.py                                     # exit 0, prints ratios
uv run pytest -q -k "row_swap or wrong_key or concurrent"                   # 3 passed
uv run pytest -q                                                            # whole suite green
bash demo.sh                                                                # 7 steps green
test -s ../docs/verification.md && test -s ../docs/threat-model.md
# every F-row is PASS or explicitly CUT with a reason
grep -c "| PASS" ../docs/verification.md | grep -qE '^(1[01]|12)$'
# no stale claims (exclude this plan file, which lists the strings it removes)
! grep -rn "73 cases\|D9.*GAP\|6/6 tests\|feats.md (to be added)" --include='*.md' --exclude='phase-6.5-verification-audit.md' ..
```

---

## 4. Constraints

- Verification output is **pasted, not paraphrased**. If a row fails, fix the code or mark it FAIL — never soften the wording.
- New tests must be able to fail. Mutate the code once (e.g. skip the prev_hash assignment) and confirm the test goes red; revert.
- Schema change for `UNIQUE(seq)` means delete + reseed, never a migration (schema §1.7).
- T6 (outcome outside the signature) is documented as a limitation, not hidden.
- Do not touch `tests/acceptance` if it exists.

---

## 5. Review Checklist

- [ ] `docs/verification.md`: 11 PASS + 1 CUT (F8), each with real output
- [ ] `docs/threat-model.md`: 8 threats, 7 tested, 1 documented limitation
- [ ] Row swap, wrong key, concurrency tests exist and fail when the invariant is broken
- [ ] `validate_seed.py` catches a deliberately corrupted fixture (prove it: change one value, run, see exit 1, revert)
- [ ] `check_contrast.py` reads tokens from the HTML, not a copy
- [ ] Zero stale claims (`73`, `D9 GAP`, `feats.md to be added`, `6/6`)
- [ ] `design.md` authority line no longer references a missing file

---

## 6. Verification Steps

1. Run §3; paste output into `.forge/plan.md` and into `docs/verification.md`.
2. Deliberately break one invariant (comment out `prev_hash` assignment) → 3 tests red → revert → green.
3. `git commit -m "test: verification matrix, threat model, adversarial chain tests"`.

---

## 7. Rollback

```bash
git revert HEAD          # code+test phase: revert restores the previous green suite
rm -f data/trustchain.db* && uv run python scripts/seed.py   # if a schema change landed
```

## 8. Graph update

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```
Confirm `docs/verification.md`, `docs/threat-model.md` and the new tests appear in the report, and the report is newer than every edit.

## 9. Update `../current-update.md`

Evidence row: verification PASS count, new tests, seed-validator output, contrast ratios, stale-claim sweep. Flip §7 Phase 6.5 → DONE.

---

## 10. Next Phase

**Phase 7 — README, PPT, video, submission package.** Every number it quotes comes from `benchmark.md`; every claim it makes is proven in `docs/verification.md`.
