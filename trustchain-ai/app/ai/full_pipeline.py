"""Full pipeline: deterministic stages 1–4 plus retrieval, draft and gate."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Awaitable, Callable

from app.ai.ollama_client import (
    DraftOutput,
    DraftResponse,
    OllamaUnavailable,
    build_prompt,
    draft_with_ollama,
    is_ollama_reachable,
)
from app.ai.rag import RetrievalIndex, RetrievalResult, build_query_text
from app.ai.templates import template_for
from app.domain.citation_gate import (
    NOT_RUN,
    REFUSED_WAIVER,
    GateResult,
    check_citation_gate,
)
from app.domain.pipeline import PipelineResult, run_deterministic_pipeline

TEMPLATE_MODEL = "deterministic_template"

DraftFn = Callable[[str, list[dict]], Awaitable[DraftResponse]]


@dataclass
class FullPipelineResult:
    det: PipelineResult
    retrieval: RetrievalResult
    draft: DraftOutput
    gate: GateResult
    final_action: str
    route: str
    e2e_ms: float
    prompt_tokens: int
    completion_tokens: int
    model: str


def _case_summary(det: PipelineResult) -> str:
    case = det.graph.case
    return (
        f"case={case.id} persona={case.persona} domain={case.domain} "
        f"missed_emis={case.missed_emis} dpd={case.dpd} "
        f"outstanding_paise={case.outstanding_paise} "
        f"risk={det.scorer.risk_band} route={det.confidence.route}"
    )


def _template_response(action: str, reason: str) -> DraftResponse:
    return DraftResponse(
        draft=DraftOutput(
            message_text=template_for(action),
            cited_rule_ids=[],
            reasoning_summary=reason,
        ),
        prompt_tokens=0,
        completion_tokens=0,
        model=TEMPLATE_MODEL,
    )


async def _default_draft(prompt: str, rules: list[dict]) -> DraftResponse:
    """Ollama when reachable, deterministic template otherwise."""
    if not is_ollama_reachable():
        return _template_response("whatsapp_message", "ollama unavailable; template used")
    try:
        return draft_with_ollama(prompt)
    except OllamaUnavailable as exc:
        return _template_response(
            "whatsapp_message", f"ollama failed ({exc}); template used"
        )


def _top_rules(index: RetrievalIndex, retrieval: RetrievalResult) -> list[dict]:
    by_id = {rule["rule_id"]: rule for rule in index.rules}
    return [by_id[rule_id] for rule_id in retrieval.reranked_top if rule_id in by_id]


async def run_full_pipeline(
    case_id: str,
    proposed_action: str,
    context_time_iso: str,
    conn,
    index: RetrievalIndex,
    draft_fn: DraftFn | None = None,
) -> FullPipelineResult:
    started = time.perf_counter()

    det = run_deterministic_pipeline(
        case_id, proposed_action, context_time_iso, conn
    )

    if det.mask.blocked:
        # Stage 5 is skipped entirely when the mask blocks the action.
        response = _template_response(
            det.final_action, "policy mask blocked; template used"
        )
        retrieval = RetrievalResult(mode=NOT_RUN)
        gate = GateResult(passed=True, result=NOT_RUN, refusal_rule_ids=[], gate_ms=0.0)
        final_action = det.final_action
        route = det.confidence.route
    else:
        query = build_query_text(det.graph, det.mask, det.scorer)
        retrieval = index.retrieve(query)
        rules = _top_rules(index, retrieval)
        prompt = build_prompt(_case_summary(det), rules)

        provider = draft_fn or _default_draft
        response = await provider(prompt, rules)

        if response.model == TEMPLATE_MODEL:
            gate = GateResult(
                passed=True, result=NOT_RUN, refusal_rule_ids=[], gate_ms=0.0
            )
        else:
            gate = check_citation_gate(
                response.draft, retrieval, det.graph, proposed_action, det.final_action
            )

        final_action = det.final_action
        route = det.confidence.route
        if not gate.passed:
            if gate.result == REFUSED_WAIVER:
                final_action = "human_review"
                route = "escalate_human"
                det.final_action = "human_review"
            response = DraftResponse(
                draft=DraftOutput(
                    message_text=template_for(final_action),
                    cited_rule_ids=[],
                    reasoning_summary=f"citation gate: {gate.result}",
                ),
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                model=response.model,
            )

    # Keep the signed route and the effective route identical.
    det.confidence.route = route

    e2e_ms = (time.perf_counter() - started) * 1000
    return FullPipelineResult(
        det=det,
        retrieval=retrieval,
        draft=response.draft,
        gate=gate,
        final_action=final_action,
        route=route,
        e2e_ms=e2e_ms,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        model=response.model,
    )
