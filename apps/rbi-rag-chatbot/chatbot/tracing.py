from __future__ import annotations

import os
from typing import Any

from trustchain_debug import DebugTraceClient


def start_trace(client: Any = None):
    if client is None:
        base_url = os.environ.get("TRUSTCHAIN_TRACE_URL")
        if not base_url:
            return None
        client = DebugTraceClient(
            base_url=base_url,
            project_id=os.environ.get("TRUSTCHAIN_PROJECT_ID", "rbi-rag-chatbot-demo"),
            app_name="rbi-rag-chatbot",
            api_token=os.environ.get("TRUSTCHAIN_API_TOKEN"),
            timeout=float(os.environ.get("TRUSTCHAIN_TRACE_TIMEOUT_SECONDS", "1")),
            # Metadata-only is the SDK default; chat content is never sent here.
        )
    return client.start_trace(metadata={"demo": "fictional", "corpus": "public-rbi-text"})


def record_pipeline(
    trace: Any,
    retrieval: dict[str, Any],
    generation: Any,
    *,
    root_event_id: str,
    pipeline_ms: float,
) -> None:
    if trace is None:
        return
    timings = retrieval["stage_durations_ms"]
    counts = retrieval["candidate_counts"]
    methods = retrieval.get("stage_methods", {})
    stage_reasons = retrieval.get("stage_reasons", {})
    trace.record(
        event_id=root_event_id,
        kind="application",
        name="chat_request",
        status="ok",
        attributes={
            "pipeline_duration_ms": pipeline_ms,
            "retrieval_mode": retrieval["mode"],
            "generation_status": generation.status,
        },
    )
    count_for = {"sparse": "sparse", "dense": "dense", "rrf": "fused", "rerank": "reranked"}
    event_names = {
        "sparse": "bm25_search" if methods.get("sparse") == "bm25s" else "keyword_fallback",
        "dense": "dense_embedding",
        "rrf": "rrf_fusion",
        "rerank": "flashrank_reranking",
    }
    for stage in ("sparse", "dense", "rrf", "rerank"):
        duration = timings.get(stage)
        trace.record(
            kind="retrieval",
            name=event_names[stage],
            parent_event_id=root_event_id,
            status="ok" if duration is not None else "skipped",
            duration_ms=duration,
            attributes={
                "retrieval_mode": retrieval["mode"],
                "method": methods.get(stage) or methods.get("fusion"),
                "candidate_count": counts.get(count_for[stage], 0),
                "not_run_reason": stage_reasons.get(stage) if duration is None else None,
            },
        )
    trace.record(
        kind="retrieval",
        name="context_assembly",
        parent_event_id=root_event_id,
        status="ok" if counts["reranked"] else "skipped",
        attributes={
            "context_document_count": counts["reranked"],
            "not_run_reason": "no_retrieved_passages" if not counts["reranked"] else None,
        },
    )
    trace.record(
        kind="model" if generation.provider else "generation",
        name="answer_generation",
        parent_event_id=root_event_id,
        status="ok" if generation.provider else "skipped",
        duration_ms=(
            generation.duration_ms
            if generation.provider and len(generation.provider_attempts) == 1
            else None
        ),
        provider=generation.provider,
        model=generation.model,
        input_tokens=generation.input_tokens,
        output_tokens=generation.output_tokens,
        attributes={
            "generation_status": generation.status,
            "citation_check": generation.citation_check,
            "fallback_reason": generation.fallback_reason,
            "provider_attempts": list(generation.provider_attempts),
            "provider_attempt_ms": generation.duration_ms,
            "not_run_reason": generation.fallback_reason if not generation.provider else None,
        },
    )
