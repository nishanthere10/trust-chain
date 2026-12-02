# TrustChain AI — PPT Outline (SNH SpectoV 2026 Submission)

**Problem:** `SNH-AI-05` | **Reg:** `SNH-YLVDNAQT` | **Team:** TrustChain AI
**Built:** 2–6 Dec 2026 | **Demo:** 3 min live | **Built 2–6 Dec 2026 in this repo**

---

## Slide 1 — Title (10s)

**TrustChain AI** — Self-auditing AI decision engine for loan-recovery compliance
*SNH SpectoV 2026 · Problem SNH-AI-05 · Reg SNH-YLVDNAQT*
"Every decision is deterministic, evidence-cited, and tamper-evident. The LLM writes text only — it never decides."

---

## Slide 2 — The Problem (20s)

**Recovery compliance is broken today:**
- Banks use black-box ML or manual checklists → no audit trail
- LLM "agents" hallucinate waivers, promise settlements they can't enforce
- No tamper-evident record → regulators can't verify post-hoc
- **Result:** Fines, reputational damage, borrower harm

**Our thesis:** Compliance requires *deterministic gates* + *cited evidence* + *tamper-evident traces* — not smarter LLMs.

---

## Slide 3 — Architecture Overview (20s)

```
Evidence → Scorer (D19) → Conflicts (D2) → Mask (D2) → Confidence (60/40)
    ↓
Retrieval (bm25s+FastEmbed+RRF top-5) → Citation Gate (subset + waiver refusal + Tier-1 bypass)
    ↓
Template/Ollama → Draft → Gate → Trace (HMAC-SHA256 + __head__ anchor) → Outcome (Brier + Beta buckets)
```

**Key invariant:** LLM writes text only. Deterministic system decides/blocks/approves.

---

## Slide 4 — Live Demo (90s)

**[Switch to browser: http://127.0.0.1:8000/]**

1. **Hero** — 5 synthetic cases (Clean, Conflict, 21:00 Block, Insurance, Waiver)
2. **C-0003 Meera @21:00** → Mask blocks call (rule 454Y(4)), schedules 09:00 WhatsApp, confidence 62/medium
3. **C-0002 Conflict** → Soft CONFLICTING (tier Δ=3), escalate_human, trace shows evidence + conflicts
4. **C-0005 Waiver** → Citation gate refuses (454Y(8), 454Z(8)), route → human_review
5. **Trace verify** → Chain OK, HMAC chain intact, __head__ anchor matches
5. **Outcome** → Record "no_response" → Brier 0.38, calibration bucket updates
6. **Tamper** → Edit payload → Chain turns red (hash_mismatch)

---

## Slide 5 — The Audit Chain (30s)

**Every decision = one HMAC-SHA256 block + `__head__` anchor**

```
Block N:  HMAC(key, prev_hash || "\n" || canonical(payload))
Anchor:   HMAC(key, "HEAD:" + head_hash)
```

**Tamper detection (5 modes, all detected):**
| Attack | Detection |
|--------|-----------|
| Edit payload | `hash_mismatch` at block N |
| Truncate head | `head_truncated` (anchor mismatch) |
| Seq gap | `seq_gap` at first missing seq |
| Row swap | `hash_mismatch` at swapped block |
| Wrong key | `hash_mismatch` on all blocks |

**Concurrency:** 4 parallel appends → unique seqs 1..4, chain validates.

---

## Slide 6 — Outcomes & Calibration (30s)

**One-shot, per-trace, Brier + Beta-binomial**

- `predicted_p = final_confidence / 100`
- `success = 1 if actual == "paid" else 0`
- `brier = (predicted_p - success)²`
- **Bucket update:** `α += success`, `β += (1-success)` (α₀=β₀=2)
- **Posterior** = `α / (α + β)` → feeds back into confidence
- **3-bin table:** Low [0,50), Medium [50,75), High [75,100] → MRR, observed rate, Brier

**After 20 replay outcomes:** `n=21`, 5 buckets, `brier_score=0.256`

---

## Slide 7 — Retrieval Quality (20s)

**Phase A: bm25s + FastEmbed + RRF(k=60) top-5**

| Metric | Score | Gate |
|--------|-------|------|
| Recall@5 | **1.0000** | **PASSED** (≥1.0) |
| MRR | 1.0000 | — |
| Exact hit rate | 1.0000 | — |

**20 golden queries** from `requirements/05-rbi-guidelines.json` — every expected rule ID in top-5.
FlashRank + policy reranker deferred to V2.

---

## Slide 8 — Benchmarks (20s)

| Scenario | Path | p50 | p95 | Budget |
|----------|------|-----|-----|--------|
| 21:00 call block | Mask hit, no LLM | 0.7 ms | 1.0 ms | < 200 ms |
| Morning nudge | Template path | 21.4 ms | 25.0 ms | < 6 s |
| Conflict + waiver | Template + gate | 19.6 ms | 31.2 ms | < 6 s |

*Ollama not installed → template path used. Tokens = 0. App RSS ~44 MB. CPU-only, no GPU.*

---

## Slide 9 — The Viewer (20s)

**Single-page vanilla JS, 8 sections, design.md tokens**

- Hero (5 cases) + Decision + Evidence (tier badges) + Conflicts (flag/severity chips)
- Confidence waterfall (60/40 bars) + Policy (rule chips)
- Reasoning (retrieval/cited/draft/gate) + Trace (Verify button) + Outcome (form)
- **WCAG AA**, design.md tokens (`--canvas`, `--teal`, `--ochre`, `--coral`, `--mint`)

---

## Slide 10 — Honesty Rules (15s)

**Non-negotiable — enforced in code & docs:**

1. All data **synthetic**; no real bank/borrower data
2. **compliance-by-design** — never "guaranteed compliant"
3. **The only one of the five surveyed that closes the loop** — never "world's first"
4. Every demo number **measured**, never modelled
5. Say "Meera 62" — never hardcode or claim "always 62"
5. Blank in benchmarks > fake numbers
6. Every number reproducible with one command

---

## Slide 11 — Submission Checklist (15s)

| Item | Status |
|------|--------|
| Repo private until freeze | ✅ |
| 73 tests passing | ✅ |
| 20-case replay + calibration | ✅ |
| Benchmarks measured (no modelled) | ✅ |
| Golden RAG eval (Recall@5=1.0) | ✅ |
| 6 PRD core tests green | ✅ |
| `demo.sh` end-to-end | ✅ |
| `docs/benchmark.md` filled | ✅ |
| PPT + video script ready | ✅ |
| Fresh-clone rehearsal | ⏳ Next |

---

## Slide 12 — Thank You (10s)

**TrustChain AI** — The only one of the five surveyed that closes the loop.
**Repo:** `https://github.com/nishanthere10/trust-chain` (private until freeze)
**Problem:** `SNH-AI-05` | **Reg:** `SNH-YLVDNAQT` | **Built 2–6 Dec 2026**

*Questions?*