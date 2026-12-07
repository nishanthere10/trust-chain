"""Full pipeline: deterministic stages 1–4 plus retrieval, draft and gate."""
from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from app.ai.ollama_client import (
    DraftOutput,
    DraftResponse,
    OllamaUnavailable,
    build_prompt,
    cloud_provider_name,
    draft_with_cloud,
    draft_with_ollama,
    is_cloud_configured,
    is_ollama_reachable,
)
from app.ai.rag import RetrievalIndex, RetrievalResult, build_query_text
from app.ai.templates import template_for
from app.domain.citation_gate import (
    NOT_RUN,
    REFUSED_POLICY_CONTEXT,
    REFUSED_WAIVER,
    GateResult,
    check_citation_gate,
)
from app.domain.pipeline import PipelineResult, run_deterministic_pipeline
from app.domain.semantic_verifier import split_claims, verify_claims_against_evidence

logger = logging.getLogger(__name__)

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
    provider: str
    prompt_tokens: int | None
    completion_tokens: int | None
    model: str
    spans: list[dict] = field(default_factory=list)
    claim_audit: dict | None = None


def _case_summary(det: PipelineResult) -> str:
    case = det.graph.case
    return (
        f"case={case.id} persona={case.persona} domain={case.domain} "
        f"missed_emis={case.missed_emis} dpd={case.dpd} "
        f"outstanding_paise={case.outstanding_paise} "
        f"risk={det.scorer.risk_band} route={det.confidence.route}"
    )


def _template_response(
    action: str,
    reason: str,
    *,
    provider: str = TEMPLATE_MODEL,
    prompt_tokens: int | None = 0,
    completion_tokens: int | None = 0,
) -> DraftResponse:
    return DraftResponse(
        draft=DraftOutput(
            message_text=template_for(action),
            cited_rule_ids=[],
            reasoning_summary=reason,
        ),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        model=TEMPLATE_MODEL,
        provider=provider,
    )


async def _default_draft(prompt: str, rules: list[dict]) -> DraftResponse:
    """Use the selected cloud provider, optional local Ollama, then a template.

    A configured provider failure does not silently switch providers. Blocking
    calls run in a worker thread so the FastAPI event loop stays free.
    """
    if is_cloud_configured():
        try:
            return await asyncio.to_thread(draft_with_cloud, prompt)
        except OllamaUnavailable:
            return _template_response(
                "whatsapp_message",
                "selected cloud provider failed; deterministic template used",
                provider=cloud_provider_name() or "unknown",
                prompt_tokens=None,
                completion_tokens=None,
            )
    if not is_ollama_reachable():
        return _template_response("whatsapp_message", "no LLM provider available; deterministic template used")
    try:
        return await asyncio.to_thread(draft_with_ollama, prompt)
    except OllamaUnavailable:
        return _template_response(
            "whatsapp_message",
            "local Ollama provider failed; deterministic template used",
            provider="ollama",
            prompt_tokens=None,
            completion_tokens=None,
        )


def _top_rules(index: RetrievalIndex, retrieval: RetrievalResult) -> list[dict]:
    by_id = {rule["rule_id"]: rule for rule in index.rules}
    return [by_id[rule_id] for rule_id in retrieval.reranked_top if rule_id in by_id]


def _claim_audit(index: RetrievalIndex, retrieval: RetrievalResult, text: str) -> dict | None:
    """Score the draft's claims against the top retrieved clauses (audit only).

    Embeddings are opt-in (``TRUSTCHAIN_CLAIM_EMBED=1``) so the default request
    path stays fast and deterministic; the scored mode is always reported.
    """
    try:
        by_id = getattr(index, "_text_by_id", {})
        texts = {
            rule_id: by_id[rule_id]
            for rule_id in retrieval.reranked_top[:8]
            if rule_id in by_id
        }
        embed = None
        embedder = getattr(index, "_embedder", None)
        if texts and embedder is not None and os.environ.get(
            "TRUSTCHAIN_CLAIM_EMBED", ""
        ).strip().lower() in {"1", "true", "yes"}:
            def embed(batch):
                return [[float(value) for value in vec] for vec in embedder.embed(list(batch))]

        return verify_claims_against_evidence(
            split_claims(text), texts, embed=embed
        ).to_dict()
    except Exception as exc:  # audit must never break a decision
        logger.warning("claim audit skipped: %s", exc)
        return None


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

    rag_ms = 0.0
    llm_ms = 0.0
    claim_ms = 0.0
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
        t_rag0 = time.perf_counter()
        query = build_query_text(det.graph, det.mask, det.scorer)
        retrieval = index.retrieve(query)
        rules = _top_rules(index, retrieval)
        prompt = build_prompt(_case_summary(det), rules)
        rag_ms = round((time.perf_counter() - t_rag0) * 1000, 3)

        t_llm0 = time.perf_counter()
        provider = draft_fn or _default_draft
        response = await provider(prompt, rules)
        llm_ms = round((time.perf_counter() - t_llm0) * 1000, 3)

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
        audited_text = response.draft.message_text
        if not gate.passed:
            if gate.result in (REFUSED_WAIVER, REFUSED_POLICY_CONTEXT):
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
                provider=response.provider,
            )
        if retrieval.reranked_top:
            t_claim0 = time.perf_counter()
            det.claim_audit = _claim_audit(index, retrieval, audited_text)
            claim_ms = round((time.perf_counter() - t_claim0) * 1000, 3)

    # Keep the signed route and the effective route identical.
    det.confidence.route = route

    conf_status = "ok" if det.confidence.band == "high" else "warn" if det.confidence.band == "medium" else "blocked"
    usage_summary = (
        f"{response.prompt_tokens}/{response.completion_tokens} tok"
        if response.prompt_tokens is not None and response.completion_tokens is not None
        else "usage not reported"
    )
    conflict_status = "blocked" if any(c.severity == "hard" for c in det.conflicts) else "warn" if det.conflicts else "ok"
    spans = [
        {
            "id": "evidence",
            "name": "Evidence Graph Load",
            "group": "deterministic",
            "duration_ms": det.stage_timings_ms.get("evidence", 0.0),
            "status": "ok",
            "summary": f"{len(det.graph.items)} items · {det.graph.config.name}",
        },
        {
            "id": "scorer",
            "name": "Rule Risk Scorer",
            "group": "deterministic",
            "duration_ms": det.stage_timings_ms.get("scorer", 0.0),
            "status": "ok",
            "summary": f"{det.scorer.risk_band} ({det.scorer.raw_score})",
        },
        {
            "id": "conflicts",
            "name": "4 Conflict Checks",
            "group": "deterministic",
            "duration_ms": det.stage_timings_ms.get("conflicts", 0.0),
            "status": conflict_status,
            "summary": ", ".join(c.flag for c in det.conflicts) or "0 conflicts",
        },
        {
            "id": "confidence",
            "name": "D19 Confidence + Beta",
            "group": "deterministic",
            "duration_ms": det.stage_timings_ms.get("confidence", 0.0),
            "status": conf_status,
            "summary": f"{det.confidence.final}% ({route})",
        },
        {
            "id": "mask",
            "name": "RBI Policy Mask",
            "group": "policy",
            "duration_ms": det.stage_timings_ms.get("mask", 0.0),
            "status": "blocked" if det.mask.blocked else "ok",
            "summary": ", ".join(det.mask.rule_ids) or "compliant",
        },
        {
            "id": "rag",
            "name": "2-Stage Hybrid RAG",
            "group": "ai",
            "duration_ms": rag_ms,
            "status": "skipped" if det.mask.blocked else "ok",
            "summary": retrieval.mode,
        },
        {
            "id": "llm",
            "name": "LLM Draft Generation",
            "group": "ai",
            "duration_ms": llm_ms,
            "status": "skipped" if response.provider == TEMPLATE_MODEL else "warn" if response.model == TEMPLATE_MODEL else "ok",
            "summary": f"{response.provider}/{response.model} ({usage_summary})",
            "provider": response.provider,
            "model": response.model,
            "input_tokens": response.prompt_tokens,
            "output_tokens": response.completion_tokens,
        },
        {
            "id": "gate",
            "name": "Citation & Waiver Gate",
            "group": "policy",
            "duration_ms": round(gate.gate_ms + claim_ms, 3),
            "status": "skipped" if gate.result == NOT_RUN else "ok" if gate.passed else "blocked",
            "summary": (
                gate.result
                if det.claim_audit is None
                else (
                    f"{gate.result} · {len(det.claim_audit.get('claims') or [])} claims · "
                    f"min grounding {det.claim_audit.get('min_grounding_score')} "
                    f"({det.claim_audit.get('mode')})"
                )
            ),
        },
    ]

    e2e_ms = (time.perf_counter() - started) * 1000
    return FullPipelineResult(
        det=det,
        retrieval=retrieval,
        draft=response.draft,
        gate=gate,
        final_action=final_action,
        route=route,
        e2e_ms=e2e_ms,
        provider=response.provider,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        model=response.model,
        spans=spans,
        claim_audit=det.claim_audit,
    )
