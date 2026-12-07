"""F8 error attribution: conflict -> stale -> 1-pass scorer ablation."""
from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import datetime

from app.domain.confidence import DEFAULT_TTL_HOURS, TTL_HOURS
from app.domain.evidence import IST, load_evidence_graph, parse_ist
from app.domain.scorer import score_case


def _conflict_blame(payload: dict) -> tuple[str, str] | None:
    evidence_by_id = {
        item["id"]: item for item in payload.get("evidence", []) if "id" in item
    }
    candidates: list[tuple[int, str]] = []
    for conflict in payload.get("conflicts", []):
        for node_id in conflict.get("nodes", []):
            item = evidence_by_id.get(node_id)
            if not item:
                continue
            tier = int(item.get("trust_tier", 1))
            if tier >= 3 and not item.get("is_verified", False):
                candidates.append((-tier, node_id))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1], "conflict"


def _stale_blame(payload: dict, ref_time: datetime) -> tuple[str, str] | None:
    stalest: tuple[float, str] | None = None
    for item in payload.get("evidence", []):
        ts_raw = item.get("ts")
        if not ts_raw:
            continue
        age_hours = (ref_time - parse_ist(ts_raw)).total_seconds() / 3600.0
        ttl = TTL_HOURS.get(item.get("field", ""), DEFAULT_TTL_HOURS)
        if age_hours > ttl:
            ratio = age_hours / ttl
            node_id = item["id"]
            if (
                stalest is None
                or ratio > stalest[0]
                or (ratio == stalest[0] and node_id < stalest[1])
            ):
                stalest = (ratio, node_id)
    if stalest is None:
        return None
    return stalest[1], "stale"


def _ablation_blame(
    conn: sqlite3.Connection,
    case_id: str,
    ref_time: datetime,
    success: int,
) -> tuple[str, str]:
    graph = load_evidence_graph(case_id, conn, ref_time)
    base = score_case(graph).raw_score
    case = graph.case

    if graph.config.name == "insurance_claim":
        fields = (
            "claim_amount_paise",
            "assessed_amount_paise",
            "claimed_amount_paise",
            "fraud_suspected",
        )
        deltas = []
        for field in fields:
            remaining_items = [item for item in graph.items if item.field != field]
            alt_score = score_case(replace(graph, items=remaining_items)).raw_score
            diff = alt_score - base
            directional = diff if success == 0 else -diff
            deltas.append((directional, field))

        # Field order above is the stable tie-break when counterfactuals tie.
        best = max(deltas, key=lambda row: row[0])
        return f"scorer:{best[1]}", "ablation"

    # 1-pass counterfactual ablation over loan scorer inputs.
    variants = [
        ("prior_partial_payments", replace(case, prior_partial_payments=0)),
        ("missed_emis", replace(case, missed_emis=0)),
        ("dpd", replace(case, dpd=0)),
        ("outstanding_paise", replace(case, outstanding_paise=0)),
    ]

    deltas: list[tuple[float, str]] = []
    for name, alt_case in variants:
        alt_graph = replace(graph, case=alt_case)
        alt_score = score_case(alt_graph).raw_score
        diff = alt_score - base
        # For a missed payment (success == 0), risk was underestimated, so a
        # counterfactual that increases risk (diff > 0) gets priority.
        directional = diff if success == 0 else -diff
        deltas.append((directional, name))

    # Also test contact_fatigue contribution by dropping contact_event items.
    no_contacts = [i for i in graph.items if i.field != "contact_event"]
    if len(no_contacts) != len(graph.items):
        alt_score = score_case(replace(graph, items=no_contacts)).raw_score
        diff = alt_score - base
        directional = diff if success == 0 else -diff
        deltas.append((directional, "contact_fatigue"))

    # max() keeps the first candidate on an exact tie; the list above defines priority.
    best = max(deltas, key=lambda row: row[0])
    return f"scorer:{best[1]}", "ablation"


def attribute_miss(
    conn: sqlite3.Connection,
    case_id: str,
    payload: dict,
    success: int,
    reference_time: datetime | None = None,
) -> tuple[str | None, str | None]:
    """Return ``(attributed_node, reason)`` when a forecast misses, else ``(None, None)``."""
    if success == 1:
        return None, None

    conflict_hit = _conflict_blame(payload)
    if conflict_hit is not None:
        return conflict_hit

    ref_time = reference_time or datetime.now(IST)
    stale_hit = _stale_blame(payload, ref_time)
    if stale_hit is not None:
        return stale_hit

    return _ablation_blame(conn, case_id, ref_time, success)
