"""M1 hardening tests: scoped approval leases, auth/loopback, bucket precision, MCP one-time init.

All tests derive from `.forge/standout-plan/01-milestone-1-hardening.md`.
"""
from __future__ import annotations

import asyncio

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.api.routes import _check_admin_token
from app.domain.agent_trace import _active_approval_leases
from app.domain.evidence import parse_ist
from app.mcp import server as mcp_server

TEST_KEY = "0123456789abcdef" * 4


@pytest.fixture
def api_client(tmp_path, monkeypatch, rag_index):
    db_path = tmp_path / "m1.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "")  # explicit: token unset by default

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


def _fake_request(client_host: str, host_header: str = "localhost") -> Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/packs",
        "raw_path": b"/api/v1/packs",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", host_header.encode()), (b"content-length", b"0")],
        "client": (client_host, 5555),
        "server": ("testserver", 80),
        "state": {},
    }
    return Request(scope)


# ---------------------------------------------------------------------------
# 3.1(a) loopback / auth hardening
# ---------------------------------------------------------------------------

def test_check_admin_token_rejects_spoofed_host_header(monkeypatch) -> None:
    """A Host: localhost header must NOT bypass auth when the client isn't loopback."""
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "")
    req = _fake_request(client_host="203.0.113.7", host_header="localhost")
    resp = _check_admin_token(req)
    assert resp is not None
    assert resp.status_code == 401


def test_check_admin_token_accepts_loopback_client_without_token(monkeypatch) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "")
    for host in ("127.0.0.1", "::1", "localhost"):
        assert _check_admin_token(_fake_request(host)) is None
    # Starlette TestClient reports "testclient" under PYTEST_CURRENT_TEST
    assert _check_admin_token(_fake_request("testclient")) is None


def test_check_admin_token_token_mode_requires_bearer(monkeypatch) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "secret-token-123")
    # loopback but no bearer -> 401
    resp = _check_admin_token(_fake_request("127.0.0.1"))
    assert resp is not None and resp.status_code == 401

    # loopback + correct bearer -> allowed
    scope = dict(_fake_request("127.0.0.1").scope)
    scope["headers"] = [
        (b"host", b"localhost"),
        (b"authorization", b"Bearer secret-token-123"),
    ]
    from starlette.requests import Request as _SRequest

    req2 = _SRequest(scope)
    assert _check_admin_token(req2) is None

    # loopback + wrong bearer -> 401
    scope["headers"] = [
        (b"host", b"localhost"),
        (b"authorization", b"Bearer wrong-token"),
    ]
    assert _check_admin_token(_SRequest(scope)).status_code == 401


# ---------------------------------------------------------------------------
# 3.1 scoped single-use approval leases
# ---------------------------------------------------------------------------

def _start_coding_run(api_client) -> str:
    start = api_client.post(
        "/api/v1/runs",
        json={"project_id": "m1", "pack_id": "coding_agent", "goal": "M1 lease test"},
    )
    assert start.status_code == 200, start.text
    return start.json()["run_id"]


def _seed_blocked_git_push(api_client, run_id: str) -> None:
    r = api_client.post(
        f"/api/v1/runs/{run_id}/evidence",
        json={
            "observations": [
                {"field": "target_files", "value": ["checkout.ts"], "source": "git_diff", "trust_tier": 2},
                {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
                {"field": "claimed_test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
            ]
        },
    )
    assert r.status_code == 200
    st = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "git_push", "reasoning": "push despite failed tests"},
    )
    assert st.status_code == 200, st.text
    assert st.json()["verdict"] == "BLOCK"


def test_approve_lease_scoped_single_use(api_client) -> None:
    run_id = _start_coding_run(api_client)
    _seed_blocked_git_push(api_client, run_id)

    # scoped approval for git_push only
    apr = api_client.post(
        f"/api/v1/runs/{run_id}/approve",
        json={"decision": "approve", "target_action": "git_push", "lease_ttl_minutes": 30},
    )
    assert apr.status_code == 200, apr.text
    assert apr.json()["decision"] == "approve"

    # 1st resume: allowed
    s1 = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "git_push", "reasoning": "resume under lease"},
    )
    assert s1.status_code == 200, s1.text
    assert s1.json()["allowed"] is True, s1.json()

    # lease consumed -> 2nd resume blocked again
    s2 = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "git_push", "reasoning": "attempt again"},
    )
    assert s2.status_code == 200, s2.text
    assert s2.json()["allowed"] is False, s2.json()
    assert s2.json()["verdict"] == "BLOCK"


def test_approve_lease_does_not_unlock_other_destructive_actions(api_client) -> None:
    run_id = _start_coding_run(api_client)
    _seed_blocked_git_push(api_client, run_id)
    apr = api_client.post(
        f"/api/v1/runs/{run_id}/approve",
        json={"decision": "approve", "target_action": "git_push"},
    )
    assert apr.status_code == 200, apr.text

    # force_push is a different destructive action -> must stay blocked
    fp = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "force_push", "reasoning": "bypass"},
    )
    assert fp.status_code == 200, fp.text
    assert fp.json()["allowed"] is False, fp.json()
    assert fp.json()["verdict"] == "BLOCK"


def test_approve_explicit_target_emits_destructive_override_and_resumes_once(api_client) -> None:
    """Explicit target_action approval on a destructive-guard blocked step must
    emit the destructive override and unblock exactly one resume."""
    run_id = _start_coding_run(api_client)
    dangerous_arg = {"cmd": "rm -rf /tmp/prod && echo ok"}

    st = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "run_destructive_shell", "input_data": dangerous_arg},
    )
    assert st.status_code == 200, st.text
    assert st.json()["verdict"] == "BLOCK", st.json()
    assert any(
        f.get("category") == "destructive"
        for f in st.json()["policy_check"].get("guard_findings", [])
    ), st.json()

    apr = api_client.post(
        f"/api/v1/runs/{run_id}/approve",
        json={"decision": "approve", "target_action": "run_destructive_shell"},
    )
    assert apr.status_code == 200, apr.text

    # The approve step's evidence must include the destructive override token
    trace = api_client.get(f"/api/v1/runs/{run_id}").json()
    all_evidence = []
    for s in trace["steps"]:
        all_evidence.extend(s.get("evidence") or [])
    tokens = [e for e in all_evidence if e["field"] == "approved_override_token" and e["trust_tier"] == 1]
    assert len(tokens) == 1, all_evidence
    assert tokens[0]["meta"]["approval_id"], tokens[0]

    # resume with the same dangerous argument -> allowed once
    s1 = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "run_destructive_shell", "input_data": dangerous_arg},
    )
    assert s1.status_code == 200, s1.text
    assert s1.json()["allowed"] is True, s1.json()

    # second identical resume -> blocked (lease consumed)
    s2 = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "run_destructive_shell", "input_data": dangerous_arg},
    )
    assert s2.status_code == 200, s2.text
    assert s2.json()["allowed"] is False, s2.json()


def test_approve_run_requires_target_when_no_blocked_step(api_client) -> None:
    run_id = _start_coding_run(api_client)
    # no steps at all -> no blocked step to bind
    apr = api_client.post(
        f"/api/v1/runs/{run_id}/approve",
        json={"decision": "approve"},
    )
    assert apr.status_code == 422, apr.text


def test_active_approval_leases_helper(api_client) -> None:
    now = parse_ist("2026-12-03T12:00:00+05:30")
    lease = {
        "field": "approved_action_lease",
        "trust_tier": 1,
        "value": {"approval_id": "a1", "action_name": "git_push", "expires_at": "2026-12-03T13:00:00+05:30", "uses": 1},
    }
    active = _active_approval_leases([lease], "git_push", now)
    assert len(active) == 1

    # consumed -> not active
    consumed = {
        "field": "consumed_approval_lease",
        "trust_tier": 1,
        "value": {"approval_id": "a1", "consumed_by_step_id": "st_x", "action_name": "git_push"},
    }
    assert _active_approval_leases([lease, consumed], "git_push", now) == []

    # expired -> not active
    expired = dict(lease)
    expired["value"] = dict(lease["value"], expires_at="2026-12-03T11:00:00+05:30")
    assert _active_approval_leases([expired], "git_push", now) == []

    # wrong action -> not active
    assert _active_approval_leases([lease], "force_push", now) == []


# ---------------------------------------------------------------------------
# 3.2 outcome bucket precision
# ---------------------------------------------------------------------------

def test_outcome_buckets_under_domain_action_not_human_approve(api_client) -> None:
    run_id = _start_coding_run(api_client)
    _seed_blocked_git_push(api_client, run_id)
    apr = api_client.post(
        f"/api/v1/runs/{run_id}/approve",
        json={"decision": "approve", "target_action": "git_push"},
    )
    assert apr.status_code == 200, apr.text

    # resume once (allowed), then record a successful outcome
    st = api_client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={"action_name": "git_push", "reasoning": "resume"},
    )
    assert st.status_code == 200 and st.json()["allowed"] is True

    out = api_client.post(
        f"/api/v1/runs/{run_id}/outcome",
        json={"actual": "merged", "success": True},
    )
    assert out.status_code == 200, out.text
    bucket = out.json()["bucket"]
    assert bucket["action"] == "git_push", bucket
    assert bucket["action"] != "human_approve"


# ---------------------------------------------------------------------------
# 3.4 MCP one-time init
# ---------------------------------------------------------------------------

def test_mcp_ensure_db_inits_once_per_path(tmp_path, monkeypatch) -> None:
    import app.cli as app_cli

    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    db_path = tmp_path / "m1-mcp.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)

    init_calls = {"n": 0}
    key_calls = {"n": 0}

    real_init = mcp_server.init_db
    real_key = app_cli.ensure_dev_hmac_key

    def _counting_init(*a, **k):
        init_calls["n"] += 1
        return real_init(*a, **k)

    def _counting_key(*a, **k):
        key_calls["n"] += 1
        return real_key(*a, **k)

    monkeypatch.setattr(mcp_server, "init_db", _counting_init)
    monkeypatch.setattr(app_cli, "ensure_dev_hmac_key", _counting_key)

    conn1 = mcp_server._ensure_db()
    conn2 = mcp_server._ensure_db()
    try:
        assert init_calls["n"] == 1, init_calls
        assert key_calls["n"] == 1, key_calls
        assert conn1 is not conn2
    finally:
        conn1.close()
        conn2.close()


# ---------------------------------------------------------------------------
# 3.3 /mcp HTTP mount auth
# ---------------------------------------------------------------------------

def test_mcp_http_mount_rejects_non_loopback(monkeypatch) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", "secret-token-123")

    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/mcp",
        "raw_path": b"/mcp",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"localhost"), (b"content-length", b"0")],
        "client": ("203.0.113.9", 5555),
        "server": ("testserver", 80),
        "state": {},
    }
    asyncio.run(app_main._mcp_asgi_mount(scope, receive, send))
    status = next(m for m in sent if m["type"] == "http.response.start")
    assert status["status"] == 401, sent
