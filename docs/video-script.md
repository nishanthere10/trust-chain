# TrustChain AI — browser demo video script

**Target length:** 4:30 (under the 5-minute maximum) · **Capture:** actual synthetic decision/outcome workflow, generic trace viewer, and (if time permits) local chatbot compatibility flow. **Submission target:** 6 Dec 2026, noon IST.

This is a recording script, not a completed video. Confirm the current app health and retrieval mode before recording. If an optional stage is absent, say it is unavailable and show the UI's missing/skip state; do not narrate it as if it ran.

## Before recording

1. Start TrustChain with a temporary synthetic database/key and open the legacy decision example. Do not use an owner database or real customer records.
2. Select a seeded synthetic decision case and confirm it is labeled synthetic.
3. Keep a second tab on the generic Traces viewer. Do not imply it contains the same decision unless the correlation is proven.
4. If showing the optional chatbot, start it separately, use a synthetic question, and confirm the active retrieval mode from `/api/health` before narration.
5. Keep API tokens, environment files, and local secrets out of the screen capture.

## 0:00–0:20 — Problem and boundaries

**Visual:** Open the synthetic decision example and show its synthetic label.

**Voiceover:** “SNH-AI-05 is about making an AI decision inspectable: its evidence, policy, outcome, and what happened afterward. This demo uses synthetic cases only.”

## 0:20–1:20 — Inspect the decision

**Visual:** Select a synthetic case. Show evidence, conflicts, confidence components, policy references, and final action.

**Voiceover:** “The legacy example makes the decision path visible. Regulatory references come from the canonical public corpus; internal controls are labeled separately. Attribution is still heuristic, not a causal root-cause proof.”

Do not claim legal compliance or that the LLM chooses, blocks, approves, or scores the decision.

## 1:20–2:10 — Record and verify an outcome

**Visual:** Record a synthetic outcome, open the direct outcome-verification result, then show the calibration panel's signed count and legacy-unverified count.

**Voiceover:** “A new outcome is appended to a separate HMAC chain and bound to the signed decision record. Calibration uses verified outcome events; older outcomes are shown as unverified and excluded.”

Add: “This verifies stored integrity, not whether the reported outcome is true or who entered it. The actor value is an assertion, not an authenticated identity.”

## 2:10–3:00 — Generic SDK trace layer

**Visual:** Switch to the generic Traces view, select a separately captured synthetic SDK trace, inspect events, replay, and verify.

**Voiceover:** “The Python and TypeScript SDKs give developers a reusable way to explicitly capture and inspect their own application events. This generic trace is separate from the legacy decision record; we do not claim they are correlated in this demo. Playback reads stored events and does not rerun work.”

## 3:00–3:50 — Supporting RAG compatibility

**Visual:** If time and the runtime permit, submit a synthetic question to the isolated chatbot and show the actual active stages and its metadata-only trace. Skip this section if the service is unavailable.

**Voiceover:** “This fictional local RAG app is compatibility evidence, not the decision engine. BM25 ran in the verified integration; dense retrieval and live Ollama generation were unavailable. No answer-quality score was evaluated.”

Show missing tokens/quality as `Not reported`/`null`. Do not show one-query timings as percentiles.

## 3:50–4:30 — Close

**Visual:** Return to verified outcome panel, then show the SDK setup guide.

**Voiceover:** “TrustChain pairs a concrete synthetic decision/outcome demonstration with reusable Python and TypeScript tracing. The SDK records only what an app explicitly instruments. Stored integrity is not truth, automatic coverage, or guaranteed compliance.”

## Production and honesty checks

- Keep the final video at or below five minutes and show the working browser.
- Use the active runtime's values and statuses; do not substitute seeded numbers.
- Never show real borrower/customer records, `.env`, API tokens, or HMAC keys.
- Do not say “guaranteed compliant” or “world's first”. Do not describe heuristic attribution as root cause or imply the SDK trace correlates to the legacy decision.
- Use “compliance-by-design” only as a design intent; do not present it as a legal guarantee.
- The actual video file, hosting link, and incognito playback check remain pending.
