from __future__ import annotations

import os
from typing import Any

from trustchain_debug import DebugTraceClient


def start_trace(client: Any = None, *, capture_content: bool | None = None):
    if client is None:
        base_url = os.environ.get("TRUSTCHAIN_TRACE_URL")
        if not base_url:
            return None
        if capture_content is None:
            env_flag = os.environ.get("TRUSTCHAIN_CAPTURE_CONTENT", "").strip().lower()
            opt_in = env_flag in ("1", "true", "yes")
        else:
            opt_in = bool(capture_content)
        client = DebugTraceClient(
            base_url=base_url,
            project_id=os.environ.get("TRUSTCHAIN_PROJECT_ID", "rbi-rag-chatbot-demo"),
            app_name="rbi-rag-chatbot",
            api_token=os.environ.get("TRUSTCHAIN_API_TOKEN"),
            timeout=float(os.environ.get("TRUSTCHAIN_TRACE_TIMEOUT_SECONDS", "1")),
            content_mode="opt_in" if opt_in else "metadata_only",
        )
    return client.start_trace(metadata={"demo": "fictional", "corpus": "public-rbi-text"})


def record_linked_decision(
    trace: Any,
    decision: dict[str, Any],
    *,
    parent_event_id: str,
) -> None:
    """Record a metadata-only link from this chat trace to a real RBI decision.

    The viewer resolves ``event_type=decision_result`` plus ``decision_stage``
    events back into the signed decision trace. No question text is recorded.
    """
    if trace is None or not decision.get("trace_id"):
        return
    decision_id = str(decision["trace_id"])
    root_id = f"decision_{decision_id}"
    trace.record(
        event_id=root_id,
        kind="decision",
        name="rbi_loan_recovery_decision",
        parent_event_id=parent_event_id,
        status="ok",
        attributes={
            "event_type": "decision_result",
            "legacy_decision_trace_id": decision_id,
            "case_id": decision.get("case_id"),
            "route": decision.get("route"),
            "blocked": bool(decision.get("blocked")),
            "final_action": decision.get("final_action"),
            "confidence_final": decision.get("confidence_final"),
        },
    )
    for span in decision.get("spans") or []:
        raw_status = span.get("status")
        status = raw_status if raw_status in ("started", "ok", "error", "skipped") else (
            "error" if raw_status in ("blocked", "warn") else "ok"
        )
        trace.record(
            event_id=f"decision_{decision_id}_{span.get('id') or 'stage'}"[:80],
            kind="decision",
            name=str(span.get("name") or "decision_stage"),
            parent_event_id=root_id,
            status=status,
            duration_ms=span.get("duration_ms"),
            attributes={
                "event_type": "decision_stage",
                "legacy_decision_trace_id": decision_id,
                "legacy_span_id": span.get("id"),
                "group": span.get("group"),
                "decision_status": raw_status,
                "summary": str(span.get("summary") or "")[:200],
            },
        )


def record_pipeline(
    trace: Any,
    retrieval: dict[str, Any],
    generation: Any,
    *,
    root_event_id: str,
    pipeline_ms: float,
    question: str | None = None,
    final_answer: str | None = None,
    case_mode: str | None = None,
    audit_verdict: str | None = None,
    blocked: bool = False,
) -> None:
    if trace is None:
        return
    opt_in = getattr(getattr(trace, "client", None), "content_mode", "metadata_only") == "opt_in"
    timings = retrieval["stage_durations_ms"]
    counts = retrieval["candidate_counts"]
    methods = retrieval.get("stage_methods", {})
    stage_reasons = retrieval.get("stage_reasons", {})
    root_kwargs: dict[str, Any] = {}
    if opt_in and question is not None:
        root_kwargs["input"] = {"prompt": question[:900], "case_mode": case_mode or "auto"}
        root_kwargs["output"] = {
            "answer": (final_answer or generation.answer)[:1400],
            "verdict": audit_verdict or ("BLOCK" if blocked else "ALLOW"),
            "blocked": blocked,
        }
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
        **root_kwargs,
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
    model_kwargs: dict[str, Any] = {}
    if opt_in and question is not None:
        cited = [str(hit.get("rule_id", "")) for hit in (retrieval.get("hits") or [])[:5]]
        model_kwargs["input"] = {"question": question[:700], "context_rules": cited}
        model_kwargs["output"] = {
            "draft": generation.answer[:1000],
            "final_answer": (final_answer or generation.answer)[:1000],
            "gate": audit_verdict or ("BLOCK" if blocked else "ALLOW"),
        }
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
        **model_kwargs,
    )
