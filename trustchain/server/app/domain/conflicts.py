"""Conflict detection: source authority, settlement lag, balance delta, distress.

Order and semantics are locked by design.md §1 (D2) and §0 (D9). Each check
may emit zero or more conflicts; ids are 1-based in detection order.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from app.domain.confidence import normalize_value
from app.domain.evidence import EvidenceGraph, parse_ist

PENALTY: dict[str, int] = {
    "CONFLICTING": 18,
    "PENDING_SETTLEMENT": 0,
    "MINOR_DRIFT": 5,
    "BALANCE_MISMATCH": 20,
    "DISTRESS_OVERRIDE": 25,
}

# Fields that describe the same real-world fact and therefore conflict with
# each other even though their column names differ.
CONFLICT_GROUPS: dict[str, tuple[str, ...]] = {
    "loan_recovery": ("payment_claim", "payment_status"),
    "insurance_claim": ("claim_amount_paise", "claimed_amount_paise"),
}
BALANCE_FIELDS: dict[str, tuple[str, ...]] = {
    "loan_recovery": ("outstanding_paise", "balance_paise"),
    "insurance_claim": ("claim_amount_paise", "assessed_amount_paise", "claimed_amount_paise"),
}
DISTRESS_KEYWORDS = ("hospital", "bereavement", "medical", "calamity", "marriage")


@dataclass(frozen=True)
class Conflict:
    id: str
    type: str
    flag: str
    nodes: list[str]
    tier_delta: int
    highest_tier: int
    severity: str
    resolution: str
    penalty: int


def _is_hard(flag: str, tier_delta: int, highest_tier: int) -> bool:
    """D2 predicate, verbatim (design.md §1.1)."""
    if flag in ("BALANCE_MISMATCH", "DISTRESS_OVERRIDE"):
        return True
    return flag == "CONFLICTING" and tier_delta == 0 and highest_tier <= 2


def _resolution(flag: str, severity: str) -> str:
    if flag == "BALANCE_MISMATCH":
        return "blocked_automated_demand"
    if flag == "DISTRESS_OVERRIDE":
        return "blocked_outreach"
    if flag == "PENDING_SETTLEMENT":
        return "soft_pause_4h"
    if severity == "hard":
        return "flagged_for_human"
    return "flagged_for_human"


def _make(
    conflict_id: str,
    type_: str,
    flag: str,
    nodes: list[str],
    tier_delta: int,
    highest_tier: int,
) -> Conflict:
    severity = "hard" if _is_hard(flag, tier_delta, highest_tier) else "soft"
    return Conflict(
        id=conflict_id,
        type=type_,
        flag=flag,
        nodes=nodes,
        tier_delta=tier_delta,
        highest_tier=highest_tier,
        severity=severity,
        resolution=_resolution(flag, severity),
        penalty=PENALTY[flag],
    )


def _pending_settlement(graph: EvidenceGraph, context_time) -> Conflict | None:
    """Check 2 — claim 'paid' after the last ledger sync, within 4 hours."""
    claims = [
        item
        for item in graph.by_field("payment_claim")
        if item.source in ("borrower_chat", "borrower_self_report")
        and str(item.value).strip().lower() in ("paid", "true", "yes")
    ]
    statuses = [
        item
        for item in graph.by_field("payment_status")
        if item.source in ("payment_gateway", "settlement_feed")
        and str(item.value).strip().lower() == "unpaid"
    ]
    if not claims or not statuses:
        return None

    claim = max(claims, key=lambda item: item.ts)
    status = max(statuses, key=lambda item: item.ts)
    if claim.ts > context_time or context_time - claim.ts > timedelta(hours=4):
        return None

    sync_raw = status.meta.get("ledger_sync_ts")
    if not sync_raw:
        return None
    if parse_ist(sync_raw) >= claim.ts:
        return None

    nodes = sorted([status.id, claim.id])
    tier_delta = abs(claim.trust_tier - status.trust_tier)
    return _make(
        "",
        "ledger_vs_borrower",
        "PENDING_SETTLEMENT",
        nodes,
        tier_delta,
        max(claim.trust_tier, status.trust_tier),
    )


def _source_authority(graph: EvidenceGraph, skip_groups: set[str]) -> list[Conflict]:
    """Check 1 — different sources disagree on the same semantic field."""
    conflicts: list[Conflict] = []
    for group, fields in CONFLICT_GROUPS.items():
        if group in skip_groups:
            continue
        items = [item for item in graph.items if item.field in fields]
        if len({item.source for item in items}) < 2:
            continue

        normalized = {
            round(value, 6)
            for value in (normalize_value(item.field, item.value) for item in items)
            if value is not None
        }
        if len(normalized) < 2:
            continue

        tiers = [item.trust_tier for item in items]
        tier_delta = max(tiers) - min(tiers)
        highest = max(tiers)
        if tier_delta == 0:
            type_ = "ledger_vs_ledger"
        elif highest >= 4 and min(tiers) <= 1:
            type_ = "ledger_vs_borrower"
        else:
            type_ = "ledger_vs_note"

        conflicts.append(
            _make(
                "",
                type_,
                "CONFLICTING",
                sorted(item.id for item in items),
                tier_delta,
                highest,
            )
        )
    return conflicts


def _balance_delta(graph: EvidenceGraph) -> Conflict | None:
    """Check 3 — authority amount vs claimed/assessed amount (D18 thresholds)."""
    fields = BALANCE_FIELDS[graph.config.name]
    items = [
        item
        for item in graph.items
        if item.field in fields and isinstance(item.value, int)
    ]
    if len({item.field for item in items}) < 2:
        return None

    values = [int(item.value) for item in items]
    high = max(values)
    low = min(values)
    diff = high - low
    if diff == 0:
        return None

    diff_pct = diff / max(high, 1) * 100
    minor = diff < 1_000 and diff_pct < 1.0
    flag = "MINOR_DRIFT" if minor else "BALANCE_MISMATCH"

    high_item = next(item for item in items if int(item.value) == high)
    low_item = next(item for item in items if int(item.value) == low)
    nodes = sorted({high_item.id, low_item.id})
    tiers = [high_item.trust_tier, low_item.trust_tier]
    return _make(
        "",
        "balance_delta",
        flag,
        nodes,
        max(tiers) - min(tiers),
        max(tiers),
    )


def _distress(graph: EvidenceGraph) -> Conflict | None:
    """Check 4 — a distress/fraud note blocks outreach while CRM is active."""
    flag_items = [
        item
        for item in graph.by_field(graph.config.distress_flag_field)
        if item.trust_tier in (3, 4) and item.value
    ]
    if not flag_items:
        return None

    if graph.config.name == "insurance_claim":
        statuses = [
            str(item.value).strip().upper()
            for item in graph.by_field("policy_status")
        ]
        if "ACTIVE" not in statuses:
            return None
    else:
        if graph.case.crm_status != "ACTIVE_FOLLOWUP":
            return None
        text = " ".join(str(item.value).lower() for item in flag_items)
        if not any(keyword in text for keyword in DISTRESS_KEYWORDS):
            return None

    item = flag_items[0]
    return _make(
        "",
        "consent_vs_distress",
        "DISTRESS_OVERRIDE",
        [item.id],
        0,
        item.trust_tier,
    )


def detect_conflicts(graph: EvidenceGraph, context_time) -> list[Conflict]:
    """Run checks 2, 1, 3, 4 and return conflicts with sequential ids.

    Check 2 runs first so a PENDING_SETTLEMENT pair is not also reported as
    CONFLICTING by Check 1 (phase-2 §2.3).
    """
    found: list[Conflict] = []

    pending = _pending_settlement(graph, context_time)
    if pending is not None:
        found.append(pending)

    skip = {graph.config.name} if pending is not None else set()
    # Only one semantic group exists per domain today, so a pending pair
    # suppresses exactly that domain's source-authority check.
    found.extend(_source_authority(graph, skip))

    balance = _balance_delta(graph)
    if balance is not None:
        found.append(balance)

    distress = _distress(graph)
    if distress is not None:
        found.append(distress)

    return [
        Conflict(
            id=f"cf_{index}",
            type=conflict.type,
            flag=conflict.flag,
            nodes=conflict.nodes,
            tier_delta=conflict.tier_delta,
            highest_tier=conflict.highest_tier,
            severity=conflict.severity,
            resolution=conflict.resolution,
            penalty=conflict.penalty,
        )
        for index, conflict in enumerate(found, start=1)
    ]
