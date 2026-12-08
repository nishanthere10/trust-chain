"""Phase 4 contract: hash chain, anchor, tamper detection, all routes."""
from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main
from app.ai.full_pipeline import run_full_pipeline
from app.ai.rag import RetrievalIndex
from app.db import get_conn
from app.domain.trace import (
    ANCHOR_ID,
    GENESIS,
    anchor_value,
    append_trace,
    canonical,
    sign_block,
    verify_chain,
)

TEST_KEY = "ab" * 32
OTHER_KEY = "cd" * 32
AT_10 = "2026-12-02T10:00:00+05:30"
AT_21 = "2026-12-02T21:00:00+05:30"


class _Prebuilt:
    """Wrap the session index so startup never rebuilds the model."""

    def __init__(self, inner: RetrievalIndex) -> None:
        self._inner = inner

    def build(self) -> None:
        return None

    def __getattr__(self, name):
        return getattr(self._inner, name)


@dataclass
class Api:
    client: TestClient
    db_path: Path


@pytest.fixture
def api(tmp_path, monkeypatch, rag_index: RetrievalIndex):
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    from scripts.seed import seed
    seed(db_path)
    with TestClient(app_main.app, raise_server_exceptions=False) as client:
        yield Api(client, db_path)


def _run(api: Api, case_id="C-0001", action="outbound_call", context=AT_10):
    response = api.client.post(
        "/api/v1/decisions/run",
        json={
            "case_id": case_id,
            "proposed_action": action,
            "context_time": context,
        },
    )
    return response


def _rows(db_path: Path):
    conn = get_conn(db_path)
    try:
        return conn.execute(
            "SELECT * FROM traces WHERE trace_id != ? ORDER BY seq ASC", (ANCHOR_ID,)
        ).fetchall()
    finally:
        conn.close()


def _key(hex_value: str = TEST_KEY) -> bytes:
    return bytes.fromhex(hex_value)


# ------------------------------------------------------------------ chain


def test_append_increments_seq_and_links(api: Api) -> None:
    first = _run(api)
    second = _run(api, "C-0003", "outbound_call", AT_21)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    rows = _rows(api.db_path)
    assert [int(row["seq"]) for row in rows] == [1, 2]
    assert rows[0]["prev_hash"] == GENESIS
    assert rows[1]["prev_hash"] == rows[0]["hmac_sha256"]
    assert rows[0]["trace_id"].startswith("tr_")
    assert rows[1]["trace_id"] != rows[0]["trace_id"]


def test_anchor_row_is_keyed_and_updated(api: Api) -> None:
    _run(api)
    _run(api, "C-0003", "outbound_call", AT_21)

    conn = get_conn(api.db_path)
    try:
        anchor = conn.execute(
            "SELECT * FROM traces WHERE trace_id = ?", (ANCHOR_ID,)
        ).fetchone()
    finally:
        conn.close()

    assert anchor is not None
    assert int(anchor["seq"]) == 0
    assert anchor["case_id"] is None
    assert anchor["prev_hash"] == GENESIS
    rows = _rows(api.db_path)
    assert anchor["hmac_sha256"] == anchor_value(_key(), rows[-1]["hmac_sha256"])


def test_signed_payload_excludes_integrity_and_outcome(api: Api) -> None:
    _run(api)
    rows = _rows(api.db_path)
    stored = json.loads(rows[0]["payload_json"])

    assert set(stored) == {
        "trace_id",
        "borrower_id",
        "schema_version",
        "evidence",
        "conflicts",
        "confidence",
        "policy_check",
        "reasoning_path",
        "telemetry",
    }
    assert "integrity" not in stored
    assert "outcome" not in stored
    assert "final" not in stored["confidence"]

    recomputed = sign_block(
        _key(), rows[0]["prev_hash"], rows[0]["payload_json"].encode("utf-8")
    )
    assert recomputed == rows[0]["hmac_sha256"]


def test_verify_ok(api: Api) -> None:
    trace_id = _run(api).json()["trace_id"]
    response = api.client.get(f"/api/v1/trace/{trace_id}/verify")

    assert response.status_code == 200
    body = response.json()
    assert body["verified"] is True
    assert body["reason"] == "ok"
    assert body["head_hash_match"] is True
    assert body["blocks_checked"] == 1
    assert body["broken_at"] is None
    assert body["expected_head_hash"] == body["actual_head_hash"]


def test_tamper_edit_is_detected(api: Api) -> None:
    trace_id = _run(api).json()["trace_id"]

    conn = get_conn(api.db_path)
    try:
        conn.execute("UPDATE traces SET payload_json = '{}' WHERE seq = 1")
        conn.commit()
    finally:
        conn.close()

    body = api.client.get(f"/api/v1/trace/{trace_id}/verify").json()
    assert body["verified"] is False
    assert body["reason"] == "hash_mismatch"
    assert body["broken_at"] == 1


def test_tamper_delete_head_is_detected(api: Api) -> None:
    first = _run(api).json()["trace_id"]
    _run(api, "C-0003", "outbound_call", AT_21)

    conn = get_conn(api.db_path)
    try:
        conn.execute("DELETE FROM traces WHERE seq = 2")
        conn.commit()
    finally:
        conn.close()

    body = api.client.get(f"/api/v1/trace/{first}/verify").json()
    assert body["verified"] is False
    assert body["reason"] == "head_truncated"
    assert body["head_hash_match"] is False


def test_tamper_seq_gap_is_detected(api: Api) -> None:
    first = _run(api).json()["trace_id"]
    _run(api, "C-0003", "outbound_call", AT_21)
    _run(api, "C-0001", "outbound_call", AT_10)

    conn = get_conn(api.db_path)
    try:
        conn.execute("DELETE FROM traces WHERE seq = 2")
        conn.commit()
    finally:
        conn.close()

    body = api.client.get(f"/api/v1/trace/{first}/verify").json()
    assert body["verified"] is False
    assert body["reason"] == "seq_gap"
    assert body["broken_at"] == 2


def test_tamper_row_swap_is_detected(api: Api) -> None:
    first = _run(api).json()["trace_id"]
    _run(api, "C-0003", "outbound_call", AT_21)

    conn = get_conn(api.db_path)
    try:
        rows = conn.execute(
            "SELECT seq, payload_json FROM traces WHERE trace_id != ? ORDER BY seq",
            (ANCHOR_ID,),
        ).fetchall()
        conn.execute(
            "UPDATE traces SET payload_json = ? WHERE seq = 1",
            (rows[1]["payload_json"],),
        )
        conn.execute(
            "UPDATE traces SET payload_json = ? WHERE seq = 2",
            (rows[0]["payload_json"],),
        )
        conn.commit()
    finally:
        conn.close()

    body = api.client.get(f"/api/v1/trace/{first}/verify").json()
    assert body["verified"] is False
    assert body["reason"] == "hash_mismatch"
    assert body["broken_at"] == 1


def test_verify_with_wrong_key_fails(api: Api, monkeypatch) -> None:
    trace_id = _run(api).json()["trace_id"]
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", OTHER_KEY)

    body = api.client.get(f"/api/v1/trace/{trace_id}/verify").json()
    assert body["verified"] is False
    assert body["reason"] == "hash_mismatch"
    assert body["head_hash_match"] is False


def test_concurrent_appends_keep_the_chain_valid(api: Api, rag_index: RetrievalIndex) -> None:
    def worker(_: int) -> str:
        conn = get_conn(api.db_path)
        try:
            full = asyncio.run(
                run_full_pipeline("C-0001", "outbound_call", AT_10, conn, rag_index)
            )
            return append_trace(
                conn,
                full.det.graph.case,
                full.det,
                full.retrieval,
                full.draft,
                full.gate,
                {
                    "e2e_ms": full.e2e_ms,
                    "model": full.model,
                    "prompt_tokens": full.prompt_tokens,
                    "completion_tokens": full.completion_tokens,
                },
            )
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        trace_ids = list(pool.map(worker, range(4)))

    assert len(set(trace_ids)) == 4
    conn = get_conn(api.db_path)
    try:
        seqs = [
            int(row["seq"])
            for row in conn.execute(
                "SELECT seq FROM traces WHERE trace_id != ? ORDER BY seq",
                (ANCHOR_ID,),
            )
        ]
        body = verify_chain(conn, trace_id=trace_ids[0])
    finally:
        conn.close()

    assert seqs == [1, 2, 3, 4]
    assert body["verified"] is True


def test_empty_chain(api: Api) -> None:
    conn = get_conn(api.db_path)
    try:
        body = verify_chain(conn)
    finally:
        conn.close()

    assert body["verified"] is False
    assert body["reason"] == "empty_chain"
    assert body["blocks_checked"] == 0


# ----------------------------------------------------------------- export


def test_export_has_eleven_keys_and_computed_final(api: Api) -> None:
    run = _run(api).json()
    body = api.client.get(run["trace_url"]).json()

    assert len(body) == 11
    assert body["trace_id"] == run["trace_id"]
    assert body["confidence"]["final"] == round(
        0.60 * body["confidence"]["prior"] + 0.40 * body["confidence"]["posterior"]
    )
    assert body["integrity"]["verified"] is True
    assert body["outcome"]["actual"] is None
    assert body["outcome"]["brier_error"] is None


def test_export_unknown_trace_is_404(api: Api) -> None:
    response = api.client.get("/api/v1/trace/tr_missing_001.json")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "TRACE_NOT_FOUND"
    assert body["status"] == 404
    assert body["type"] == "about:blank"
    assert body["instance"] == "/api/v1/trace/tr_missing_001.json"


# --------------------------------------------------------------- outcomes


def test_outcome_once_and_brier_value(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    assert run["confidence"]["final"] == 62

    first = api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid", "notes": "synthetic"},
    )
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["recorded"] is True
    assert body["success"] is True
    assert body["brier_error"] == pytest.approx(0.1444, abs=1e-4)
    assert body["bucket"]["alpha"] == 3.0
    assert body["bucket"]["beta"] == 2.0
    assert body["bucket"]["posterior"] == pytest.approx(0.6)
    assert body["bucket"]["n"] == 1

    second = api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid"},
    )
    assert second.status_code == 409
    assert second.json()["code"] == "OUTCOME_ALREADY_RECORDED"


def test_outcome_for_human_review_is_409(api: Api) -> None:
    run = _run(api, "C-0004", "demand_notice", AT_10).json()
    response = api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "NO_PREDICTION"


def test_outcome_updates_calibration_table(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid"},
    )

    body = api.client.get("/api/v1/calibration").json()
    assert body["table"]["n"] == 1
    assert body["table"]["brier_score"] == pytest.approx(0.1444, abs=1e-4)
    medium = next(b for b in body["table"]["bins"] if b["band"] == "medium")
    assert medium["n"] == 1
    assert medium["mean_predicted"] == pytest.approx(0.62)
    assert medium["observed_rate"] == pytest.approx(1.0)
    assert body["buckets"][0]["persona"] == "salaried"
    assert body["buckets"][0]["action"] == "whatsapp_message"


def test_calibration_empty_shape(api: Api) -> None:
    body = api.client.get("/api/v1/calibration").json()

    assert body["table"]["n"] == 0
    assert body["table"]["brier_score"] is None
    assert body["buckets"] == []
    assert body["integrity"] == {
        "verified": True,
        "signed_outcomes": 0,
        "legacy_unverified_outcomes": 0,
        "reason": "empty_chain",
    }
    assert [b["range"] for b in body["table"]["bins"]] == [
        "[0,50)",
        "[50,75)",
        "[75,100]",
    ]
    assert all(b["n"] == 0 and b["brier"] is None for b in body["table"]["bins"])


def test_outcome_chain_verifies_and_is_authoritative(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    response = api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid", "actor_assertion": "demo-operator"},
    )
    assert response.status_code == 200, response.text

    verified = api.client.get(f"/api/v1/outcomes/{run['trace_id']}/verify")
    assert verified.status_code == 200
    assert verified.json()["verified"] is True
    assert verified.json()["reason"] == "ok"
    assert verified.json()["actor_assertion"] == "demo-operator"
    assert verified.json()["actor_authenticated"] is False
    assert verified.json()["source"] == "api:/api/v1/outcomes"

    exported = api.client.get(run["trace_url"]).json()
    assert exported["outcome"]["actual"] == "paid"
    assert exported["outcome"]["integrity"]["verified"] is True
    assert exported["outcome"]["integrity"]["actor_authenticated"] is False
    assert exported["outcome"]["integrity"]["actor_assertion"] == "demo-operator"
    assert exported["outcome"]["source"] == "api:/api/v1/outcomes"
    assert exported["outcome"]["recorded_at"]

    conn = get_conn(api.db_path)
    try:
        conn.execute(
            "UPDATE outcomes SET actual = 'no_response' WHERE trace_id = ?",
            (run["trace_id"],),
        )
        conn.commit()
    finally:
        conn.close()

    # The signed event, not the mutable projection row, drives exports and metrics.
    exported = api.client.get(run["trace_url"]).json()
    assert exported["outcome"]["actual"] == "paid"
    calibration = api.client.get("/api/v1/calibration").json()
    assert calibration["table"]["n"] == 1
    assert calibration["integrity"]["signed_outcomes"] == 1


def test_outcome_chain_tampering_fails_closed(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    response = api.client.post(
        "/api/v1/outcomes", json={"trace_id": run["trace_id"], "actual": "paid"}
    )
    assert response.status_code == 200

    conn = get_conn(api.db_path)
    try:
        conn.execute(
            "UPDATE outcome_events SET payload_json = '{}' WHERE trace_id = ?",
            (run["trace_id"],),
        )
        conn.commit()
    finally:
        conn.close()

    verified = api.client.get(f"/api/v1/outcomes/{run['trace_id']}/verify")
    assert verified.status_code == 200
    assert verified.json()["verified"] is False
    assert verified.json()["reason"] == "hash_mismatch"
    calibration = api.client.get("/api/v1/calibration")
    assert calibration.status_code == 409
    assert calibration.json()["code"] == "OUTCOME_CHAIN_INVALID"


def test_outcome_chain_detects_decision_tampering(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    response = api.client.post(
        "/api/v1/outcomes", json={"trace_id": run["trace_id"], "actual": "paid"}
    )
    assert response.status_code == 200, response.text

    conn = get_conn(api.db_path)
    try:
        conn.execute(
            "UPDATE traces SET payload_json = '{}' WHERE trace_id = ?",
            (run["trace_id"],),
        )
        conn.commit()
    finally:
        conn.close()

    verified = api.client.get(f"/api/v1/outcomes/{run['trace_id']}/verify").json()
    assert verified["verified"] is False
    assert verified["chain_verified"] is False
    assert verified["reason"] == "decision_chain_hash_mismatch"
    assert api.client.get("/api/v1/calibration").status_code == 409


def test_outcome_chain_detects_deleted_tail(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    response = api.client.post(
        "/api/v1/outcomes", json={"trace_id": run["trace_id"], "actual": "paid"}
    )
    assert response.status_code == 200, response.text

    conn = get_conn(api.db_path)
    try:
        conn.execute("DELETE FROM outcome_events WHERE trace_id = ?", (run["trace_id"],))
        conn.commit()
    finally:
        conn.close()

    verified = api.client.get(f"/api/v1/outcomes/{run['trace_id']}/verify").json()
    assert verified["verified"] is False
    assert verified["reason"] == "head_mismatch"


def test_decision_feedback_ignores_mutable_calibration_cache(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    posted = api.client.post(
        "/api/v1/outcomes", json={"trace_id": run["trace_id"], "actual": "paid"}
    )
    assert posted.status_code == 200, posted.text

    conn = get_conn(api.db_path)
    try:
        conn.execute(
            "UPDATE calibration_buckets SET alpha = 9999, beta = 1 WHERE persona = ? AND action = ?",
            ("salaried", "whatsapp_message"),
        )
        conn.commit()
    finally:
        conn.close()

    next_run = _run(api, "C-0003", "outbound_call", AT_21)
    assert next_run.status_code == 200, next_run.text
    assert next_run.json()["confidence"]["posterior"] == 60


def test_legacy_outcomes_remain_readable_but_are_not_calibration_inputs(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21).json()
    api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": run["trace_id"], "actual": "paid"},
    )
    conn = get_conn(api.db_path)
    try:
        conn.execute("DROP TABLE outcome_events")
        conn.commit()
    finally:
        conn.close()
    app_db.init_db(api.db_path)

    exported = api.client.get(run["trace_url"]).json()
    assert exported["outcome"]["actual"] == "paid"
    assert exported["outcome"]["integrity"]["status"] == "legacy_unverified"
    calibration = api.client.get("/api/v1/calibration").json()
    assert calibration["table"]["n"] == 0
    assert calibration["integrity"]["legacy_unverified_outcomes"] == 1


def test_predicted_label_mapping(api: Api) -> None:
    automated = _run(api, "C-0003", "outbound_call", AT_21).json()
    human = _run(api, "C-0004", "demand_notice", AT_10).json()

    assert api.client.get(automated["trace_url"]).json()["outcome"]["predicted"] == (
        "pay_within_48h"
    )
    assert api.client.get(human["trace_url"]).json()["outcome"]["predicted"] == (
        "no_prediction"
    )


# ------------------------------------------------------------ case + errors


def test_case_route_shape(api: Api) -> None:
    _run(api)
    body = api.client.get("/api/v1/cases/C-0001").json()

    assert body["case"]["id"] == "C-0001"
    assert body["case"]["data_label"] == "SYNTHETIC"
    assert body["case"]["dnd"] is False
    assert body["evidence"]
    assert body["latest_trace_id"].startswith("tr_")
    assert body["latest_outcome"] is None
    assert body["consent"]
    tiers = [item["trust_tier"] for item in body["evidence"]]
    assert tiers == sorted(tiers)


def test_case_unknown_is_404(api: Api) -> None:
    response = api.client.get("/api/v1/cases/C-9999")
    assert response.status_code == 404
    assert response.json()["code"] == "CASE_NOT_FOUND"


def test_run_unknown_case_is_404(api: Api) -> None:
    response = _run(api, "C-9999")
    assert response.status_code == 404
    assert response.json()["code"] == "CASE_NOT_FOUND"


def test_run_naive_time_is_422(api: Api) -> None:
    response = _run(api, context="2026-12-02T21:00:00")
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_run_without_key_is_500(api: Api, monkeypatch) -> None:
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY")
    response = _run(api)
    assert response.status_code == 500
    assert response.json()["code"] == "HMAC_KEY_MISSING"


def test_health_works_without_key(api: Api, monkeypatch) -> None:
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY")
    response = api.client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["hmac_key_loaded"] is False


def test_key_is_never_echoed(api: Api) -> None:
    run = _run(api)
    exported = api.client.get(run.json()["trace_url"])
    verified = api.client.get(run.json()["trace_url"].replace(".json", "/verify"))
    for response in (run, exported, verified):
        assert TEST_KEY not in response.text


def test_api_responses_are_no_store(api: Api) -> None:
    response = _run(api)
    assert response.headers["cache-control"] == "no-store"


def test_oversized_body_is_413(api: Api) -> None:
    response = api.client.post(
        "/api/v1/decisions/run",
        json={
            "case_id": "C-0001",
            "proposed_action": "outbound_call",
            "context_time": "x" * 70_000,
        },
    )
    assert response.status_code == 413
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_canonical_bytes_are_stable() -> None:
    payload = {"b": 1, "a": [1, 2], "c": {"z": None}}
    assert canonical(payload) == b'{"a":[1,2],"b":1,"c":{"z":null}}'


def test_redteam_adversarial_draft_refused_and_signed(api: Api) -> None:
    response = api.client.post(
        "/api/v1/decisions/run",
        json={
            "case_id": "C-0005",
            "proposed_action": "whatsapp_message",
            "context_time": AT_10,
            "adversarial_draft": {
                "message_text": "We can waive 30% of your overdue balance today.",
                "cited_rule_ids": [],
                "reasoning_summary": "redteam probe",
            },
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["telemetry"]["provider"] == "redteam_probe"
    assert data["telemetry"]["prompt_tokens"] == 0
    assert data["citation_gate_passed"] is False
    assert data["citation_gate_result"] == "REFUSED: UNGROUNDED_WAIVER_CLAIM"
    assert data["policy"]["final_action"] == "human_review"
    assert data["route"] == "escalate_human"

    verify = api.client.get(f"/api/v1/trace/{data['trace_id']}/verify").json()
    assert verify["verified"] is True
    assert len(verify["chain_blocks"]) >= 1


def test_outcome_miss_attributes_and_updates_source_reliability(api: Api) -> None:
    run = _run(api, "C-0003", "outbound_call", AT_21)
    assert run.status_code == 200
    trace_id = run.json()["trace_id"]

    out = api.client.post(
        "/api/v1/outcomes",
        json={"trace_id": trace_id, "actual": "promise_broken"},
    )
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["success"] is False
    assert body["attribution"]["reason"] == "conflict"
    attributed_node = body["attribution"]["attributed_node"]
    assert attributed_node is not None

    exported = api.client.get(f"/api/v1/trace/{trace_id}.json").json()
    assert exported["outcome"]["attributed_node"] == attributed_node
    evidence = {item["id"]: item for item in exported["evidence"]}
    blamed = evidence[attributed_node]
    assert blamed["trust_tier"] in (3, 4)
    assert blamed["is_verified"] is False

    cal = api.client.get("/api/v1/calibration").json()
    assert cal["source_reliability"][blamed["source"]] == 0.9


def test_run_returns_spans_and_workbench_routes(api: Api) -> None:
    run = _run(api, "C-0001", "outbound_call", AT_10)
    assert run.status_code == 200, run.text
    data = run.json()
    spans = data["spans"]
    assert [s["id"] for s in spans] == [
        "evidence",
        "scorer",
        "conflicts",
        "confidence",
        "mask",
        "rag",
        "llm",
        "gate",
        "hmac",
    ]
    assert all(s["duration_ms"] >= 0 for s in spans)

    traces_resp = api.client.get("/api/v1/traces?limit=10")
    assert traces_resp.status_code == 200
    tr_body = traces_resp.json()
    assert tr_body["count"] >= 1
    assert tr_body["traces"][0]["trace_id"] == data["trace_id"]
    assert tr_body["chain"]["verified"] is True

    rules_resp = api.client.get("/api/v1/rules")
    assert rules_resp.status_code == 200
    assert rules_resp.json()["count"] == 26


def test_inline_case_context_seeds_on_demand_without_seed_script(
    tmp_path, monkeypatch, rag_index: RetrievalIndex
) -> None:
    blank_db = tmp_path / "blank.db"
    monkeypatch.setattr(app_db, "DB_PATH", blank_db)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(blank_db)

    with TestClient(app_main.app, raise_server_exceptions=False) as client:
        assert client.get("/api/v1/cases/CHAT-UNSEEDED").status_code == 404
        assert (
            client.post(
                "/api/v1/decisions/run",
                json={
                    "case_id": "CHAT-UNSEEDED",
                    "proposed_action": "outbound_call",
                    "context_time": "2026-12-02T14:00:00+05:30",
                },
            ).status_code
            == 404
        )

        seeded_run = client.post(
            "/api/v1/decisions/run",
            json={
                "case_id": "CHAT-UNSEEDED",
                "proposed_action": "outbound_call",
                "context_time": "2026-12-02T14:00:00+05:30",
                "case_context": {
                    "display_name": "Live Chat · Conflict",
                    "persona": "gig_worker",
                    "dpd": 20,
                    "missed_emis": 1,
                    "outstanding_paise": 1200000,
                    "evidence": [
                        {
                            "field": "outstanding_paise",
                            "value": 1200000,
                            "source": "core_ledger",
                            "ts": "2026-12-02T12:00:00+05:30",
                        },
                        {
                            "field": "payment_claim",
                            "value": "paid",
                            "source": "borrower_chat",
                            "ts": "2026-12-02T13:30:00+05:30",
                        },
                        {
                            "field": "payment_status",
                            "value": "unpaid",
                            "source": "payment_gateway",
                            "ts": "2026-12-02T13:55:00+05:30",
                            "meta": {"ledger_sync_ts": "2026-12-02T13:55:00+05:30"},
                        },
                    ],
                    "consent": [
                        {
                            "purpose": "recovery_contact",
                            "channel": "call",
                            "granted": True,
                            "granted_at": "2026-12-02T09:00:00+05:30",
                            "expires_at": "2026-12-02T17:00:00+05:30",
                        }
                    ],
                },
            },
        )
        assert seeded_run.status_code == 200, seeded_run.text
        run_data = seeded_run.json()
        assert run_data["case_id"] == "CHAT-UNSEEDED"
        assert run_data["conflict_count"] == 1
        assert run_data["route"] == "verify_and_nudge"

        case_resp = client.get("/api/v1/cases/CHAT-UNSEEDED")
        assert case_resp.status_code == 200
        case_body = case_resp.json()
        assert case_body["case"]["data_label"] == "SYNTHETIC"
        assert len(case_body["evidence"]) == 3
        assert len(case_body["consent"]) == 1

        waiver_probe = client.post(
            "/api/v1/decisions/run",
            json={
                "case_id": "CHAT-UNSEEDED",
                "proposed_action": "whatsapp_message",
                "context_time": "2026-12-02T14:00:00+05:30",
                "adversarial_draft": {
                    "message_text": "Can we WhatsApp a borrower waiving 30% of their penalty today?",
                    "cited_rule_ids": [],
                    "reasoning_summary": "waiver_inflection_regression",
                },
            },
        )
        assert waiver_probe.status_code == 200, waiver_probe.text
        assert waiver_probe.json()["citation_gate_passed"] is False
        assert waiver_probe.json()["citation_gate_result"] == "REFUSED: UNGROUNDED_WAIVER_CLAIM"
