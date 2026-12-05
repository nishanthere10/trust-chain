# TrustChain AI — submission PPT outline

**Problem:** SNH-AI-05 · **Registration ID:** SNH-YLVDNAQT · **Submission target:** 6 Dec 2026, noon IST.

This is an outline, not an exported PPT/PDF. Preserve the organizer's five required sections and the required AI checklist. For SNH-AI-05, lead with the synthetic decision → signed outcome → verified calibration workflow. Present the Python/TypeScript SDKs as the reusable audit layer, and the fictional RBI RAG app only as supporting compatibility evidence. The caller-side generic trace → distinct signed decision-ID link and real viewer journey were verified; describe it as an explicit example, not automatic SDK correlation. Never imply that public RBI source text is synthetic.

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

- Generic SDK capture is passive and fail-open; it never calls a provider. The separate legacy F9 message-draft path can use Groq when configured, while deterministic code owns policy and decisions.
- HMAC covers stored records; events are not re-executed during playback.
- TypeScript and Python packages are included in this checkout. Public registry publication is not verified; show the local build/install workflow.
- The decision/outcome demonstration is synthetic and separate from generic SDK semantics. The example caller explicitly stores the distinct legacy decision ID in its generic trace; this is not automatic correlation for other applications.

## 04 — AI block, decision/outcome proof, and compatibility

- Lead with the synthetic legacy decision example: show the decision, its evidence/conflict/confidence/policy context, record an outcome, verify the separate outcome HMAC chain, and inspect calibration derived from verified events.
- The LLM is not the decision-maker. Outcomes are stored-integrity verified; this does not authenticate the asserted actor or prove the reported outcome true. Existing pre-ledger outcomes are unverified and excluded from calibration.
- The generic trace SDK/viewer is a separate reusable instrumentation surface. The verified example caller links its generic trace to the distinct saved decision record; no SDK schema or decision API coupling is implied.
- Supporting compatibility proof: a fictional local chatbot over public RBI text used BM25-only retrieval and a locally built Python SDK wheel; its synthetic interactions were captured metadata-only. Dense retrieval and live chatbot generation were unavailable in that run. This is separate from the decision example's optional Groq F9 draft path.
- No chatbot context precision/recall, faithfulness, answer relevance, or accuracy score is claimed; no labeled chatbot evaluation dataset or disclosed judge was used.
- No fine-tuning or training is claimed. List exact model/provider only if it was active in the actual recording.

## 05 — Impact and demo summary

- The live demo should show the caller-linked generic trace → saved synthetic decision → separately signed outcome → verified calibration journey; then show the chatbot integration as separate compatibility evidence.
- State clearly that linkage is explicit and caller-side, with separate trace/decision IDs and signatures; it is not automatic instrumentation. Demonstrate missing telemetry as **Not reported**; do not infer missing values or answer quality.
- Explain boundaries: attribution is partial/heuristic, no automatic instrumentation, no chatbot quality judge, HMAC is not proof of truth/actor identity, and the local service is not multi-tenant.
- Do not claim superiority over LangSmith/Langfuse or broad observability products. The existing five-repository survey applies only to the legacy decision-engine comparison; any use of the prescribed line must remain exactly: “the only one of the five surveyed that closes the loop.” Never say “world’s first”.

## Required AI checklist

| Item | Disclose accurately |
|---|---|
| Models/providers | Groq is the selected online provider for the synthetic decision F9 path; Ollama remains optional local. One direct adapter smoke succeeded with model `qwen/qwen3.8-27b` and 73/72 provider-reported tokens, but the full live decision-draft path remains unverified. The separate chatbot's one Groq turn returned 642/88 tokens; its latest offline compatibility run used BM25-only retrieval fallback. These are separate runs—report only the provider/model active in the final recording. |
| Dataset | Public RBI text for the chatbot corpus; synthetic prompt/example interactions; no real borrower data. |
| Fine-tuning/training | None unless separately performed and evidenced. |
| Token usage | Show provider-reported tokens only and label their exact run: direct decision-provider adapter smoke 73/72; separate chatbot Groq turn 642/88; offline chatbot integration `null`. The direct adapter smoke does not verify the full F9 endpoint. Do not combine values. |
| Latency | A 10-run-per-scenario offline decision benchmark is recorded in `benchmark.md`; it measured deterministic fallback and an injected gate probe, not Groq. Quote only with those conditions. The separate single reranker query is not p50/p95. |
| GPU/memory | The offline decision run measured TrustChain server RSS only; hosted-provider RSS and GPU usage were unavailable. Report only values and conditions from `benchmark.md`. |
| Embedding/vector DB | Dense embedding stage optional and currently unverified; no chatbot quality metric follows from the retrieval ranking score. |
| RAG/agent/multimodal | Describe the real pipeline and active fallback. No general agent or multimodal claim. |

## Closing slide

“TrustChain makes a synthetic decision/outcome workflow inspectable, and gives developers a reusable SDK for tracing their own applications.”

**Artifact status:** PPT/PDF not yet produced or uploaded. Verify Drive access in an incognito/logged-out session before marking complete.
