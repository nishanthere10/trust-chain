"""Pipeline stages 1–4 wired together, with mask-aware route override."""
from __future__ import annotations

import time
from dataclasses import dataclass

from app.domain.confidence import ConfidenceResult, calculate_confidence
from app.domain.conflicts import Conflict, detect_conflicts
from app.domain.evidence import EvidenceGraph, load_evidence_graph, parse_ist
from app.domain.mask import MaskResult, apply_mask
from app.domain.scorer import ScorerResult, score_case


@dataclass
class PipelineResult:
    graph: EvidenceGraph
    proposed_action: str
    scorer: ScorerResult
    conflicts: list[Conflict]
    confidence: ConfidenceResult
    mask: MaskResult
    final_action: str
    e2e_ms: float


def run_deterministic_pipeline(
    case_id: str,
    proposed_action: str,
    context_time_iso: str,
    conn,
) -> PipelineResult:
    """Run evidence → scorer → conflicts → mask → confidence for one decision."""
    started = time.perf_counter()

    context_time = parse_ist(context_time_iso)
    graph = load_evidence_graph(case_id, conn, context_time)
    scorer = score_case(graph)
    conflicts = detect_conflicts(graph, context_time)
    mask = apply_mask(graph.case, proposed_action, context_time, graph)
    confidence = calculate_confidence(graph, conflicts, conn, mask)

    # A blocked mask can never leave the route at act (api-design §1).
    if mask.blocked and confidence.route == "act":
        confidence.route = (
            "verify_and_nudge"
            if confidence.band in ("medium", "high")
            else "escalate_human"
        )

    if confidence.route == "escalate_human":
        final_action = "no_action" if mask.final_action == "no_action" else "human_review"
    else:
        final_action = mask.final_action

    e2e_ms = (time.perf_counter() - started) * 1000
    return PipelineResult(
        graph=graph,
        proposed_action=proposed_action,
        scorer=scorer,
        conflicts=conflicts,
        confidence=confidence,
        mask=mask,
        final_action=final_action,
        e2e_ms=e2e_ms,
    )
