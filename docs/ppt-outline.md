# TrustChain AI — submission PPT outline

**Problem:** SNH-AI-05 · **Registration ID:** SNH-YLVDNAQT · **Submission target:** 6 Dec 2026, noon IST.

This is an outline, not an exported PPT/PDF. Preserve the organizer's five required sections and the required AI checklist. For SNH-AI-05, lead with the synthetic decision → signed outcome → verified calibration workflow. Present the Python/TypeScript SDKs as the reusable audit layer, and the fictional RBI RAG app only as supporting compatibility evidence. Do not claim the generic SDK trace is correlated to the legacy decision record unless that exact linkage is verified. Never imply that public RBI source text is synthetic.

## 01 — Basic information

- TrustChain AI
- SNH SpectoV 2026 · AI track · SNH-AI-05
- Owner name and Project ID: fill from registration/organizer confirmation; do not guess the Project ID.
- Domain-agnostic AI trace debugger and recorder.

## 02 — Problem and context

- SNH-AI-05 asks for decisions that expose evidence, conflicts, uncertainty, policy, outcomes, and what happened after the decision.
- TrustChain's synthetic decision workflow demonstrates that arc with deterministic policy checks and recorded outcomes; developers still need a reusable way to inspect application traces.
- The generic Python/TypeScript SDKs explicitly capture events for read-only replay and stored-record integrity verification.
- Non-claims: HMAC does not prove outcome truth or actor identity; SDK telemetry does not establish complete instrumentation or correct behavior.

## 03 — Solution overview

Suggested diagram:

```text
Synthetic AI-05 example:
evidence → deterministic checks → policy → decision → signed outcome event
                                                     │
                                                     ▼
                                    verified-only calibration view

Reusable developer layer (shown separately):
Python / TypeScript SDK → generic trace API → inspect → replay → verify
```

- SDK capture is passive and fail-open by default; no provider calls are made by TrustChain.
- HMAC covers stored records; events are not re-executed during playback.
- TypeScript and Python packages are included in this checkout. Public registry publication is not verified; show the local build/install workflow.
- The decision/outcome demonstration is synthetic and separate from generic SDK semantics. No single SDK-to-decision correlation is claimed in this version.

## 04 — AI block, decision/outcome proof, and compatibility

- Lead with the synthetic legacy decision example: show the decision, its evidence/conflict/confidence/policy context, record an outcome, verify the separate outcome HMAC chain, and inspect calibration derived from verified events.
- The LLM is not the decision-maker. Outcomes are stored-integrity verified; this does not authenticate the asserted actor or prove the reported outcome true. Existing pre-ledger outcomes are unverified and excluded from calibration.
- The generic trace SDK/viewer is a separate reusable instrumentation surface. The current demo does not claim a correlated generic SDK trace for that legacy decision.
- Supporting compatibility proof: a fictional local chatbot over public RBI text used BM25-only retrieval and a locally built Python SDK wheel; its synthetic interactions were captured metadata-only. Dense retrieval and live Ollama generation were unavailable in that run.
- No chatbot context precision/recall, faithfulness, answer relevance, or accuracy score is claimed; no labeled chatbot evaluation dataset or disclosed judge was used.
- No fine-tuning or training is claimed. List exact model/provider only if it was active in the actual recording.

## 05 — Impact and demo summary

- The live demo should show synthetic evidence → decision → recorded outcome, separate outcome verification, and calibration; then show the generic SDK trace viewer and the chatbot integration as supporting examples.
- State clearly that the generic SDK and legacy decision/outcome path are not yet correlated in one trace. Demonstrate missing telemetry as **Not reported**; do not infer missing values or answer quality.
- Explain boundaries: attribution is partial/heuristic, no automatic instrumentation, no chatbot quality judge, HMAC is not proof of truth/actor identity, and the local service is not multi-tenant.
- Do not claim superiority over LangSmith/Langfuse or broad observability products. The existing five-repository survey applies only to the legacy decision-engine comparison; any use of the prescribed line must remain exactly: “the only one of the five surveyed that closes the loop.” Never say “world’s first”.

## Required AI checklist

| Item | Disclose accurately |
|---|---|
| Models/providers | BM25 has no model. FastEmbed BGE-small, FlashRank TinyBERT, and local Ollama/Qwen are optional; state which were actually loaded in the recorded demo. |
| Dataset | Public RBI text for the chatbot corpus; synthetic prompt/example interactions; no real borrower data. |
| Fine-tuning/training | None unless separately performed and evidenced. |
| Token usage | Show provider-reported tokens only. Current integration has `null` token counts because no live Ollama generation ran. |
| Latency | Use measured values from a documented run; the current single reranker query is not p50/p95 and should not be presented as a benchmark. |
| GPU/memory | Report only measured values; otherwise “not measured”. |
| Embedding/vector DB | Dense embedding stage optional and currently unverified; no chatbot quality metric follows from the retrieval ranking score. |
| RAG/agent/multimodal | Describe the real pipeline and active fallback. No general agent or multimodal claim. |

## Closing slide

“TrustChain makes a synthetic decision/outcome workflow inspectable, and gives developers a reusable SDK for tracing their own applications.”

**Artifact status:** PPT/PDF not yet produced or uploaded. Verify Drive access in an incognito/logged-out session before marking complete.
