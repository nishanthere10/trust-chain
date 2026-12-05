# Demo and judge Q&A

Use these answers as accurate short responses. If the live machine differs from the recorded state, say what the active health/status fields show instead of reciting a planned architecture as if it ran.

## 1. What is TrustChain?

A self-hosted, domain-agnostic trace layer: developers explicitly instrument steps, then inspect ordered events, replay the recorded sequence without re-executing work, and verify stored-record integrity. It is passive; it does not decide, block, approve, score, or change the application's result.

## 2. How does another developer use it?

Start the TrustChain server, install the Python or TypeScript SDK from this repository checkout, configure the endpoint and optional bearer token, then wrap existing model/retrieval/tool/policy calls with spans or record explicit events. See [`developer-guide.md`](developer-guide.md). Framework discovery is not automatic. A locally built Python wheel has been installed and exercised with the reference chatbot; public PyPI/npm publication has not been verified.

## 3. What does the RBI chatbot prove?

It is a fictional, local reference app over the public RBI text. It demonstrates an existing RAG application instrumented with the SDK. The chatbot and TrustChain are separate processes; the chatbot depends on the SDK/API, not TrustChain server internals. TrustChain receives metadata and telemetry by default, not the prompt, retrieved passage, or answer.

## 4. Which pipeline stages actually ran?

The 5 Dec offline two-process run used BM25-only retrieval and retrieval fallback, then verified a seven-event parent-linked metadata-only trace from a locally built Python SDK wheel. Dense retrieval and reranking were disabled for that run. A separate one-turn Groq chatbot smoke is also recorded, as is a single direct decision-provider adapter smoke; neither is a quality benchmark, and neither verifies the full F9 decision endpoint. Check the active `retrieval_mode`, provider, and per-stage status before narrating a live run.

## 5. Are tokens, latency, or quality scores invented?

No. Span durations are measured around the wrapped work; a provider token count is present only if the app/provider reports it. Missing telemetry is “Not reported”/`null`, while measured numeric zero remains zero. Custom attributes are supplied by the developer and are not independently validated by TrustChain.

## 6. Why no context precision or faithfulness score?

Similarity and reranker scores are not evaluation labels. Context precision/recall require a labeled query-document set; faithfulness and answer relevance need a disclosed evaluator/judge and human review. No such chatbot evaluation has been run, so these scores remain unavailable.

## 7. What does “verified” mean?

For generic traces, verification checks signed stored records, event ordering/parent links, and the head anchor. In the separate synthetic decision workflow, outcome events are also HMAC-signed, chained, bound to the decision HMAC, and independently verified; calibration uses only verified events. Neither signature proves that an outcome is true, that an actor assertion is authenticated, or that instrumentation is complete.

## 8. Does replay call the model again?

No. Replay navigates the persisted event list. It has no provider/tool/policy execution path, so it cannot repeat external side effects.

## 9. Is TrustChain an evaluation platform like LangSmith or Langfuse?

Not feature-for-feature. This build focuses on explicit local capture, trace inspection, read-only replay, and integrity verification. It does not claim automatic instrumentation, a hosted collaboration workspace, a general evaluator, or built-in RAG/LLM quality scoring. Developers can attach their own measured telemetry and link externally run evaluations through documented custom attributes.

## 10. What is the main security limitation?

The current service is a trusted single-operator deployment with a shared bearer token, not multi-tenant isolation. Keep it local/private, protect the HMAC key and database, and review the [threat model](threat-model.md). HMAC integrity is not a truth oracle.

## 11. Why keep the earlier decision-engine demos?

They remain synthetic, hidden under the collapsed **Examples** group, and preserved for route/API compatibility. They are optional examples, not prerequisites for using the domain-agnostic SDK.

## 12. What remains before submission?

The actual PPT/PDF and video recording/upload, organizer confirmation of Project ID format, owner identity fields, final repo access check, and frozen-checkout verification still need owner action. The deadline remains **6 Dec 2026, noon IST**.
