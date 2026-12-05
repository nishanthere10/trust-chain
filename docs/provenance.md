# Provenance and Disclosure

**Project:** TrustChain AI — Self-Auditing AI Decision & Trace Platform.

## Architecture Overview

- Built as a clean-slate, modular platform: a FastAPI trace & decision server (`trustchain/server/`), fail-open Python and TypeScript SDKs (`trustchain/packages/`), an embedded Trace & Decision Viewer, and an interactive RBI compliance RAG reference app (`apps/rbi-rag-chatbot/`) plus a linked decision/outcome example (`examples/rbi-decision-agent/`).
- Every core guarantee — dual HMAC-SHA256 hash chains, deterministic policy conflict gates, verified-only Beta-Binomial calibration, counterfactual attribution, and fail-open SDK redaction — is backed by automated tests in `trustchain/server/tests/`, `apps/rbi-rag-chatbot/tests/`, `examples/rbi-decision-agent/`, and `trustchain/packages/sdk-ts/`.

## Third-party components

See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). In short:

- **Qwen2.5-1.5B-Instruct** (Apache-2.0), run locally through Ollama — drafts text only.
- **Groq API** — optional hosted LLM provider for fast online drafting.
- **BAAI/bge-small-en-v1.5** (MIT) via FastEmbed — dense embeddings.
- **bm25s** (MIT) — lexical retrieval.
- FastAPI / Starlette / Pydantic / Uvicorn / NumPy / pytest / httpx — MIT or BSD.

No model is fine-tuned and no training data is used.

## Data

All case, evidence, consent, outcome, calibration, prompt, and answer fixtures
are **synthetic** demo data. No real bank, borrower, or claimant records are
used or implied. The RBI guideline corpus (`data/rbi_guidelines.json`) contains
26 verbatim public clauses of `RBI/2026-27/223` cited by exact clause ID.

## Security & Verification Boundaries

- The system is **compliance-by-design**: deterministic checks enforce policy rules and route conflicts to human review.
- HMAC-SHA256 verification proves integrity of signed stored trace and decision records, detecting any post-hoc tampering of persisted fields.
- SDKs use explicit instrumentation and fail-open delivery so tracing never breaks host application control flow.
