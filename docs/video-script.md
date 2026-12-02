# TrustChain AI — Video Script (SNH SpectoV 2026 Submission)

**Duration:** 3:00 max | **Format:** Screen capture + voiceover | **Resolution:** 1920×1080
**Problem:** `SNH-AI-05` | **Reg:** `SNH-YLVDNAQT`

---

## 0:00–0:10 — Hook (Title Card)

**Visual:** Black screen → "TrustChain AI" logo fade in
**Voiceover:** "TrustChain AI — the self-auditing AI decision engine for loan-recovery compliance. Built 2–6 December 2026 for SNH SpectoV 2026, problem SNH-AI-05."

---

## 0:10–0:30 — The Problem

**Visual:** Split screen — left: "Black-box ML" (red X), right: "Manual checklists" (red X). Center: "No audit trail" (warning icon).
**Voiceover:** "Banks today use black-box ML or manual checklists for recovery compliance. No audit trail, no evidence trail, no tamper proofing. Regulators can't verify post-hoc. Fines, reputational damage, borrower harm."

**Visual:** "Our thesis: Compliance requires deterministic gates + cited evidence + tamper-evident traces — not smarter LLMs."

---

## 0:30–0:55 — Architecture (Diagram Animation)

**Visual:** Animated pipeline:
```
Evidence → Scorer(D19) → Conflicts(D2) → Mask(D2) → Confidence(60/40)
    ↓
Retrieval(bm25s+FastEmbed+RRF top-5) → Citation Gate(subset+waiver+Tier1)
    ↓
Template/Ollama → Draft → Gate → Trace(HMAC-SHA256 + __head__) → Outcome(Brier+Beta)
```

**Voiceover:** "Evidence flows through deterministic stages — scorer, conflicts, mask, confidence. Then retrieval with hybrid RRF. Citation gate checks every cited rule. LLM writes text only — deterministic system decides. Every decision goes to an HMAC-SHA256 chained audit ledger with a keyed `__head__` anchor."

**Key overlay:** "LLM writes text only. Deterministic system decides."

---

## 0:55–1:30 — Live Demo: The 5 Cases

**Visual:** Browser at `http://localhost:8000/`

**Case 1: Clean (C-0001)** — Click "Clean" → Decision shows route=verify_and_nudge, confidence 71, no conflicts, evidence table with T1/T2 badges.
**Voiceover:** "Clean case — high confidence, no conflicts, whatsApp message allowed."

**Case 2: Conflict (C-0002)** → Conflict panel shows CONFLICTING flag, soft severity, tier Δ=3, nodes: borrower says paid, gateway says unpaid, CRM says promised Friday.
**Voiceover:** "Soft conflict — borrower claims paid, gateway says unpaid, CRM notes promised Friday. Tier gap 3, soft severity, escalates to human."

**Case 3: Meera @21:00 (C-0003)** → Mask blocks outbound call (rule 454Y(4)), schedules WhatsApp next day 09:00, confidence 62, citation_gate=not_run.
**Voiceover:** "Meera at 21:00 — contact hours rule 454Y(4) blocks the call, reschedules to whatsApp next morning. Mask hit, no LLM call, 0.6ms."

**Case 4: Insurance (C-0004)** → Domain=insurance_claim, mask no-op, hard BALANCE_MISMATCH → human_review.
**Voiceover:** "Insurance domain — mask is no-op, but balance mismatch between claim/assessed triggers hard conflict."

**Case 5: Waiver (C-0005)** → Citation gate refuses (454Y(8), 454Z(8)), route → human_review.
**Voiceover:** "Waiver request — citation gate detects 'settle for less' pattern, refuses with 454Y(8) and 454Z(8), escalates to human."

---

## 1:30–2:00 — Trace Chain & Verification

**Visual:** Click "Audit trace" → shows 11 keys. Click "Verify Chain" → "verified: true, blocks=3, head_hash_match=true".
**Voiceover:** "Every decision is an HMAC-SHA256 block chained to the previous. The `__head__` anchor is `HMAC(key, 'HEAD:' + head_hash)` — keyed so an attacker can't silently delete the tail and rewrite the anchor."

**Visual:** Tamper demo — edit payload → "verified: false, reason: hash_mismatch". Delete head row → "verified: false, reason: head_truncated".
**Voiceover:** "Tamper detection: edit → hash_mismatch. Delete head → head_truncated. Seq gap, row swap, wrong key — all detected."

---

## 2:00–2:20 — Outcomes & Calibration

**Visual:** Outcome form → select "no_response" → POST → shows brier_error=0.3844, bucket α=2→3, posterior=0.4.
**Voiceover:** "One-shot outcomes. Brier score `(predicted_p - success)²`. Beta-binomial buckets with α₀=β₀=2. Posterior = α/(α+β) feeds back into confidence. After 20 replay outcomes: calibration table populated, 3 bins, 5 buckets."

---

## 2:20–2:40 — Benchmarks & Retrieval

**Visual:** Table overlay:
| Scenario | p50 | p95 | Budget |
|----------|-----|-----|--------|
| 21:00 block | 0.7ms | 1.0ms | <200ms |
| Morning nudge | 21ms | 25ms | <6s |
| Conflict+waiver | 20ms | 31ms | <6s |

**Voiceover:** "All measured, not modelled. Mask-hit p95=1ms, full path 25ms. Ollama not installed — template path used. Tokens=0. App RSS ~44MB."

**Visual:** Retrieval table: Recall@5=1.0, MRR=1.0, Exact=1.0. Gate PASSED.
**Voiceover:** "Golden set of 20 queries — every expected rule ID in top-5. Recall@5=1.0, MRR=1.0. Release gate passed."

---

## 2:40–2:55 — Honesty & Submission

**Visual:** Bullet points:
- All data synthetic, compliance-by-design (not "guaranteed")
- "The only one of the five surveyed that closes the loop" (not "world's first")
- Every number measured, never modelled
- Meera 62 measured, never hardcoded
- Blank > fake; one-command reproducibility

**Voiceover:** "Honesty rules: synthetic data only, compliance-by-design not guaranteed compliant, the only one that closes the loop, measured not modelled, reproducible with one command."

---

## 2:55–3:00 — Close

**Visual:** TrustChain AI logo + "The only one of the five surveyed that closes the loop."
**Voiceover:** "TrustChain AI — the only one of the five surveyed that closes the loop. Problem SNH-AI-05, registration SNH-YLVDNAQT. Built 2–6 December 2026. Thank you."

---

## Production Notes

- **Resolution:** 1920×1080, 30fps
- **Audio:** 44.1kHz, noise-gated, -18 LUFS
- **Capture:** OBS Studio, window capture (browser) + mic
- **Editing:** Cut on action, no transitions, hard cuts only
- **Captions:** .srt file from script above
- **File name:** `TrustChain_AI_SNH_SpectoV_2026_Submission.mp4`