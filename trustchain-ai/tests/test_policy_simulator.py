"""M2 tests: deterministful, DB-read-only counterfactual policy simulator.

All tests derive from `.forge/standout-plan/02-milestone-2-policy-simulator.md`.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.evals.pack_evals import simulate_pack_policy

TEST_KEY = "0123456789abcdef" * 4


@pytest.fixture
def api_client(tmp_path, monkeypatch, rag_index):
    db_path = tmp_path / "m2.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "")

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
    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        yield client


def _make_run(api_client, *, success: bool) -> str:
    start = api_client.post(
        "/api/v1/runs",
        json={"project_id": "m2", "pack_id": "coding_agent", "goal": "M2 sim run"},
    )
    assert start.status_code == 200, start.text
    run_id = start.json()["run_id"]

    ev = api_client.post(
        f"/api/v1/runs/{run_id}/evidence",
        json={
            "observations": [
                {"field": "target_files", "value": ["a.ts"], "source": "git_diff", "trust_tier": 2},
                {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
            ]
        },
    )
    assert ev.status_code == 200, ev.text

    st = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "git_push", "reasoning": "tests passed"},
    )
    assert st.status_code == 200, st.text
    assert st.json()["allowed"] is True, st.json()

    out = api_client.post(
        f"/api/v1/runs/{run_id}/outcome",
        json={"actual": "merged" if success else "test_failure", "success": success},
    )
    assert out.status_code == 200, out.text
    return run_id


def _table_counts(conn) -> dict[str, int]:
    tables = [
        "agent_runs",
        "run_outcomes",
        "step_evidence",
        "promoted_evals",
        "source_stats",
        "failure_lessons",
    ]
    return {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}


def test_simulate_is_deterministic_and_read_only(api_client) -> None:
    _make_run(api_client, success=True)
    _make_run(api_client, success=False)

    conn = app_db.get_conn()
    try:
        before = _table_counts(conn)
        a = simulate_pack_policy(
            conn,
            pack_id="coding_agent",
            candidate_patch={"act_threshold_floor": 90},
            include_evals=False,
        )
        b = simulate_pack_policy(
            conn,
            pack_id="coding_agent",
            candidate_patch={"act_threshold_floor": 90},
            include_evals=False,
        )
        after = _table_counts(conn)
    finally:
        conn.close()

    # Determinism: identical results except wall-clock sim_ms
    assert a.keys() == b.keys()
    for key in a:
        if key == "sim_ms":
            continue
        assert a[key] == b[key], key
    assert before == after


def test_threshold_tightening_catches_failed_run(api_client) -> None:
    run_id = _make_run(api_client, success=False)
    conn = app_db.get_conn()
    try:
        res = simulate_pack_policy(
            conn,
            pack_id="coding_agent",
            candidate_patch={"act_threshold_floor": 95},
            include_evals=False,
        )
    finally:
        conn.close()

    assert res["cases_evaluated"] >= 1
    assert res["metrics"]["failures_previously_missed"] >= 1
    assert res["metrics"]["failures_newly_caught"] >= 1
    classes = {c["classification"] for c in res["changed_cases"]}
    assert "CAUGHT_FAILURE" in classes
    assert any(c["id"] == run_id and c["classification"] == "CAUGHT_FAILURE" for c in res["changed_cases"])


def test_require_citations_adds_friction_for_success_run(api_client) -> None:
    run_id = _make_run(api_client, success=True)
    conn = app_db.get_conn()
    try:
        res = simulate_pack_policy(
            conn,
            pack_id="coding_agent",
            candidate_patch={"require_citations": True},
            include_evals=False,
        )
    finally:
        conn.close()

    assert res["metrics"]["successes_newly_blocked"] >= 1
    classes = {c["classification"] for c in res["changed_cases"]}
    assert "ADDED_FRICTION" in classes
    assert any(c["id"] == run_id and c["classification"] == "ADDED_FRICTION" for c in res["changed_cases"])


def test_api_simulate_status_codes(api_client) -> None:
    _make_run(api_client, success=True)

    ok = api_client.post(
        "/api/v1/packs/simulate",
        json={"pack_id": "coding_agent", "act_threshold_floor": 85, "include_runs": True, "include_evals": False},
    )
    assert ok.status_code == 200, ok.text
    assert "metrics" in ok.json()
    assert "changed_cases" in ok.json()

    missing = api_client.post(
        "/api/v1/packs/simulate",
        json={"pack_id": "no_such_pack"},
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["code"] == "PACK_NOT_FOUND"

    bad_regex = api_client.post(
        "/api/v1/packs/simulate",
        json={
            "pack_id": "coding_agent",
            "extra_citation_guards": [{"rule_id": "R1", "pattern": "(a+)+"}],
        },
    )
    assert bad_regex.status_code == 422, bad_regex.text
    assert bad_regex.json()["code"] == "VALIDATION_ERROR"
