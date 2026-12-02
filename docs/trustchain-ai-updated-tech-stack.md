# TrustChain AI — Updated Technology Stack (V2)

**Status:** Proposed post-hackathon architecture, 2 December 2026  
**Purpose:** Build a strong, local-first, production-oriented AI decision platform while keeping the decision logic auditable and deterministic.  
**Important:** This document is the target for the post-submission V2. It does not replace the current hackathon build instructions for 2–6 December 2026.

---

## 1. The architecture decision

TrustChain should remain a **deterministic decision engine with AI-assisted language generation**, not become an autonomous agent that makes regulated decisions.

The system has five authorities:

1. **Domain logic** decides risk, confidence, conflicts and routing.
2. **Policy engine** blocks prohibited actions before execution.
3. **RAG** retrieves the exact, versioned rules and evidence needed for a decision.
4. **LLM** drafts explanations and communications only. It cannot approve, score, waive, or override a policy.
5. **Audit ledger** records the inputs, versions, checks, decision, reviewer action and outcome in a verifiable record.

LangGraph may orchestrate the steps and manage pauses/resumptions. It must not replace the deterministic domain modules.

## 2. Recommended V2 stack

| Layer | Recommended technology | Role and decision |
|---|---|---|
| OS / local development | Windows 11 + WSL2 or native Windows | Keep Windows as the primary development environment. Test Linux deployment separately. |
| Python | Python 3.12.x | Keep the current version for compatibility and reproducibility. |
| Python package manager | `uv` + committed `uv.lock` | Keep. Pin dependencies and use reproducible installs. |
| Backend API | FastAPI + Uvicorn | Keep. API, health checks, streaming status and serving the backend contract. |
| Data validation | Pydantic v2 | Keep. Validate API payloads, graph state boundaries and structured LLM output. |
| Operational database | PostgreSQL | Replace SQLite when multi-user access, concurrency, durable workflows and production records are required. |
| Database access | SQLAlchemy 2.x + Psycopg 3 | Typed persistence layer and PostgreSQL connectivity. Use one driver strategy consistently. |
| Schema migrations | Alembic | Version and review production schema changes. Do not use destructive reseeding as a migration strategy. |
| Workflow orchestration | LangGraph | Explicit stateful graph for retries, human review, pause/resume and long-running case workflows. |
| Workflow persistence | `langgraph-checkpoint-postgres` | Persist graph checkpoints in PostgreSQL so interrupted cases can resume. Keep application records in their own tables/schema. |
| Dense / sparse retrieval store | Qdrant | Versioned retrieval corpus, metadata filters and hybrid dense/sparse search. Use local persistent mode for small development corpora; use a secured Qdrant server for concurrent/production deployments. |
| Embeddings | FastEmbed, initially `BAAI/bge-small-en-v1.5` | CPU-friendly local embeddings. Benchmark replacements before changing the model or vector dimensions. |
| Sparse retrieval / fusion | Qdrant sparse or full-text retrieval + Reciprocal Rank Fusion | Combine exact-term and semantic retrieval. Keep a deterministic ranking path and stable tie-breaks. |
| Reranking | FlashRank | CPU-friendly second-stage reranking. Retain the deterministic policy reranker after it. |
| LLM runtime | Ollama | Local inference; keep a provider adapter so the application is not tied to one model endpoint. |
| LLM model candidates | `qwen3.5:4b` primary evaluation candidate; `qwen3:4b-instruct` comparison/fallback; retain `qwen2.5:1.5b` as a low-memory baseline | Do not pick on model-card claims alone. Select using TrustChain's own quality, latency, schema-pass and RAM benchmark. |
| Structured generation | Ollama JSON Schema output + Pydantic validation + deterministic citation gate | The model returns only approved fields. Validate again in application code; schema-constrained JSON is not a policy or truth guarantee. |
| AI observability | OpenTelemetry + Langfuse Python SDK v5 | Trace retrieval, reranking, model calls, gates, decision stages, latency and errors. Langfuse is optional and must not be a dependency of the decision path. |
| RAG evaluation | RAGAS (development / evaluation only) | Evaluate context precision, context recall and faithfulness. Never call it from the live decision path. |
| LLM red-team / prompt tests | Promptfoo, configured for local Ollama | Adversarial prompts, prompt regression, citation attacks, injection tests and output checks. Disable remote attack generation for local-only runs. |
| Python tests | pytest + Hypothesis + FastAPI TestClient | Unit, API, property-based and regression tests. |
| Python quality | Ruff + mypy + coverage + pip-audit + Bandit | Linting, type checks, test coverage, dependency and common security checks. |
| Frontend | Next.js App Router + TypeScript | Replace the one-file viewer once the core engine and API are stable. |
| UI component system | Material UI (MUI) with a custom theme | Data-heavy, accessible case-management interface. Avoid a stock default theme; build a distinct TrustChain design system. |
| Frontend data / forms | TanStack Query + React Hook Form + Zod | API cache/state, form handling and client-side validation. The backend remains authoritative. |
| Evidence visualization | `@xyflow/react` | Interactive evidence-provenance graph, with source, time, trust tier and conflict edges. |
| Charts | Recharts | Confidence history, reliability bins, outcome trends and retrieval/latency comparisons. |
| Frontend tests | Vitest + Playwright | Component/unit tests and real browser workflow tests. |
| CI | GitHub Actions | Run Python checks, frontend checks, tests, retrieval regression and build checks on every pull request. |
| Deployment | Docker Compose for a reproducible self-hosted/on-premise bundle; native Ollama process | Package API, UI, PostgreSQL and Qdrant for deployment. Keep real borrower data and inference inside the customer's environment. |

## 3. Decisions about the major frameworks

### LangGraph: include in V2

Use LangGraph for orchestration only. Each node should call a small, testable TrustChain service:

- load and validate case;
- assemble evidence;
- retrieve applicable rules;
- detect conflicts;
- calculate risk and confidence;
- apply the deterministic policy mask;
- draft a message with the local LLM;
- validate citations and output;
- pause for human review when required;
- resume after reviewer input or a scheduled event;
- record the outcome and update calibration.

Use a PostgreSQL checkpointer for resumable workflow state. Keep the signed decision trace separate from graph state. Graph checkpoints are operational workflow state; the HMAC ledger is the audit record.

**Do not let an LLM choose whether a legally sensitive action is permitted.** The graph's conditional edges must use deterministic results from TrustChain's domain modules.

### LangChain: do not make it a core dependency

LangGraph can be used without LangChain. Keep a small internal `LLMProvider` interface and an Ollama adapter. Add a specific LangChain integration only if a concrete provider, retriever or tool integration saves meaningful code. Do not refactor the existing RAG pipeline into LangChain merely to list it in the stack.

### Langfuse: include as optional observability

Use the current Python SDK major (v5) with its OpenTelemetry-based instrumentation. Trace stage names, durations, model identifier, prompt version, input/output token counts, retrieval IDs/scores, gate outcomes and error codes.

- Default local mode: telemetry stays local or is disabled.
- Development cloud mode: send synthetic and sanitized cases only.
- Customer/on-premise mode: self-host observability inside the customer's network, or disable external export.
- Never send borrower names, contact details, account numbers, raw documents or unredacted prompts to a hosted observability service.
- Langfuse failure must never stop a decision or prevent the local audit trace from being written.

Do not self-host the full Langfuse Compose stack on the 16 GB development laptop alongside Ollama. Run it remotely for synthetic development telemetry or use a separate adequately sized server.

### LangSmith: do not run alongside Langfuse initially

Choose Langfuse as the single LLM observability platform. Learn LangSmith separately if a team or employer uses it, but do not maintain two tracing/evaluation systems in this project.

### Qdrant: use as the V2 retrieval store, but benchmark it

Use Qdrant for versioned rule/document chunks, embeddings and metadata filters. Start with local persistent mode for development and a small corpus. Move to a secured Qdrant server for concurrent or production use. Compare it against the current BM25S + FastEmbed + RRF + FlashRank baseline before replacing that baseline. Keep the winning retrieval setup based on Recall@5, MRR, citation correctness, latency and memory, not framework preference.

Do not run Qdrant and pgvector as two vector stores. PostgreSQL is the operational database; Qdrant is the retrieval database.

### RAGAS and Promptfoo: use for different jobs

- RAGAS: evaluate retrieval/context quality and groundedness on a labelled test set.
- Promptfoo: regression-test prompt behaviour and run adversarial tests against local Ollama.
- Deterministic checks: remain the release gate for rule IDs, policy blocks, trace validity and expected routing.

For Promptfoo red-team runs, configure local Ollama attack generation and explicitly disable remote generation. Some red-team defaults can send requests to a remote service.

## 4. LLM configuration for a 16 GB RAM, 10-core laptop

Use Ollama as the local runtime. Evaluate these candidates rather than assuming a model is best:

| Candidate | Purpose |
|---|---|
| `qwen3.5:4b` | Main quality candidate to test first. Ollama currently lists a 3.3–4.0 GB model download. |
| `qwen3:4b-instruct` | Smaller comparison/fallback; Ollama lists approximately 2.5 GB. |
| `qwen2.5:1.5b` | Existing low-memory baseline and emergency fallback. |

Keep the effective context window modest (start at 8K, then test 16K if needed) and cap generated tokens by task. Measure actual process RSS, generation speed, p50/p95 end-to-end latency, structured-output pass rate, citation correctness and task quality. Model file size is not the same as total runtime RAM.

Use Ollama's JSON Schema `format` option with a Pydantic-derived schema, then parse and validate the response again in Python. Keep the output surface narrow, for example:

```json
{
  "message_text": "string",
  "cited_rule_ids": ["string"],
  "reasoning_summary": "string"
}
```

The citation gate must validate every returned rule ID against the retrieved/approved corpus. The LLM must not write the final route, confidence, policy result or audit hash.

## 5. Data and audit architecture

### PostgreSQL: operational records

Use PostgreSQL for cases, evidence metadata, consent records, decision runs, review tasks, outcomes, calibration buckets, users/organisations and append-only audit metadata. Use integer paise for money and timezone-aware timestamps.

Use SQLAlchemy 2.x for application persistence and Alembic for migrations. Keep LangGraph's checkpoint tables logically separate from TrustChain's business tables.

### Qdrant: retrieval content

Store rule/document chunks and vectors with payload metadata such as:

- `rule_id`, `source_url`, `source_version`;
- `effective_from`, `effective_to`, `jurisdiction`, `lender_type`;
- `document_id`, `chunk_id`, `content_hash`;
- `tenant_id` when customer-specific documents are introduced.

A retrieved rule is evidence for the decision, not permission to act. The deterministic policy mask remains authoritative.

### HMAC audit ledger: independent of observability

Retain HMAC-SHA256 chaining and a separately stored head anchor. Sign the canonical stored payload bytes. Do not use Langfuse, PostgreSQL row hashes alone, or LangGraph checkpoints as substitutes for the audit ledger. Keep the HMAC key out of source control and logs; use a secrets manager/KMS for hosted deployment and an OS-protected secret for local deployment.

## 6. Security and privacy requirements

- Local inference and local storage remain the default.
- No real borrower data in public demos, hosted evaluation datasets or hosted observability traces.
- Add OIDC-based sign-in and role-based access control only when introducing multiple users or organisations.
- Enforce tenant scoping in every case, evidence, trace and retrieval query.
- Redact or tokenize personal identifiers before prompts and telemetry wherever they are not needed.
- Use TLS in network deployments, encrypted disks/backups, restricted service accounts and a documented retention/deletion policy.
- Keep an immutable audit event for reviewer actions, overrides, policy changes and rule-corpus updates.
- Never market the prototype as guaranteeing regulatory compliance. It is a decision-support and auditability system that requires legal/compliance validation before real use.

## 7. Development dependencies and quality gates

### Python runtime dependencies (V2)

- `fastapi`
- `uvicorn[standard]`
- `pydantic`
- `sqlalchemy`
- `alembic`
- `psycopg[binary,pool]`
- `langgraph`
- `langgraph-checkpoint-postgres`
- `qdrant-client[fastembed]`
- `fastembed`
- `flashrank`
- `numpy`

### Optional development / evaluation dependencies

- `langfuse` (Python SDK v5) and OpenTelemetry SDK packages
- `ragas`
- `promptfoo` (Node-based CLI; configure local Ollama and no remote red-team generation)
- `pytest`, `httpx`, `hypothesis`, `coverage`
- `ruff`, `mypy`, `pip-audit`, `bandit`

Keep evaluation and observability packages out of the production decision path. Use locked versions in `uv.lock` and a separate frontend lockfile.

### CI quality gates

Every pull request should pass:

1. Ruff lint and formatting.
2. mypy on domain and API modules.
3. pytest unit/API/integration tests.
4. Hypothesis tests for policy invariants, confidence bounds and audit-chain mutations.
5. Retrieval golden-set Recall@5 and MRR checks.
6. Promptfoo local regression set for citation hallucination, prompt injection and unsupported-waiver attempts.
7. Frontend type-check, unit tests, Playwright critical-flow test and production build.
8. Dependency/security checks and secret scanning.

Track and report at least: Recall@5, MRR, citation-validity rate, policy-violation count, human-escalation rate, outcome calibration, Brier score, p50/p95 latency, tokens per stage and peak RAM.

## 8. Explicitly do not add yet

- **LangChain as a mandatory runtime layer:** LangGraph is sufficient for the workflow; keep the direct Ollama adapter.
- **LangSmith alongside Langfuse:** pick one observability product.
- **CrewAI / AutoGen / multiple agent frameworks:** they add overlapping orchestration models and weaken the single auditable execution path.
- **LlamaIndex or Haystack in the main runtime:** evaluate them as alternatives only if they beat the Qdrant + deterministic retrieval baseline on a measured corpus benchmark.
- **pgvector alongside Qdrant:** one retrieval database only.
- **LiteLLM at the start:** add only when at least two or three real model providers need to be supported.
- **Redis/Celery by default:** add a queue only when measured background workloads require one. LangGraph checkpointing does not automatically mean every task needs Redis.
- **ML scoring trained on the synthetic replay set:** keep the transparent scorer until there is representative, permitted, labelled real-world data and a proper evaluation plan.
- **Unrestricted autonomous decision agents:** no LLM-controlled financial, compliance or borrower-contact action.

## 9. Migration plan

### Stage 0 — Hackathon submission (2–6 December 2026)

Do not change the locked hackathon stack. Finish the working demo, deterministic tests, tamper verification, real measurements, README, PPT and video. Avoid adding LangGraph, PostgreSQL, Qdrant, Next.js or hosted telemetry before submission.

### Stage 1 — Reliability and observability

Add OpenTelemetry spans and optional Langfuse instrumentation. Add Promptfoo prompt-regression and adversarial tests. Add Hypothesis tests for deterministic invariants. Do not send real or sensitive case data to hosted services.

### Stage 2 — Product UI and persistence

Build the Next.js/TypeScript/MUI interface. Migrate SQLite records to PostgreSQL through SQLAlchemy and Alembic. Add user/organisation boundaries and OIDC/RBAC only when multi-user workflows are needed.

### Stage 3 — Stateful review workflows

Introduce LangGraph around the existing domain services. Add PostgreSQL checkpoints, reviewer interrupts, resumable workflows, explicit retries and timed follow-up events. Confirm that the HMAC trace remains independent of graph checkpoint state.

### Stage 4 — Retrieval scale and comparison

Add Qdrant and ingest versioned rules/documents. Run the same golden set against the current BM25S/FastEmbed/RRF/FlashRank pipeline and the Qdrant hybrid pipeline. Adopt Qdrant only if the measured result justifies the operational cost.

### Stage 5 — Deployment hardening

Package the self-hosted services, document backups/restore, secret rotation, tenant isolation, retention, monitoring and disaster recovery. Keep cloud telemetry off by default for sensitive deployments.

---

## 10. Final technology decisions

| Question | Decision |
|---|---|
| LangChain? | Not a core dependency. |
| LangGraph? | Yes, V2 workflow orchestrator. |
| Langfuse or LangSmith? | Langfuse, with OpenTelemetry and opt-in/sanitized export. |
| Qdrant or pgvector? | Qdrant for retrieval; PostgreSQL for application records. Do not run both vector stores. |
| RAGAS? | Yes, evaluation-only. |
| Promptfoo? | Yes, local prompt regression and adversarial testing. |
| Local model? | Ollama; benchmark Qwen3.5 4B against Qwen3 4B and the existing 1.5B baseline. |
| Frontend? | Next.js + TypeScript + Material UI. |
| Core decision authority? | Deterministic Python domain services and policy mask. |
| Audit authority? | Independent HMAC-SHA256 trace ledger. |

**The goal is not to use the most frameworks. The goal is to build a system whose decisions are explainable, reproducible, testable, resumable and independently verifiable.**
