"""Given/when/then tests for the deterministic core, run against seed fixtures."""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.db import get_conn
from app.domain.confidence import calculate_confidence, completeness
from app.domain.conflicts import detect_conflicts
from app.domain.evidence import (
    DOMAINS,
    IST,
    Case,
    EvidenceGraph,
    EvidenceItem,
    load_evidence_graph,
    parse_ist,
)
from app.domain.mask import apply_mask
from app.domain.pipeline import run_deterministic_pipeline
from app.domain.scorer import score_case

AT_21 = "2026-12-02T21:00:00+05:30"
AT_10 = "2026-12-02T10:00:00+05:30"
AT_11 = "2026-12-02T11:00:00+05:30"


def _graph(conn, case_id: str, context: str = AT_21) -> EvidenceGraph:
    return load_evidence_graph(case_id, conn, parse_ist(context))


def _case(**overrides) -> Case:
    base = dict(
        id="C-TEST",
        borrower_id="B-TEST",
        display_name="Test Borrower",
        persona="salaried",
        domain="loan_recovery",
        missed_emis=0,
        dpd=0,
        outstanding_paise=1_000_000,
        prior_partial_payments=0,
        dnd=False,
        grievance_status="none",
        crm_status="ACTIVE_FOLLOWUP",
        last_contact_at=None,
        first_visit_notice_at=None,
    )
    base.update(overrides)
    return Case(**base)


def _item(
    item_id: str,
    field_name: str,
    value,
    source: str,
    tier: int,
    ts: str,
    meta: dict | None = None,
) -> EvidenceItem:
    return EvidenceItem(
        id=item_id,
        field=field_name,
        value=value,
        source=source,
        trust_tier=tier,
        ts=parse_ist(ts),
        is_verified=tier <= 2,
        meta=meta or {},
    )


def _manual_graph(items, case=None, domain="loan_recovery", context=AT_21) -> EvidenceGraph:
    return EvidenceGraph(
        case=case or _case(domain=domain),
        items=list(items),
        consent=[],
        config=DOMAINS[domain],
        context_time=parse_ist(context),
    )


# ------------------------------------------------------------------ parsing
def test_parse_ist_rejects_naive() -> None:
    with pytest.raises(ValueError):
        parse_ist("2026-12-02T10:00:00")


def test_parse_ist_converts_utc() -> None:
    parsed = parse_ist("2026-12-02T15:30:00Z")
    assert parsed.hour == 21
    assert parsed.minute == 0
    assert parsed.utcoffset() == timedelta(hours=5, minutes=30)


# ------------------------------------------------------------------- scorer
def test_scorer_meera_reasons(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        result = score_case(_graph(conn, "C-0003"))
    finally:
        conn.close()

    assert "2_missed_emis" in result.reason_codes
    assert "high_dpd" in result.reason_codes
    assert result.risk_band == "medium"


def test_scorer_partial_pay_relief() -> None:
    graph = _manual_graph([], case=_case(prior_partial_payments=2))
    result = score_case(graph)
    assert "prior_partial_pay" in result.reason_codes
    assert result.raw_score == 0


# ---------------------------------------------------------------- conflicts
def test_conflict_ledger_vs_note_soft(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        conflicts = detect_conflicts(_graph(conn, "C-0002"), parse_ist(AT_21))
    finally:
        conn.close()

    assert len(conflicts) == 1
    conflict = conflicts[0]
    assert conflict.flag == "CONFLICTING"
    assert conflict.severity == "soft"
    assert conflict.tier_delta == 3
    assert conflict.penalty == 18


def test_conflict_minor_drift_only(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        conflicts = detect_conflicts(_graph(conn, "C-0006", AT_11), parse_ist(AT_11))
    finally:
        conn.close()

    assert len(conflicts) == 1
    assert conflicts[0].flag == "MINOR_DRIFT"
    assert conflicts[0].severity == "soft"
    assert conflicts[0].penalty == 5
    assert all(c.flag != "BALANCE_MISMATCH" for c in conflicts)


def test_conflict_balance_mismatch_hard(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        conflicts = detect_conflicts(_graph(conn, "C-0004", AT_10), parse_ist(AT_10))
    finally:
        conn.close()

    assert len(conflicts) == 1
    assert conflicts[0].flag == "BALANCE_MISMATCH"
    assert conflicts[0].severity == "hard"
    assert conflicts[0].penalty == 20


def test_conflict_pending_settlement(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        conflicts = detect_conflicts(_graph(conn, "C-0007"), parse_ist(AT_21))
    finally:
        conn.close()

    assert len(conflicts) == 1
    conflict = conflicts[0]
    assert conflict.flag == "PENDING_SETTLEMENT"
    assert conflict.severity == "soft"
    assert conflict.penalty == 0
    assert conflict.resolution == "soft_pause_4h"


def test_conflict_distress_override(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        conflicts = detect_conflicts(
            _graph(conn, "C-0008", "2026-12-02T17:00:00+05:30"),
            parse_ist("2026-12-02T17:00:00+05:30"),
        )
    finally:
        conn.close()

    assert len(conflicts) == 1
    assert conflicts[0].flag == "DISTRESS_OVERRIDE"
    assert conflicts[0].severity == "hard"
    assert conflicts[0].penalty == 25


def test_d2_same_tier_conflicting_hard() -> None:
    items = [
        _item("EV-A", "payment_status", "paid", "core_ledger", 1, AT_21),
        _item("EV-B", "payment_status", "unpaid", "payment_gateway", 1, AT_21),
    ]
    conflicts = detect_conflicts(_manual_graph(items), parse_ist(AT_21))

    assert len(conflicts) == 1
    assert conflicts[0].flag == "CONFLICTING"
    assert conflicts[0].tier_delta == 0
    assert conflicts[0].highest_tier == 1
    assert conflicts[0].severity == "hard"


# --------------------------------------------------------------- confidence
def test_confidence_meera_62(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0003")
        conflicts = detect_conflicts(graph, graph.context_time)
        mask = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
        result = calculate_confidence(graph, conflicts, conn, mask)
    finally:
        conn.close()

    assert 55 <= result.final <= 69, result
    assert result.final == 62
    assert result.band == "medium"
    assert result.route == "verify_and_nudge"
    assert "after_hours_consent" in result.missing_fields


def test_confidence_missing_fields(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0002")
        fraction, missing = completeness(graph)
    finally:
        conn.close()

    assert "after_hours_consent" in missing
    assert "missed_emis" in missing
    assert fraction == pytest.approx(2 / 7)


def test_confidence_posterior_default_50(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0003")
        conflicts = detect_conflicts(graph, graph.context_time)
        mask = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
        result = calculate_confidence(graph, conflicts, conn, mask)
    finally:
        conn.close()

    assert result.posterior == 50


def test_confidence_any_conflict_never_act(seeded_db) -> None:
    cases = {
        "C-0002": AT_21,
        "C-0003": AT_21,
        "C-0004": AT_10,
        "C-0006": AT_11,
        "C-0007": AT_21,
        "C-0008": "2026-12-02T17:00:00+05:30",
    }
    conn = get_conn(seeded_db)
    try:
        for case_id, context in cases.items():
            graph = _graph(conn, case_id, context)
            conflicts = detect_conflicts(graph, graph.context_time)
            mask = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
            result = calculate_confidence(graph, conflicts, conn, mask)
            assert conflicts, case_id
            assert result.route != "act", case_id
    finally:
        conn.close()


def test_confidence_strong_signal_escalates(seeded_db) -> None:
    items = [
        _item("EV-HIGH", "outstanding_paise", 9_000_000, "core_ledger", 1, AT_21),
        _item("EV-LOW", "outstanding_paise", 1_000_000, "borrower_self_report", 4, AT_21),
    ]
    graph = _manual_graph(items)
    conflicts = detect_conflicts(graph, graph.context_time)

    conn = get_conn(seeded_db)
    try:
        mask = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
        result = calculate_confidence(graph, conflicts, conn, mask)
    finally:
        conn.close()

    assert result.strong_signal is True
    assert result.disagreement_penalty >= 20
    assert result.route == "escalate_human"


# --------------------------------------------------------------------- mask
def test_mask_2100_block(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0003")
        result = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
    finally:
        conn.close()

    assert result.blocked is True
    assert result.final_action == "whatsapp_message"
    assert result.scheduled_for == "2026-12-03T09:00:00+05:30"
    assert "RBI/2026-27/223:454Y(4)" in result.rule_ids


def test_mask_after_hours_consent_bypass(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0009")
        result = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
    finally:
        conn.close()

    assert result.blocked is False
    assert result.final_action == "outbound_call"


def test_mask_dnd() -> None:
    graph = _manual_graph([], case=_case(dnd=True), context=AT_10)

    result = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
    assert result.blocked is True
    assert result.final_action == "no_action"
    assert "INTERNAL/CONTACT_PREFERENCE_DND" in result.rule_ids


def test_mask_weekly_cap(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001", AT_10)
    finally:
        conn.close()
    graph.items.extend(
        _item(f"EV-CONTACT-{index}", "contact_event", "call", "agent_crm_note", 3, ts)
        for index, ts in enumerate(
            ["2026-12-02T09:00:00+05:30", "2026-12-02T09:10:00+05:30", "2026-12-02T09:20:00+05:30"]
        )
    )

    result = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
    assert result.blocked is True
    assert result.final_action == "no_action"
    assert "INTERNAL/WEEKLY_CONTACT_CAP" in result.rule_ids


def test_mask_visit_notice(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001", AT_10)
    finally:
        conn.close()

    result = apply_mask(graph.case, "in_person_visit", graph.context_time, graph)
    assert result.blocked is True
    assert result.final_action == "whatsapp_message"
    assert "RBI/2026-27/223:454L" in result.rule_ids


def test_mask_grievance(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001", AT_10)
    finally:
        conn.close()
    graph.case.grievance_status = "active"

    result = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
    assert result.blocked is True
    assert result.final_action == "no_action"
    assert "INTERNAL/ACTIVE_GRIEVANCE_FREEZE" in result.rule_ids


def test_mask_insurance_noop(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0004", AT_10)
        result = apply_mask(graph.case, "demand_notice", graph.context_time, graph)
    finally:
        conn.close()

    assert result.blocked is False
    assert result.final_action == "demand_notice"
    assert result.rule_ids == []


# ----------------------------------------------------------------- pipeline
def test_pipeline_meera_e2e_under_200ms(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        result = run_deterministic_pipeline("C-0003", "outbound_call", AT_21, conn)
    finally:
        conn.close()

    assert result.e2e_ms < 200
    assert result.mask.blocked is True
    assert result.confidence.final == 62
    assert result.confidence.route == "verify_and_nudge"
    assert result.final_action == "whatsapp_message"


def test_pipeline_is_deterministic(seeded_db) -> None:
    runs = []
    conn = get_conn(seeded_db)
    try:
        for _ in range(3):
            result = run_deterministic_pipeline("C-0002", "outbound_call", AT_21, conn)
            runs.append(
                (
                    result.confidence.prior,
                    result.confidence.final,
                    result.confidence.route,
                    [(c.flag, c.severity) for c in result.conflicts],
                )
            )
    finally:
        conn.close()

    assert runs[0] == runs[1] == runs[2]


# ----------------------------------------------------------------- attribution
def test_attribution_all_three_modes(seeded_db) -> None:
    from app.domain.attribution import attribute_miss

    conn = get_conn(seeded_db)
    try:
        # 1. Success returns None
        assert attribute_miss(conn, "C-0001", {}, success=1) == (None, None)

        # 2. Conflict blame picks Tier 3/4 unverified node
        payload_conflict = {
            "evidence": [
                {"id": "EV-T1", "field": "payment_status", "trust_tier": 1, "ts": AT_10, "is_verified": True},
                {"id": "EV-T3", "field": "payment_claim", "trust_tier": 3, "ts": AT_10, "is_verified": False},
            ],
            "conflicts": [{"nodes": ["EV-T1", "EV-T3"]}],
        }
        assert attribute_miss(conn, "C-0003", payload_conflict, success=0, reference_time=parse_ist(AT_10)) == ("EV-T3", "conflict")

        # 3. Stale blame picks expired node beyond TTL
        payload_stale = {
            "evidence": [
                {"id": "EV-OLD", "field": "balance_paise", "trust_tier": 1, "ts": "2026-11-20T10:00:00+05:30", "is_verified": True},
            ],
            "conflicts": [],
        }
        assert attribute_miss(conn, "C-0001", payload_stale, success=0, reference_time=parse_ist(AT_10)) == ("EV-OLD", "stale")

        # 4. Clean + fresh falls back to 1-pass scorer ablation
        payload_clean = {
            "evidence": [
                {"id": "EV-FRESH", "field": "balance_paise", "trust_tier": 1, "ts": AT_10, "is_verified": True},
            ],
            "conflicts": [],
        }
        node, reason = attribute_miss(conn, "C-0001", payload_clean, success=0, reference_time=parse_ist(AT_10))
        assert reason == "ablation"
        assert node is not None and node.startswith("scorer:")
    finally:
        conn.close()
