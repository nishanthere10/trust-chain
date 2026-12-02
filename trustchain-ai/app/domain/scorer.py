"""Deterministic risk scorer. Pure function of the evidence graph.

Rule table is fixed by phase-2 §2.2 and design.md §0 (insurance mapping).
"""
from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence import EvidenceGraph

HIGH_EXPOSURE_PAISE = 5_000_000


@dataclass(frozen=True)
class ScorerResult:
    risk_band: str
    reason_codes: list[str]
    raw_score: int


def _band(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def _score_insurance(graph: EvidenceGraph) -> tuple[int, list[str]]:
    score = 0
    codes: list[str] = []

    claim = graph.amount_paise()
    assessed_values = [
        item.value for item in graph.by_field("assessed_amount_paise")
        if isinstance(item.value, int)
    ]
    claimed_values = [
        item.value for item in graph.by_field("claimed_amount_paise")
        if isinstance(item.value, int)
    ]
    assessed = max(assessed_values) if assessed_values else 0
    claimed = max(claimed_values) if claimed_values else claim

    if assessed < claimed:
        score += 25
        codes.append("claim_amount_mismatch")

    if any(bool(item.value) for item in graph.by_field("fraud_suspected")):
        score += 30
        codes.append("fraud_flag")

    if claim >= HIGH_EXPOSURE_PAISE:
        score += 15
        codes.append("high_value_claim")

    return score, codes


def _score_loan(graph: EvidenceGraph) -> tuple[int, list[str]]:
    case = graph.case
    score = 0
    codes: list[str] = []

    if case.missed_emis >= 3:
        score += 30
        codes.append("3_missed_emis")
    elif case.missed_emis == 2:
        score += 20
        codes.append("2_missed_emis")
    elif case.missed_emis == 1:
        score += 10
        codes.append("1_missed_emis")

    if case.dpd > 60:
        score += 25
        codes.append("high_dpd")
    elif 30 < case.dpd <= 60:
        score += 15
        codes.append("medium_dpd")

    if case.outstanding_paise > HIGH_EXPOSURE_PAISE:
        score += 15
        codes.append("high_exposure")

    if case.prior_partial_payments >= 2:
        score -= 10
        codes.append("prior_partial_pay")

    if graph.contact_events_last_7d() >= 3:
        score += 10
        codes.append("contact_fatigue")

    return score, codes


def score_case(graph: EvidenceGraph) -> ScorerResult:
    """Apply the locked rule table, clamp to 0..100, and band the result."""
    if graph.config.name == "insurance_claim":
        raw, codes = _score_insurance(graph)
    else:
        raw, codes = _score_loan(graph)

    raw = max(0, min(100, raw))
    return ScorerResult(risk_band=_band(raw), reason_codes=codes, raw_score=raw)
