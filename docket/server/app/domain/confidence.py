"""D19 confidence: completeness, agreement, freshness, penalty, prior, posterior.

Formulas follow requirements/design.md §3 to the letter. The posterior and
source reliability use only verified signed outcome events; legacy mutable
bucket rows are not trusted as decision inputs.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from app.domain.evidence import EvidenceGraph
from app.domain.calibration_ml import apply_platt, detect_drift, fit_platt_calibrator
from app.domain.outcome_ledger import OutcomeLedgerInvalid, verified_outcome_payloads

TTL_HOURS: dict[str, float] = {
    "balance_paise": 24,
    "outstanding_paise": 24,
    "payment_status": 24,
    "after_hours_consent": 720,
    "contact_event": 168,
}
DEFAULT_TTL_HOURS = 72.0
MAX_SPREAD = 0.5
ALPHA0 = 2.0
BETA0 = 2.0

PAID_TOKENS = {"paid", "true", "yes", "settled", "received"}
GRANTED_TOKENS = {"granted", "true", "yes", "1"}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def normalize_value(field_name: str, value: object) -> float | None:
    """Normalize a field to [0, 1] using the D19 §3.2 table."""
    if value is None:
        return None

    if field_name == "missed_emis":
        return _clamp(float(value) / 6)
    if field_name == "dpd":
        return _clamp(float(value) / 180)
    if field_name in (
        "outstanding_paise",
        "balance_paise",
        "claim_amount_paise",
        "assessed_amount_paise",
        "claimed_amount_paise",
    ):
        return _clamp(float(value) / 10_000_000)
    if field_name == "payment_status":
        token = str(value).strip().lower()
        if token == "paid":
            return 1.0
        if token == "pending":
            return 0.5
        return 0.0
    if field_name == "payment_claim":
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        return 1.0 if str(value).strip().lower() in PAID_TOKENS else 0.0
    if field_name == "after_hours_consent":
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        return 1.0 if str(value).strip().lower() in GRANTED_TOKENS else 0.0
    if field_name in ("distress_note", "fraud_suspected"):
        return 1.0 if value else 0.0

    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return _clamp(float(value) / 100)
    return None


def completeness(graph: EvidenceGraph) -> tuple[float, list[str]]:
    """present / required, where a null value counts as absent."""
    required = graph.config.required_fields
    missing: list[str] = []
    present = 0
    for field_name in required:
        if any(
            item.field == field_name and item.value is not None
            for item in graph.items
        ):
            present += 1
        else:
            missing.append(field_name)
    return present / len(required), missing


def _weighted_median(pairs: list[tuple[float, float]]) -> float:
    ordered = sorted(pairs, key=lambda pair: pair[0])
    total = sum(weight for _, weight in ordered)
    if total <= 0:
        return ordered[len(ordered) // 2][0]
    halfway = total / 2
    cumulative = 0.0
    for value, weight in ordered:
        cumulative += weight
        if cumulative >= halfway:
            return value
    return ordered[-1][0]


def source_reliability_weights(conn: sqlite3.Connection) -> dict[str, float]:
    """Compute bounded source weights from verified, signed outcome events."""
    status, events = verified_outcome_payloads(conn)
    if not status.verified:
        raise OutcomeLedgerInvalid(status.reason)
    return _source_weights_from_events(events)


def _source_weights_from_events(events) -> dict[str, float]:
    misses: dict[str, int] = {}
    for event in events:
        source = event.get("attributed_source")
        if not event.get("success") and source:
            misses[source] = misses.get(source, 0) + 1
    return {
        source: max(0.5, round(1.0 - 0.1 * count, 2))
        for source, count in misses.items()
    }


def agreement(
    graph: EvidenceGraph, source_weights: dict[str, float] | None = None
) -> float:
    """Tier-weighted agreement across fields with two or more nodes."""
    by_field: dict[str, list[tuple[float, float]]] = {}
    for item in graph.items:
        normalized = normalize_value(item.field, item.value)
        if normalized is None:
            continue
        multiplier = source_weights.get(item.source, 1.0) if source_weights else 1.0
        weight = (1.0 / item.trust_tier) * multiplier
        by_field.setdefault(item.field, []).append((normalized, weight))

    field_scores: list[float] = []
    for pairs in by_field.values():
        if len(pairs) < 2:
            continue
        median = _weighted_median(pairs)
        total_weight = sum(weight for _, weight in pairs)
        spread = sum(weight * abs(value - median) for value, weight in pairs) / total_weight
        field_scores.append(_clamp(1.0 - spread / MAX_SPREAD))

    if not field_scores:
        return 1.0
    return sum(field_scores) / len(field_scores)


def freshness(graph: EvidenceGraph, context_time) -> float:
    """Mean per-node freshness: max(0, 1 - age_hours / ttl_hours)."""
    if not graph.items:
        return 0.0
    scores: list[float] = []
    for item in graph.items:
        ttl = TTL_HOURS.get(item.field, DEFAULT_TTL_HOURS)
        age_hours = (context_time - item.ts).total_seconds() / 3600.0
        scores.append(_clamp(1.0 - age_hours / ttl))
    return sum(scores) / len(scores)


def disagreement_penalty(conflicts, graph: EvidenceGraph) -> tuple[int, bool]:
    """Sum of D16 conflict penalties plus the +20 strong-signal rule."""
    total = sum(conflict.penalty for conflict in conflicts)

    by_field: dict[str, list[float]] = {}
    for item in graph.items:
        normalized = normalize_value(item.field, item.value)
        if normalized is None:
            continue
        signal = normalized * (1.0 / item.trust_tier)
        by_field.setdefault(item.field, []).append(signal)

    strong_signal = any(
        len(signals) >= 2 and max(signals) >= 0.85 and min(signals) <= 0.15
        for signals in by_field.values()
    )
    if strong_signal:
        total += 20
    return total, strong_signal


def _posterior(conn: sqlite3.Connection, persona: str, action: str) -> int:
    status, events = verified_outcome_payloads(conn)
    if not status.verified:
        raise OutcomeLedgerInvalid(status.reason)
    return _posterior_from_events(events, persona, action)


def _posterior_from_events(events, persona: str, action: str) -> int:
    successes = sum(
        int(event["success"])
        for event in events
        if event.get("persona") == persona and event.get("action") == action
    )
    failures = sum(
        1 - int(event["success"])
        for event in events
        if event.get("persona") == persona and event.get("action") == action
    )
    alpha = ALPHA0 + successes
    beta = BETA0 + failures
    return round(100 * alpha / (alpha + beta))


def final_confidence(prior: int, posterior: int) -> int:
    """The locked blend: ``round(0.60 * prior + 0.40 * posterior)``."""
    return round(0.60 * prior + 0.40 * posterior)


@dataclass
class ConfidenceResult:
    prior: int
    posterior: int
    final: int
    band: str
    missing_fields: list[str] = field(default_factory=list)
    route: str = "escalate_human"
    disagreement_penalty: int = 0
    strong_signal: bool = False
    calibrated_final: int | None = None
    drift_guard_active: bool = False
    drift_status: str = "insufficient_data"
    recommended_act_threshold: int = 75


def _band(final: int) -> str:
    if final >= 75:
        return "high"
    if final >= 50:
        return "medium"
    return "low"


def _route(final: int, conflicts, strong_signal: bool) -> str:
    if strong_signal:
        return "escalate_human"

    hard = any(conflict.severity == "hard" for conflict in conflicts)
    soft = any(conflict.severity == "soft" for conflict in conflicts)

    if hard:
        return "escalate_human"
    if soft:
        return "verify_and_nudge" if final >= 50 else "escalate_human"
    if final >= 75:
        return "act"
    if final >= 50:
        return "verify_and_nudge"
    return "escalate_human"


def calculate_confidence(graph, conflicts, conn, proposed_action_mask_result) -> ConfidenceResult:
    """Compute prior, posterior and final confidence plus the D2-aware route."""
    completeness_score, missing = completeness(graph)
    status, events = verified_outcome_payloads(conn)
    if not status.verified:
        raise OutcomeLedgerInvalid(status.reason)
    source_weights = _source_weights_from_events(events)
    agreement_score = agreement(graph, source_weights)
    freshness_score = freshness(graph, graph.context_time)
    penalty, strong_signal = disagreement_penalty(conflicts, graph)

    prior = round(
        100
        * (
            0.35 * completeness_score
            + 0.40 * agreement_score
            + 0.25 * freshness_score
        )
        - penalty
    )
    prior = max(0, min(100, prior))

    posterior = _posterior_from_events(
        events,
        graph.case.persona,
        proposed_action_mask_result.final_action,
    )
    final = final_confidence(prior, posterior)
    band = _band(final)

    platt = fit_platt_calibrator(
        [float(event["predicted_p"]) for event in events],
        [int(event["success"]) for event in events],
    )
    drift = detect_drift(
        [
            {"predicted_p": float(event["predicted_p"]), "success": int(event["success"])}
            for event in events
        ]
    )

    return ConfidenceResult(
        prior=prior,
        posterior=posterior,
        final=final,
        band=band,
        missing_fields=missing,
        route=_route(final, conflicts, strong_signal),
        disagreement_penalty=penalty,
        strong_signal=strong_signal,
        calibrated_final=(
            round(100 * apply_platt(platt, final / 100))
            if platt.status == "ok"
            else None
        ),
        drift_guard_active=drift.status in {"warning", "drift_detected"},
        drift_status=drift.status,
        recommended_act_threshold=drift.recommended_act_threshold,
    )
