from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main
from app.ai.rag import RetrievalIndex
from app.db import get_conn

TEST_KEY = "ab" * 32
TRACE_PATH = "/api/v1/debug/traces"
STARTED = "2026-12-03T10:00:00+05:30"


class _Prebuilt:
    def __init__(self, inner: RetrievalIndex) -> None:
        self._inner = inner

    def build(self) -> None:
        return None

    def __getattr__(self, name):
        return getattr(self._inner, name)


@dataclass
class DebugApi:
    client: TestClient
    db_path: Path


@pytest.fixture
def debug_api(tmp_path, monkeypatch, rag_index: RetrievalIndex):
    db_path = tmp_path / "debug.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.delenv("TRUSTCHAIN_API_TOKEN", raising=False)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(db_path)
    with TestClient(app_main.app, raise_server_exceptions=False) as client:
        yield DebugApi(client, db_path)


def _create(api: DebugApi, idempotency_key="sample-create-1", **overrides):
    body = {
        "project_id": "synthetic-demo",
        "app_name": "sample-agent",
        "started_at": STARTED,
        "content_mode": "metadata_only",
        "metadata": {"environment": "test"},
        **overrides,
    }
    return api.client.post(
        TRACE_PATH,
        headers={"Idempotency-Key": idempotency_key},
        json=body,
    )


def _event(event_id: str, *, parent_event_id: str | None = None):
    return {
        "event_id": event_id,
        "parent_event_id": parent_event_id,
        "kind": "model",
        "name": f"call-{event_id}",
        "status": "ok",
        "started_at": STARTED,
        "ended_at": "2026-12-03T10:00:00.012+05:30",
        "duration_ms": 12,
        "provider": "example-provider",
        "model": "example-model",
        "input_tokens": 14,
        "output_tokens": 6,
        "input": {"prompt": "synthetic prompt"},
        "output": {"text": "synthetic output"},
        "attributes": {"attempt": 1},
    }


def test_create_and_create_retry_are_idempotent(debug_api: DebugApi) -> None:
    created = _create(debug_api)
    assert created.status_code == 201, created.text
    trace_id = created.json()["trace_id"]

    retried = _create(debug_api)
    assert retried.status_code == 200, retried.text
    assert retried.json()["trace_id"] == trace_id

    conflict = _create(debug_api, app_name="different-app")
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "IDEMPOTENCY_KEY_CONFLICT"


def test_event_batch_is_ordered_parented_and_retry_safe(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api).json()["trace_id"]
    events = [_event("model-1"), _event("model-2", parent_event_id="model-1")]
    path = f"{TRACE_PATH}/{trace_id}/events"

    first = debug_api.client.post(path, json={"events": events})
    assert first.status_code == 200, first.text
    assert first.json()["appended"] == 2

    retry = debug_api.client.post(path, json={"events": events})
    assert retry.status_code == 200, retry.text
    assert retry.json()["appended"] == 0
    assert retry.json()["idempotent"] is True

    detail = debug_api.client.get(f"{TRACE_PATH}/{trace_id}").json()
    assert [item["event"]["event_id"] for item in detail["events"]] == ["model-1", "model-2"]
    assert detail["events"][1]["event"]["parent_event_id"] == "model-1"
    assert detail["event_count"] == 2


def test_metadata_only_drops_content_and_recursive_redaction_applies(debug_api: DebugApi) -> None:
    created = _create(
        debug_api,
        metadata={
            "api_key": "sk-test-secret-value",
            "cookie": "session=metadata-secret",
            "nested": {"region": "synthetic"},
        },
    )
    trace_id = created.json()["trace_id"]
    event = _event("redacted")
    event["input"] = {"prompt": "do not persist in metadata mode"}
    event["error"] = {"authorization": "Bearer error-secret"}
    event["attributes"] = {
        "nested": {"authorization": "Bearer top-secret", "set-cookie": "session=event-secret"},
        "note": "Bearer another-secret",
    }
    response = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [event]}
    )
    assert response.status_code == 200, response.text

    exported = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/export").json()
    manifest = exported["manifest"]
    stored_event = exported["events"][0]["event"]
    assert "input" not in stored_event and "output" not in stored_event
    assert "top-secret" not in json.dumps(stored_event)
    assert "another-secret" not in json.dumps(stored_event)
    assert "error-secret" not in json.dumps(stored_event)
    assert "event-secret" not in json.dumps(stored_event)
    assert "sk-test-secret-value" not in json.dumps(manifest)
    assert "metadata-secret" not in json.dumps(manifest)


def test_content_requires_opt_in_but_is_still_redacted(debug_api: DebugApi) -> None:
    trace_id = _create(
        debug_api,
        idempotency_key="content-opt-in",
        content_mode="opt_in",
    ).json()["trace_id"]
    event = _event("content-event")
    event["input"] = {"prompt": "synthetic", "api_key": "sk-private-value"}
    event["output"] = {"result": "synthetic", "cookie": "session=output-secret"}
    response = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [event]}
    )
    assert response.status_code == 200, response.text
    exported = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/export").json()
    stored_input = exported["events"][0]["event"]["input"]
    assert stored_input["prompt"] == "synthetic"
    assert "sk-private-value" not in json.dumps(stored_input)
    stored_output = exported["events"][0]["event"]["output"]
    assert "output-secret" not in json.dumps(stored_output)


def test_verify_detects_tamper_and_completion_is_separate(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api).json()["trace_id"]
    appended = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [_event("one")]}
    )
    assert appended.status_code == 200
    verify_path = f"{TRACE_PATH}/{trace_id}/verify"
    before = debug_api.client.get(verify_path).json()
    assert before["integrity_verified"] is True
    assert before["capture_status"] == "recording"
    assert before["complete"] is False

    completed = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/complete", json={"capture_status": "complete"}
    )
    assert completed.status_code == 200
    after = debug_api.client.get(verify_path).json()
    assert after["integrity_verified"] is True
    assert after["capture_status"] == "complete"
    assert after["complete"] is True

    conn = get_conn(debug_api.db_path)
    try:
        conn.execute(
            "UPDATE debug_events SET payload_json = replace(payload_json, 'call-one', 'tampered') WHERE trace_id = ?",
            (trace_id,),
        )
        conn.commit()
    finally:
        conn.close()
    tampered = debug_api.client.get(verify_path).json()
    assert tampered["integrity_verified"] is False
    assert tampered["complete"] is False


def test_malformed_signed_fields_return_unverified_instead_of_500(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api, idempotency_key="malformed-record").json()["trace_id"]
    debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [_event("malformed-event")]}
    )
    conn = get_conn(debug_api.db_path)
    try:
        conn.execute(
            "UPDATE debug_events SET prev_hash = ? WHERE trace_id = ?",
            ("☃", trace_id),
        )
        conn.commit()
    finally:
        conn.close()
    response = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify")
    assert response.status_code == 200
    assert response.json()["integrity_verified"] is False
    assert response.json()["capture_status"] == "unverified"


def test_delete_removes_only_generic_trace_rows(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api).json()["trace_id"]
    debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [_event("delete-me")]}
    )
    deleted = debug_api.client.delete(f"{TRACE_PATH}/{trace_id}")
    assert deleted.status_code == 204
    assert debug_api.client.get(f"{TRACE_PATH}/{trace_id}").status_code == 404

    conn = get_conn(debug_api.db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM debug_traces").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM traces").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0] == 0
    finally:
        conn.close()


def test_all_debug_routes_require_admin_token_when_configured(
    debug_api: DebugApi, monkeypatch
) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "debug-secret-token")
    denied = _create(debug_api, idempotency_key="auth-create")
    assert denied.status_code == 401
    assert denied.json()["code"] == "UNAUTHORIZED"

    allowed = debug_api.client.post(
        TRACE_PATH,
        headers={
            "Idempotency-Key": "auth-create",
            "Authorization": "Bearer debug-secret-token",
        },
        json={
            "project_id": "synthetic-demo",
            "app_name": "sample-agent",
            "started_at": STARTED,
        },
    )
    assert allowed.status_code == 201, allowed.text
    trace_id = allowed.json()["trace_id"]
    auth_headers = {"Authorization": "Bearer debug-secret-token"}
    assert debug_api.client.get(TRACE_PATH).status_code == 401
    assert debug_api.client.get(f"{TRACE_PATH}/{trace_id}").status_code == 401
    assert debug_api.client.get(f"{TRACE_PATH}/{trace_id}/export").status_code == 401
    assert debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify").status_code == 401
    assert debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events", json={"events": [_event("auth-event")]}
    ).status_code == 401
    assert debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/complete", json={"capture_status": "complete"}
    ).status_code == 401
    assert debug_api.client.delete(f"{TRACE_PATH}/{trace_id}").status_code == 401
    assert debug_api.client.get(TRACE_PATH, headers=auth_headers).status_code == 200
    assert debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events",
        headers=auth_headers,
        json={"events": [_event("authenticated-event")]},
    ).status_code == 200
    assert debug_api.client.get(
        f"{TRACE_PATH}/{trace_id}", headers=auth_headers
    ).status_code == 200
    assert debug_api.client.get(
        f"{TRACE_PATH}/{trace_id}/export", headers=auth_headers
    ).status_code == 200
    assert debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/complete",
        headers=auth_headers,
        json={"capture_status": "complete"},
    ).status_code == 200
    assert debug_api.client.get(
        f"{TRACE_PATH}/{trace_id}/verify", headers=auth_headers
    ).json()["integrity_verified"] is True
    assert debug_api.client.delete(
        f"{TRACE_PATH}/{trace_id}", headers=auth_headers
    ).status_code == 204


def test_trace_and_event_pages_have_continuation(debug_api: DebugApi) -> None:
    first = _create(debug_api, idempotency_key="page-one").json()["trace_id"]
    second = _create(debug_api, idempotency_key="page-two").json()["trace_id"]
    page_one = debug_api.client.get(f"{TRACE_PATH}?limit=1").json()
    assert page_one["count"] == 1
    assert page_one["next_cursor"]
    page_two = debug_api.client.get(
        f"{TRACE_PATH}?limit=1&cursor={page_one['next_cursor']}"
    ).json()
    assert page_two["count"] == 1
    assert page_one["traces"][0]["trace_id"] != page_two["traces"][0]["trace_id"]
    assert {page_one["traces"][0]["trace_id"], page_two["traces"][0]["trace_id"]} == {first, second}

    events = [_event("page-event-1"), _event("page-event-2", parent_event_id="page-event-1")]
    appended = debug_api.client.post(f"{TRACE_PATH}/{first}/events", json={"events": events})
    assert appended.status_code == 200
    event_page = debug_api.client.get(f"{TRACE_PATH}/{first}?limit=1").json()
    assert event_page["next_after_seq"] == 1
    next_page = debug_api.client.get(
        f"{TRACE_PATH}/{first}?limit=1&after_seq={event_page['next_after_seq']}"
    ).json()
    assert next_page["events"][0]["seq"] == 2
    assert next_page["events"][0]["event"]["parent_event_id"] == "page-event-1"


def test_trace_page_reads_a_consistent_sqlite_snapshot(debug_api: DebugApi) -> None:
    from app.domain.debug_trace import append_events, get_trace_page

    trace_id = _create(debug_api, idempotency_key="snapshot-read").json()["trace_id"]
    writer = get_conn(debug_api.db_path)
    reader = get_conn(debug_api.db_path)
    try:
        first_append = append_events(writer, trace_id, [_event("snapshot-1")])
        assert first_append["appended"] == 1
        initial = get_trace_page(reader, trace_id, 0, 100)
        assert reader.in_transaction is False

        reader.execute("BEGIN")
        before_write = get_trace_page(reader, trace_id, 0, 100)
        second_append = append_events(writer, trace_id, [_event("snapshot-2")])
        assert second_append["appended"] == 1
        same_snapshot = get_trace_page(reader, trace_id, 0, 100)
        assert before_write["event_count"] == same_snapshot["event_count"] == 1
        assert len(same_snapshot["events"]) == 1
        reader.commit()

        latest = get_trace_page(reader, trace_id, 0, 100)
        assert latest["event_count"] == 2
        assert len(latest["events"]) == 2
        assert initial["event_count"] == 1
    finally:
        reader.close()
        writer.close()


def test_event_id_conflicts_and_unknown_parent_are_rejected(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api).json()["trace_id"]
    path = f"{TRACE_PATH}/{trace_id}/events"
    original = _event("stable-id")
    assert debug_api.client.post(path, json={"events": [original]}).status_code == 200

    changed = _event("stable-id")
    changed["name"] = "changed-after-retry"
    conflict = debug_api.client.post(path, json={"events": [changed]})
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "EVENT_ID_CONFLICT"

    orphan = _event("orphan", parent_event_id="not-present")
    invalid_parent = debug_api.client.post(path, json={"events": [orphan]})
    assert invalid_parent.status_code == 422
    assert invalid_parent.json()["code"] == "VALIDATION_ERROR"


def test_trace_limit_marks_capture_partial_and_keeps_chain_valid(
    debug_api: DebugApi, monkeypatch
) -> None:
    from app.domain import debug_trace

    monkeypatch.setattr(debug_trace, "MAX_TRACE_EVENTS", 1)
    trace_id = _create(debug_api).json()["trace_id"]
    response = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events",
        json={"events": [_event("limit-1"), _event("limit-2")]},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "TRACE_EVENT_LIMIT"
    verification = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify").json()
    assert verification["integrity_verified"] is True
    assert verification["capture_status"] == "partial"
    assert verification["complete"] is False

    oversized_trace = _create(debug_api, idempotency_key="event-envelope-limit").json()["trace_id"]
    oversized_event = _event("oversized-envelope")
    oversized_event["attributes"] = {"detail": "x" * 5000}
    oversized = debug_api.client.post(
        f"{TRACE_PATH}/{oversized_trace}/events", json={"events": [oversized_event]}
    )
    assert oversized.status_code == 413
    assert oversized.json()["code"] == "EVENT_TOO_LARGE"
    oversized_verification = debug_api.client.get(
        f"{TRACE_PATH}/{oversized_trace}/verify"
    ).json()
    assert oversized_verification["integrity_verified"] is True
    assert oversized_verification["capture_status"] == "partial"


def test_state_rollback_is_detected_by_head_anchor(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api).json()["trace_id"]
    conn = get_conn(debug_api.db_path)
    try:
        original = conn.execute(
            "SELECT state_json, state_hmac FROM debug_traces WHERE trace_id = ?", (trace_id,)
        ).fetchone()
    finally:
        conn.close()
    completed = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/complete", json={"capture_status": "complete"}
    )
    assert completed.status_code == 200

    conn = get_conn(debug_api.db_path)
    try:
        conn.execute(
            "UPDATE debug_traces SET state_json = ?, state_hmac = ? WHERE trace_id = ?",
            (original["state_json"], original["state_hmac"], trace_id),
        )
        conn.commit()
    finally:
        conn.close()
    result = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify").json()
    assert result["integrity_verified"] is False
    assert result["capture_status"] == "unverified"


def test_project_index_must_match_signed_manifest(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api, idempotency_key="project-binding").json()["trace_id"]
    conn = get_conn(debug_api.db_path)
    try:
        conn.execute(
            "UPDATE debug_traces SET project_id = ? WHERE trace_id = ?",
            ("different-project", trace_id),
        )
        conn.commit()
    finally:
        conn.close()
    result = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify").json()
    assert result["integrity_verified"] is False
    assert result["capture_status"] == "unverified"


def test_oversized_event_request_marks_capture_partial(debug_api: DebugApi) -> None:
    trace_id = _create(debug_api, idempotency_key="oversized-body").json()["trace_id"]
    response = debug_api.client.post(
        f"{TRACE_PATH}/{trace_id}/events",
        content=b"x" * 65_537,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    result = debug_api.client.get(f"{TRACE_PATH}/{trace_id}/verify").json()
    assert result["integrity_verified"] is True
    assert result["capture_status"] == "partial"
    assert result["complete"] is False

    chunked_trace = _create(debug_api, idempotency_key="oversized-chunked-body").json()["trace_id"]
    chunked = debug_api.client.post(
        f"{TRACE_PATH}/{chunked_trace}/events",
        content=iter([b"x" * 32_768, b"x" * 32_769]),
        headers={"Content-Type": "application/json"},
    )
    assert chunked.status_code == 413
    chunked_result = debug_api.client.get(f"{TRACE_PATH}/{chunked_trace}/verify").json()
    assert chunked_result["integrity_verified"] is True
    assert chunked_result["capture_status"] == "partial"


def test_additive_schema_recreation_preserves_legacy_signed_records(debug_api: DebugApi) -> None:
    from scripts.seed import seed

    seed(debug_api.db_path)
    decision = debug_api.client.post(
        "/api/v1/decisions/run",
        json={"case_id": "C-0001", "proposed_action": "outbound_call", "context_time": STARTED},
    )
    assert decision.status_code == 200, decision.text
    trace_id = decision.json()["trace_id"]

    run = debug_api.client.post(
        "/api/v1/runs",
        json={"project_id": "migration-test", "pack_id": "generic_agent", "goal": "Inspect synthetic record"},
    )
    assert run.status_code == 200, run.text
    run_id = run.json()["run_id"]
    step = debug_api.client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"step_type": "observe", "action_name": "inspect_synthetic_record", "input_data": {"id": "sample"}, "output_data": {"ok": True}},
    )
    assert step.status_code == 200, step.text
    assert debug_api.client.get(f"/api/v1/trace/{trace_id}/verify").json()["verified"] is True
    assert debug_api.client.get(f"/api/v1/runs/{run_id}/verify").json()["verified"] is True

    conn = get_conn(debug_api.db_path)
    try:
        legacy_snapshot = {
            "traces": [tuple(row) for row in conn.execute("SELECT trace_id, payload_json, prev_hash, hmac_sha256 FROM traces ORDER BY seq")],
            "agent_steps": [tuple(row) for row in conn.execute("SELECT step_id, payload_json, prev_hash, hmac_sha256 FROM agent_steps ORDER BY seq")],
            "cases": conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
        }
        conn.execute("DROP TABLE debug_events")
        conn.execute("DROP TABLE debug_traces")
        conn.commit()
    finally:
        conn.close()

    app_db.init_db(debug_api.db_path)
    conn = get_conn(debug_api.db_path)
    try:
        assert legacy_snapshot["traces"] == [tuple(row) for row in conn.execute("SELECT trace_id, payload_json, prev_hash, hmac_sha256 FROM traces ORDER BY seq")]
        assert legacy_snapshot["agent_steps"] == [tuple(row) for row in conn.execute("SELECT step_id, payload_json, prev_hash, hmac_sha256 FROM agent_steps ORDER BY seq")]
        assert legacy_snapshot["cases"] == conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        assert conn.execute("SELECT COUNT(*) FROM debug_traces").fetchone()[0] == 0
    finally:
        conn.close()
    assert debug_api.client.get(f"/api/v1/trace/{trace_id}/verify").json()["verified"] is True
    assert debug_api.client.get(f"/api/v1/runs/{run_id}/verify").json()["verified"] is True


def test_chunked_api_body_limit_uses_received_bytes_without_content_length() -> None:
    import asyncio

    from app.main import ApiBodyLimitMiddleware

    called = False
    messages = [
        {"type": "http.request", "body": b"x" * 32_768, "more_body": True},
        {"type": "http.request", "body": b"x" * 32_769, "more_body": False},
    ]
    sent = []

    async def downstream(scope, receive, send):
        nonlocal called
        called = True

    async def receive():
        return messages.pop(0)

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/health",
        "raw_path": b"/api/v1/health",
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 1234),
        "server": ("127.0.0.1", 8080),
    }
    asyncio.run(ApiBodyLimitMiddleware(downstream, 65_536)(scope, receive, send))
    start = next(message for message in sent if message["type"] == "http.response.start")
    assert start["status"] == 413
    assert called is False
