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
| [`../apps/rbi-rag-chatbot/README.md`](../apps/rbi-rag-chatbot/README.md) | Interactive local RAG showcase and its model/retrieval setup |
| [`trace-debugger-acceptance.md`](trace-debugger-acceptance.md) | Trace debugger acceptance matrix and evidence |
| [`verification.md`](verification.md) | Test, live integration, and browser verification evidence |
| [`benchmark.md`](benchmark.md) | Measured latency, memory, and stage benchmark provenance |
| [`threat-model.md`](threat-model.md) | Security boundaries, residual risk, and safe deployment checklist |
| [`video-script.md`](video-script.md) | Shot-by-shot demo script with exact routes & clicks |

## Implementation and reference docs

- [`api-design.md`](api-design.md) — decision, run, and trace HTTP contracts.
- [`schema.md`](schema.md) — SQLite tables and HMAC integrity chaining.
- [`techstack.md`](techstack.md) — repository runtime and dependency details.
- [`provenance.md`](provenance.md) and [`../THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) — AI/data/component disclosure.
- [`scalability.md`](scalability.md) — local storage baseline and migration considerations.

## Architecture in one paragraph

Python/TypeScript explicit spans → local/self-hosted SQLite trace storage (`trustchain.debug.v1`) → project discovery from recorded trace manifests → project-scoped paginated inspection and read-only playback → per-trace HMAC-SHA256 integrity verification. With no trace records, the viewer opens Connect; after records arrive, its default route selects the latest recorded project. Built-in PII redaction is enabled by default before persistence. `examples/rbi-decision-agent/` correlates an SDK trace with signed decision and outcome records, making evidence → decision → synthetic outcome → verified calibration inspectable in one viewer journey. The isolated RAG chatbot under `apps/rbi-rag-chatbot/` demonstrates Python SDK integration with BM25, optional dense retrieval/reranking, and Groq/Ollama/retrieval-only generation.

## Metric and claim boundaries

- TrustChain records telemetry supplied or measured by the SDK/application; missing token/duration telemetry is unavailable, not zero.
- HMAC-SHA256 verifies signed stored records, detecting any post-capture tampering of persisted fields.
- The public RBI source corpus (`data/rbi_guidelines.json`) is real public text; chatbot interactions and all fixture/demo cases are synthetic.
- Deterministic checks implement a curated rule subset and route conflicts to human review (**compliance-by-design**).
- Actual PPT/PDF, video, Project ID confirmation, and repository access check remain owner/external actions. Deadline: **6 Dec 2026, noon IST**.
