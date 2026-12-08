"""Tests for the full-UI RBI demo populator.

The integration test drives the real FastAPI app through ``TestClient`` with a
seeded temporary database and a prebuilt retrieval index, so every assertion is
against measured pipeline output rather than mocked responses.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from scripts.demo_rbi_full import (
    APIResponse,
    DECISION_ACTIONS,
    DECISION_SCENARIOS,
    REPLAY_SCENARIOS,
    STALE_RUN_ID,
    SUCCESS_RUN_ID,
    TestClientAPI,
    _run_evals,
    demo_plan,
    linked_trace_events,
    run_demo,
)
from scripts.seed import seed

TEST_KEY = "0123456789abcdef" * 4


class _Prebuilt:
    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def build(self):
        return None

    def close(self):
        return None


def test_demo_plan_covers_every_required_surface() -> None:
    plan = demo_plan()

    assert [item["case_id"] for item in plan["decisions"]] == [
        f"C-{i:04d}" for i in range(1, 10)
    ]
    assert len(plan["replay"]) == 20
    assert [run["run_id"] for run in plan["runs"]] == [SUCCESS_RUN_ID, STALE_RUN_ID]
    assert plan["linked_trace"]["case_id"] == "C-0002"


def test_demo_plan_actions_and_times_are_realistic() -> None:
    for scenario in DECISION_SCENARIOS:
        assert scenario.proposed_action in DECISION_ACTIONS
        parsed = datetime.fromisoformat(scenario.context_time)
        assert parsed.tzinfo is not None
        assert parsed.utcoffset() is not None

    assert len({scenario.case_id for scenario in DECISION_SCENARIOS}) == len(DECISION_SCENARIOS)
    assert len({scenario.case_id for scenario in REPLAY_SCENARIOS}) == 20

    outcomes = [scenario.outcome for scenario in REPLAY_SCENARIOS]
    assert outcomes.count("paid") == 5
    assert outcomes.count("no_response") == 5
    assert outcomes.count("promise_broken") == 5
    assert outcomes.count("dispute_upheld") == 5


def test_run_evals_parses_the_real_api_shape() -> None:
    calls: list[str] = []

    class FakeAPI:
        def post(self, path: str, payload: dict | None = None) -> APIResponse:
            calls.append(path)
            if path == "/api/v1/evals/run":
                return APIResponse(
                    200,
                    {
                        "decision_safety": {
                            "cases_evaluated": 7,
                            "routing_accuracy": 1.0,
                            "policy_compliance_rate": 1.0,
                            "conflict_detection_rate": 1.0,
                            "citation_gate_accuracy": 1.0,
                        },
                        "adversarial": {"passed": 7, "total": 7},
                        "retrieval": {"recall_at5": 0.83, "mrr": 0.71, "p50_ms": 12.3},
                        "ragas": {"status": "skipped"},
                    },
                )
            if path == "/api/v1/evals/replay":
                return APIResponse(
                    200,
                    {
                        "total_cases": 1,
                        "baseline": 0.0,
                        "learned": 1.0,
                        "delta": 1.0,
                        "tightened_cases": ["C-0002"],
                        "active_lessons_count": 2,
                    },
                )
            raise AssertionError(f"unexpected path: {path}")

    summary = _run_evals(FakeAPI(), log=lambda _message: None)

    suite = summary["suite"]
    assert suite["decision_cases"] == 7
    assert suite["routing_accuracy"] == 1.0
    assert suite["adversarial_passed"] == 7
    assert suite["adversarial_total"] == 7
    assert suite["retrieval_recall_at5"] == 0.83
    assert suite["retrieval_mrr"] == 0.71
    assert suite["retrieval_p50_ms"] == 12.3
    assert suite["ragas_status"] == "skipped"

    replay = summary["replay"]
    assert replay["cases"] == 1
    assert replay["baseline"] == 0.0
    assert replay["learned"] == 1.0
    assert replay["delta"] == 1.0
    assert replay["tightened_cases"] == 1
    assert replay["active_lessons"] == 2

    assert calls == ["/api/v1/evals/run", "/api/v1/evals/replay"]


def test_linked_trace_events_match_the_viewer_contract() -> None:
    decision = {
        "route": "escalate_human",
        "blocked": False,
        "policy": {"final_action": "human_review"},
        "confidence": {"final": 58},
        "spans": [
            {"id": "evidence", "name": "Evidence Graph Load", "group": "deterministic", "status": "ok", "summary": "5 items"},
            {"id": "gate", "name": "Citation Gate", "group": "policy", "status": "blocked", "summary": "REFUSED"},
        ],
    }
    root_id, root, stages = linked_trace_events("tr_synthetic123", decision)

    assert root_id == "decision_tr_synthetic123"
    assert root["event_id"] == root_id
    attrs = root["attributes"]
    assert attrs["event_type"] == "decision_result"
    assert attrs["legacy_decision_trace_id"] == "tr_synthetic123"
    assert attrs["case_id"] == "C-0002"
    assert attrs["route"] == "escalate_human"
    assert attrs["final_action"] == "human_review"

    assert len(stages) == 2
    for stage in stages:
        assert stage["parent_event_id"] == root_id
        assert stage["attributes"]["event_type"] == "decision_stage"
        assert stage["attributes"]["legacy_decision_trace_id"] == "tr_synthetic123"
        assert stage["attributes"]["legacy_span_id"]
        assert stage["attributes"]["group"]
        assert stage["attributes"]["decision_status"]
    assert stages[1]["status"] == "ok"  # non-canonical span status maps to ok


def test_run_demo_populates_decisions_outcomes_runs_and_attribution(
    tmp_path: Path, monkeypatch, rag_index
) -> None:
    db_path = tmp_path / "demo.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    seed(db_path)

    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        summary = run_demo(
            TestClientAPI(client),
            include_evals=False,
            replay_limit=2,
            capture_linked_trace=False,
            log=lambda _message: None,
        )

        # Every demo decision produced a signed, retrievable trace.
        assert len(summary["decisions"]["decisions"]) == 9
        for case_id, item in summary["decisions"]["decisions"].items():
            trace_id = item["trace_id"]
            assert trace_id.startswith("tr_"), case_id
            trace = client.get(f"/api/v1/trace/{trace_id}.json")
            assert trace.status_code == 200, case_id
            assert trace.json()["trace_id"] == trace_id
            verification = client.get(f"/api/v1/trace/{trace_id}/verify")
            assert verification.status_code == 200
            assert verification.json()["verified"] is True

        # Expected routing: conflicts escalate, after-hours blocks, waiver refuses,
        # distress escalates, and consent lets C-0009 through.
        c0002 = client.get(
            f"/api/v1/trace/{summary['decisions']['decisions']['C-0002']['trace_id']}.json"
        ).json()
        assert c0002["confidence"]["route"] == "escalate_human"
        c0003 = client.get(
            f"/api/v1/trace/{summary['decisions']['decisions']['C-0003']['trace_id']}.json"
        ).json()
        assert c0003["policy_check"]["blocked"] is True
        c0005 = client.get(
            f"/api/v1/trace/{summary['decisions']['decisions']['C-0005']['trace_id']}.json"
        ).json()
        assert c0005["policy_check"]["citation_gate_passed"] is False
        assert c0005["confidence"]["route"] == "escalate_human"
        assert "UNGROUNDED_WAIVER_CLAIM" in c0005["reasoning_path"]["gate_result"]
        c0008 = client.get(
            f"/api/v1/trace/{summary['decisions']['decisions']['C-0008']['trace_id']}.json"
        ).json()
        assert c0008["confidence"]["route"] == "escalate_human"
        c0009 = client.get(
            f"/api/v1/trace/{summary['decisions']['decisions']['C-0009']['trace_id']}.json"
        ).json()
        assert c0009["policy_check"]["blocked"] is False

        # C-0006 recorded the one extra decision outcome.
        c0006 = client.get("/api/v1/cases/C-0006").json()
        assert c0006["latest_outcome"]["actual"] == "paid"

        # Replay outcomes feed calibration with a verified signed ledger.
        assert summary["replay"]["recorded"] == 2
        calibration = client.get("/api/v1/calibration").json()
        assert calibration["integrity"]["verified"] is True
        assert calibration["buckets"]
        assert calibration["table"]["n"] >= 2

        # Both agent runs exist, verify, and the stale run blamed the CRM note.
        runs = {run["run_id"]: run for run in client.get("/api/v1/runs").json()["runs"]}
        assert SUCCESS_RUN_ID in runs and STALE_RUN_ID in runs
        for run_id in (SUCCESS_RUN_ID, STALE_RUN_ID):
            verification = client.get(f"/api/v1/runs/{run_id}/verify")
            assert verification.status_code == 200
            assert verification.json()["verified"] is True

        stale = summary["runs"]["stale"]["outcome"]
        assert stale["attribution_reason"] == "stale"
        assert stale["learned"]["blamed_source"] == "agent_crm_note"
        assert stale["learned"]["lesson"] is not None
        assert stale["learned"]["promoted_eval"] is not None

        learning = client.get("/api/v1/learning?pack_id=rbi_loan_recovery").json()
        assert any(
            lesson.get("sample_run_id") == STALE_RUN_ID
            for lesson in learning.get("failure_lessons", [])
        )
        assert any(
            item.get("source_run_id") == STALE_RUN_ID
            for item in learning.get("promoted_evals", [])
        )

        totals = summary["totals"]
        assert totals["traces"] >= 9 + 2
        assert totals["outcomes"] >= 3

        # A second pass is idempotent: nothing is duplicated.
        second = run_demo(
            TestClientAPI(client),
            include_evals=False,
            replay_limit=2,
            capture_linked_trace=False,
            log=lambda _message: None,
        )
        assert second["decisions"]["decisions_skipped"] == 9
        assert second["replay"]["recorded"] == 0
        assert second["runs"]["success"]["skipped"] is True
        assert second["runs"]["stale"]["skipped"] is True
