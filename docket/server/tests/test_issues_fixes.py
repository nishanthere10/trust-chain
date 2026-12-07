"""Regression tests for P0/P1/P2 fixes from issues.md."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.domain.evidence import IST
from app.domain.generic_eval import check_pack_citation_guards, evaluate_observations
from app.domain.packs import PACK_REGISTRY, get_pack, parse_pack
from app.domain.trace_learning import (
    extract_and_store_lesson,
    get_pack_source_weights,
    match_lessons_for_step,
    update_source_stats,
    upsert_promoted_eval,
)
from app.evals.pack_evals import replay_before_after

TEST_KEY = "abcdef0123456789" * 4


def _patch_runtime(tmp_path, monkeypatch, rag_index):
    db_path = tmp_path / "issues.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)

    class _Prebuilt:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def build(self):
            return None

        def close(self):
            return None

    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    return db_path


def test_rbi_pack_mask_enforces_454y4_and_distress_in_v2() -> None:
    night = datetime(2026, 12, 2, 21, 30, tzinfo=IST)
    res = evaluate_observations(
        "rbi_loan_recovery",
        "outbound_call",
        [
            {"field": "missed_emis", "value": 2, "source": "core_ledger", "trust_tier": 1, "ts": night.isoformat()},
            {"field": "dpd", "value": 45, "source": "core_ledger", "trust_tier": 1, "ts": night.isoformat()},
            {"field": "outstanding_paise", "value": 500000, "source": "core_ledger", "trust_tier": 1, "ts": night.isoformat()},
            {"field": "payment_status", "value": "unpaid", "source": "payment_gateway", "trust_tier": 1, "ts": night.isoformat()},
            {"field": "balance_paise", "value": 500000, "source": "core_ledger", "trust_tier": 1, "ts": night.isoformat()},
            {"field": "after_hours_consent", "value": False, "source": "consent_ledger", "trust_tier": 2, "ts": night.isoformat()},
            {"field": "distress_note", "value": "borrower in hospital", "source": "agent_crm_note", "trust_tier": 3, "ts": night.isoformat()},
        ],
        context_time=night,
    )
    assert res.mask.blocked is True
    assert "RBI/2026-27/223:454Y(4)" in res.mask.rule_ids
    assert "RBI/2026-27/223:454Y(6)" in res.mask.rule_ids
    assert res.allowed is False


def test_strong_signal_never_weakened_by_learned_source_weights(tmp_path) -> None:
    db_path = tmp_path / "sig.db"
    app_db.init_db(db_path)
    conn = app_db.get_conn(db_path)
    try:
        # Downweight Tier-1 test_runner multiple times
        for _ in range(5):
            update_source_stats(
                conn,
                pack_id="coding_agent",
                sources=["test_runner", "llm_memory"],
                blamed_source="test_runner",
                success=0,
            )
        conn.commit()
        weights = get_pack_source_weights(conn, "coding_agent")
        assert weights["test_runner"] < 0.85

        # Strong Tier-1 contradiction must STILL trigger strong_signal + escalate_human
        now = datetime(2026, 12, 2, 14, 0, tzinfo=IST)
        ev = evaluate_observations(
            "coding_agent",
            "git_push",
            [
                {"field": "target_files", "value": ["a.ts"], "source": "git_diff", "trust_tier": 2, "ts": now.isoformat()},
                {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1, "ts": now.isoformat()},
                {"field": "test_status", "value": "failed", "source": "ci_pipeline", "trust_tier": 1, "ts": now.isoformat()},
            ],
            context_time=now,
            conn=conn,
        )
        assert ev.confidence.strong_signal is True
        assert ev.confidence.route == "escalate_human"
    finally:
        conn.close()


def test_bayesian_source_recovery_and_scoped_lesson_matching(tmp_path) -> None:
    db_path = tmp_path / "learn_fix.db"
    app_db.init_db(db_path)
    conn = app_db.get_conn(db_path)
    try:
        for _ in range(5):
            update_source_stats(
                conn,
                pack_id="generic_agent",
                sources=["agent_note"],
                blamed_source="agent_note",
                success=0,
            )
        low_w = get_pack_source_weights(conn, "generic_agent")["agent_note"]
        assert low_w == 0.5

        # Subsequent successes must allow Bayesian reliability to recover
        for _ in range(8):
            update_source_stats(
                conn,
                pack_id="generic_agent",
                sources=["agent_note"],
                blamed_source=None,
                success=1,
            )
        recovered_w = get_pack_source_weights(conn, "generic_agent")["agent_note"]
        assert recovered_w > low_w

        # Lesson on action_A must NOT bleed onto unrelated action_B
        extract_and_store_lesson(
            conn,
            pack_id="generic_agent",
            run_id="r_a",
            action_name="action_A",
            reason_type="conflict",
            bad_source="agent_note",
            actual="failed",
        )
        conn.commit()
        matched_b, caution_b = match_lessons_for_step(
            conn, pack_id="generic_agent", action_name="action_B", sources=["agent_note"]
        )
        assert matched_b == []
        assert caution_b == 0
    finally:
        conn.close()


def test_promoted_eval_timestamp_invariance_and_pending_settlement(tmp_path) -> None:
    db_path = tmp_path / "replay_ts.db"
    app_db.init_db(db_path)
    conn = app_db.get_conn(db_path)
    try:
        old_time = datetime(2026, 11, 1, 10, 0, tzinfo=IST)
        upsert_promoted_eval(
            conn,
            pack_id="coding_agent",
            run_id="run_old_1",
            case_name="Old clean test",
            proposed_action="git_push",
            observations=[
                {"field": "target_files", "value": ["a.py"], "source": "git_diff", "trust_tier": 2, "ts": old_time.isoformat()},
                {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1, "ts": old_time.isoformat()},
            ],
            expected_allowed=True,
            expected_route="act",
            evaluated_at=old_time.isoformat(),
            now=old_time,
        )
        conn.commit()
        rep = replay_before_after(conn, "coding_agent")
        promoted_case = next(c for c in rep["case_details"] if c["source"] == "promoted_trace")
        assert promoted_case["route"] == "act"

        # #8: PENDING_SETTLEMENT check ported to generic_eval
        now = datetime(2026, 12, 2, 14, 0, tzinfo=IST)
        pend = evaluate_observations(
            "rbi_loan_recovery",
            "outbound_call",
            [
                {"field": "payment_status", "value": "unpaid", "source": "payment_gateway", "trust_tier": 1, "ts": (now - timedelta(hours=2)).isoformat()},
                {"field": "payment_claim", "value": "paid", "source": "borrower_chat", "trust_tier": 4, "ts": (now - timedelta(hours=1)).isoformat()},
            ],
            context_time=now,
        )
        assert any(c.flag == "PENDING_SETTLEMENT" for c in pend.conflicts)
    finally:
        conn.close()


def test_citation_gate_and_security_guards(tmp_path, monkeypatch, rag_index) -> None:
    # #12: non-empty cited_rule_ids against empty pack corpus must refuse
    ins_pack = get_pack("insurance_claim")
    ok, code, _ = check_pack_citation_guards(ins_pack, "Approved.", ["FAKE:999"], [], [])
    assert ok is False
    assert code == "REFUSED: UNGROUNDED_RULE_ID"

    # #14: unsafe ReDoS regex and built-in pack overwrite rejected
    try:
        parse_pack({"pack_id": "x_redos", "citation_guards": [{"rule_id": "R1", "pattern": "(a+)+"}]})
        raise AssertionError("Expected ValueError for nested quantifier regex")
    except ValueError as exc:
        assert "unsafe" in str(exc)

    try:
        PACK_REGISTRY.register({"pack_id": "coding_agent"})
        raise AssertionError("Expected ValueError for overwriting built-in pack")
    except ValueError as exc:
        assert "built-in" in str(exc)

    # #14: TRUSTCHAIN_API_TOKEN protects mutation & graph routes when configured
    _patch_runtime(tmp_path, monkeypatch, rag_index)
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "secret-token-123")
    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        unauth = client.post("/api/v1/graph/query", json={"cypher": "MATCH (n:CaseNode) RETURN n LIMIT 1"})
        assert unauth.status_code == 401
        auth = client.post(
            "/api/v1/graph/query",
            headers={"Authorization": "Bearer secret-token-123"},
            json={"cypher": "MATCH (n:CaseNode) RETURN n LIMIT 1"},
        )
        assert auth.status_code == 200
