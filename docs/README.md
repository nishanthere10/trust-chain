# TrustChain AI — documentation index

**Last reviewed:** 5 Dec 2026. **Submission target:** 6 Dec 2026, noon IST. Final readiness reconciliation distinguishes the offline F1–F12 benchmark, the direct Groq adapter smoke, and the separate chatbot smoke; the full live F9 decision path remains unverified.

## Source-of-truth hierarchy

1. [`../requirements/01-prd.md`](../requirements/01-prd.md) — product scope and acceptance; authoritative.
2. [`adr/0001-domain-agnostic-debug-traces.md`](adr/0001-domain-agnostic-debug-traces.md) — generic event, API, privacy, authentication, integrity, and retention contract.
3. [`techstack.md`](techstack.md), [`schema.md`](schema.md), and [`api-design.md`](api-design.md) — implementation/runtime contracts. Legacy engine behavior remains documented for compatibility.
4. [`frontend-design.md`](frontend-design.md) and [`DESIGN.md`](DESIGN.md) — viewer adaptation and visual reference; not behavior specifications.
5. [`current-update.md`](../current-update.md) and [`../AGENTS.md`](../AGENTS.md) — operational state and agent workflow, not normative product requirements.

`DESIGN.md` (uppercase) is visual reference. `../requirements/design.md` (lowercase) documents the legacy deterministic engine. Do not conflate them.

## Developer website

The static product and SDK landing page is [`../index.html`](../index.html), and the browser documentation portal is [`index.html`](index.html) at `/docs/`. Portal routes use `/docs/?page=<slug>` and render original Markdown. The public portal intentionally lists **developer setup and integration docs only**; it does not expose internal planning, submission, metrics, or design records. This repository index remains the broader source-of-truth map. The agent guide is also exposed as the fixed read-only MCP resource `trustchain://docs/agent-guide`; [`../llms.txt`](../llms.txt) is a static Markdown discovery index, not an MCP endpoint. Preview and browser-check instructions are in [`../apps/trustchain-site/README.md`](../apps/trustchain-site/README.md).

## Developer docs exposed in the portal

- [`developer-docs.md`](developer-docs.md) — curated developer doc map.
- [`getting-started.md`](getting-started.md) — local server and first trace quickstart.
- [`agent-guide.md`](agent-guide.md) — agent integration and MCP setup/gotchas; available as a fixed read-only MCP resource.
- [`developer-guide.md`](developer-guide.md), the Python/TypeScript SDK READMEs, [`api-design.md`](api-design.md), [`adr/0001-domain-agnostic-debug-traces.md`](adr/0001-domain-agnostic-debug-traces.md), [`schema.md`](schema.md), and [`threat-model.md`](threat-model.md) — implementation references.
- [`../examples/rbi-decision-agent/README.md`](../examples/rbi-decision-agent/README.md) — verified synthetic decision/outcome walkthrough; SDK-to-decision linking is explicit and caller-side. This guide is also a developer-docs subroute.

## Repository documentation index

| Document | Purpose |
|---|---|
| [`../README.md`](../README.md) | Product front door, repository layout, local run instructions |
| [`../index.html`](../index.html) | Browser landing page with SDK setup, copyable quickstarts, and site navigation |
| [`index.html`](index.html) | Searchable developer docs portal with a sidebar, article outline, and Markdown source links |
| [`developer-guide.md`](developer-guide.md) | Integrate Python/TypeScript SDKs, custom metrics, privacy, and evaluation boundaries |
| [`../apps/rbi-rag-chatbot/README.md`](../apps/rbi-rag-chatbot/README.md) | Fictional local RAG showcase and its model/retrieval setup |
| [`trace-debugger-acceptance.md`](trace-debugger-acceptance.md) | Generic debugger acceptance matrix and evidence |
| [`verification.md`](verification.md) | Test, live integration, browser evidence, and submission blockers |
| [`benchmark.md`](benchmark.md) | Metric provenance; legacy benchmarks versus current chatbot stage evidence |
| [`threat-model.md`](threat-model.md) | Security boundaries, residual risk, and safe deployment checklist |
| [`qa.md`](qa.md) | Concise judge/developer questions and honest answers |
| [`submission-checklist.md`](submission-checklist.md) | Eleven form fields, freeze gates, and outstanding owner actions |
| [`ppt-outline.md`](ppt-outline.md) / [`video-script.md`](video-script.md) | Content plans only; actual PPT/video artifacts remain separate |

## Implementation and reference docs

- [`api-design.md`](api-design.md) — legacy and generic HTTP contracts.
- [`schema.md`](schema.md) — legacy and additive generic trace tables and signing.
- [`techstack.md`](techstack.md) — repository runtime/dependency details; some sections describe legacy-only paths.
- [`frontend-design.md`](frontend-design.md) — viewer tokens, interaction, accessibility.
- [`provenance.md`](provenance.md) and [`../THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) — AI/data/component disclosure.
- [`scalability.md`](scalability.md) — current local storage baseline and migration considerations.
- [`rubric-coverage.md`](rubric-coverage.md) — rubric map and compatibility scope.
- [`trustchain-ai-updated-tech-stack.md`](trustchain-ai-updated-tech-stack.md) — post-hackathon migration reference, not current implementation.

## Architecture in one paragraph

Python/TypeScript passive spans → local/self-hosted SQLite generic trace storage (`trustchain.debug.v1`) → project discovery from recorded trace manifests → project-scoped paginated inspection and read-only playback → per-trace HMAC integrity verification. With no trace records, the viewer opens Connect; after records arrive, its default route selects the latest recorded project. The connection check is a real read-only API request and confirms viewer read access only. Metadata-only capture and secret redaction are defaults; no model/provider is called automatically. For SNH-AI-05, `examples/rbi-decision-agent/` explicitly correlates a generic SDK trace with the existing synthetic signed decision and outcome records, making evidence → decision → synthetic outcome → verified calibration inspectable in one viewer journey. The SDK remains generic and does not infer domain semantics; this caller-side bridge is an example, not automatic integration for every connected app. The isolated fictional RAG chatbot under `apps/rbi-rag-chatbot/` remains separate Python SDK compatibility evidence and depends on the public SDK/API, not TrustChain server internals. BM25, optional dense retrieval/reranking, and Groq/Ollama/retrieval-only generation are reported according to what actually ran; Groq egress is explicitly disclosed and prompts are never added to TrustChain metadata-only traces.

## Metric and claim boundaries

- TrustChain records telemetry supplied or measured by the SDK/application; it does not compute generic answer-quality evaluations.
- Missing token/duration telemetry is unavailable, not zero. Reranker scores are not evaluation scores.
- HMAC verifies signed stored records, not truthfulness or complete instrumentation.
- The public RBI source corpus is real public text; chatbot interactions and all fixture/demo cases are synthetic.
- Do not say “guaranteed compliant” or “world’s first”. The legacy five-product comparison has a narrow prescribed claim; it is not a claim against LangSmith/Langfuse or all observability products.
- Actual PPT/PDF, video, Project ID confirmation, and repository access check remain owner/external actions. Deadline: **6 Dec 2026, noon IST**.
