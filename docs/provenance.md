# Provenance and Disclosure

**Project:** TrustChain AI — SNH SpectoV 2026, AI track, statement SNH-AI-05.
**Registration ID:** SNH-YLVDNAQT.

## What was built, and when

- **Build window:** 2–6 December 2026. The repository history starts on 2 Dec 2026
  (first commit `a8ee92c`, docs and phase plans).
- **Fresh slate.** No earlier codebase is reused. The PRD decision log records
  "RecoverIQ dropped; fresh slate" on 2 Dec 2026, and every document in this
  repository states the same position.
- The evidence graph, deterministic scorer, conflict detector, confidence model,
  RBI policy mask, hybrid retrieval, citation gate, HMAC audit chain, viewer and
  tests under `trustchain-ai/` were written during that window.
- **AI coding assistant used.** Implementation was AI-assisted. Every module is
  explainable from this repository: the design docs state the behaviour, the
  phase plans state the build order, and the tests state the guarantees. The PPT
  AI checklist discloses the tools and models.

## Third-party components

See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). In short:

- **Qwen2.5-1.5B-Instruct** (Apache-2.0), run locally through Ollama — drafts text only.
- **BAAI/bge-small-en-v1.5** (MIT) via FastEmbed — dense embeddings.
- **bm25s** (MIT) — lexical retrieval.
- FastAPI / Starlette / Pydantic / Uvicorn / NumPy / pytest / httpx — MIT or BSD.

No model is fine-tuned. No training data is used. No cloud model is called in
the default path.

## Data

All case, evidence, consent, outcome and calibration data is **synthetic** and
labelled `SYNTHETIC`. No real bank, borrower or claimant data is used or implied.

## Rules

The policy corpus is 26 verbatim clauses of `RBI/2026-27/223`, stored in
`requirements/05-rbi-guidelines.json` and cited by exact clause ID. The system is
**compliance-by-design**, not "guaranteed compliant": the deterministic checks
implement a curated subset, and conflicts route to a human.

## Honest scope

- Error attribution (F8) is cut from the hackathon build and scheduled for V2.
- Brier score and the 3-bin calibration table are V2; per-outcome `brier_error`
  is still stored because the schema requires it.
- The HMAC signature covers the decision payload. The outcome is appended after
  the decision and is attested by its database row, not by the signature.
