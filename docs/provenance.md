# Provenance and Disclosure

**Project:** TrustChain AI — SNH SpectoV 2026, AI track, statement SNH-AI-05.
**Registration ID:** SNH-YLVDNAQT.

## What was built, and when

- **Build window:** 2–6 December 2026. The repository history starts on 2 Dec 2026
  (first commit `a8ee92c`, docs and phase plans).
- **Fresh slate.** No earlier codebase is reused. The PRD decision log records
  "RecoverIQ dropped; fresh slate" on 2 Dec 2026, and every document in this
  repository states the same position.
- The generic trace server, Python and TypeScript SDKs, viewer, and tests under
  `trustchain/` were built during that window. The separate fictional RAG
  reference app lives under `apps/rbi-rag-chatbot/` and uses the public Python
  SDK/API rather than importing server internals. Legacy decision/agent examples
  remain under `trustchain/` for compatibility.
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

All case, evidence, consent, outcome, calibration, prompt, and answer fixtures
are **synthetic** and labelled as demo data. No real bank, borrower, or claimant
records are used or implied. The chatbot's RBI guideline corpus is real public
source text, not synthetic data.

## Rules

The policy corpus is 26 verbatim clauses of `RBI/2026-27/223`, stored in
`requirements/05-rbi-guidelines.json` and cited by exact clause ID. The system is
**compliance-by-design**, not "guaranteed compliant": the deterministic checks
implement a curated subset, and conflicts route to a human.

## Honest scope

- The generic SDK records explicitly instrumented telemetry; it does not compute
  evaluation scores, validate custom metric truth, or instrument frameworks
  automatically.
- Dense retrieval and live Ollama generation were unavailable in the 4 Dec
  local verification. A separate one-query probe ran BM25 plus FlashRank; see
  `benchmark.md` for its limits and provenance.
- HMAC verification covers the signed stored trace state/events. It does not
  prove truthful measurements, complete capture, or application correctness.
- The legacy decision-engine and agent-run features remain separate, optional
  compatibility examples; their historical metrics do not describe the chatbot.
