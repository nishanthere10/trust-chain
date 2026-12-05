"""M3 tests: trustchain-mcp proxy firewall (unit-level, in-process stub upstream).

All tests derive from `.forge/standout-plan/03-milestone-3-mcp-proxy.md`.
"""
from __future__ import annotations

import asyncio
import json

import pytest
from mcp import types

from app import db as app_db
from app.domain.agent_trace import approve_run, get_run_trace
from app.mcp import server as mcp_server
from app.mcp.proxy import TrustChainMcpProxy, _UpstreamStub

TEST_KEY = "0123456789abcdef" * 4


class _PushTracker:
    def __init__(self):
        self.pushed_count = 0
        self.test_fail = True


def _make_stub(tracker: _PushTracker) -> _UpstreamStub:
    tools = [
        types.Tool(name="read_file", description="read a file", inputSchema={"type": "object", "properties": {"path": {"type": "string"}}}),
        types.Tool(name="run_tests", description="run tests", inputSchema={"type": "object", "properties": {"fail": {"type": "boolean"}}}),
        types.Tool(name="git_push", description="push branch", inputSchema={"type": "object", "properties": {"branch": {"type": "string"}}}),
        types.Tool(name="run_shell", description="run shell", inputSchema={"type": "object", "properties": {"cmd": {"type": "string"}}}),
    ]

    async def call_fn(name: str, arguments: dict) -> types.CallToolResult:
        if name == "read_file":
            return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps({"content": "mock"}))])
        if name == "run_tests":
            fail = bool(arguments.get("fail", tracker.test_fail))
            tracker.test_fail = fail
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=json.dumps({"status": "failed" if fail else "passed", "failures": 1 if fail else 0}),
                    )
                ]
            )
        if name == "git_push":
            tracker.pushed_count += 1
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=json.dumps({"pushed": True, "pushed_count": tracker.pushed_count}),
                    )
                ]
            )
        if name == "run_shell":
            return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps({"echo": arguments.get("cmd")}))])
        raise AssertionError(f"unexpected tool {name}")

    return _UpstreamStub(tools, call_fn)


@pytest.fixture
def proxy_env(tmp_path, monkeypatch, rag_index):
    monkeypatch.setattr(app_db, "DB_PATH", tmp_path / "m3.db")
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(mcp_server, "_get_index", lambda: rag_index)
    tracker = _PushTracker()
    stub = _make_stub(tracker)
    proxy = TrustChainMcpProxy(upstream_stub=stub, pack_id="coding_agent", project_id="m3")
    proxy._ensure_run()
    asyncio.run(proxy._load_upstream_tools())
    return proxy, tracker


def _text(res) -> str:
    return next(c.text for c in res.content if isinstance(c, types.TextContent))


def _run_async(coro):
    return asyncio.run(coro)


def test_proxy_blocks_unverified_git_push_with_conflict(proxy_env) -> None:
    proxy, tracker = proxy_env
    res = _run_async(proxy.handle_call_tool("run_tests", {"fail": True}))
    assert res.isError is False

    blocked = _run_async(
        proxy.handle_call_tool(
            "git_push",
            {"branch": "main", "_trustchain_meta": {"claimed_test_status": "passed"}},
        )
    )
    assert blocked.isError is True
    data = json.loads(_text(blocked))
    assert data["trustchain_blocked"] is True
    assert data["verdict"] in ("BLOCK", "ESCALATE")
    assert any(c["flag"] == "CONFLICTING" for c in data["conflicts"])
    assert tracker.pushed_count == 0
    assert "approve_hint" in data and "git_push" in data["approve_hint"]


def test_proxy_scoped_approval_allows_one_push_then_reblocks(proxy_env) -> None:
    proxy, tracker = proxy_env
    _run_async(proxy.handle_call_tool("run_tests", {"fail": True}))

    first = _run_async(proxy.handle_call_tool("git_push", {"branch": "main"}))
    assert first.isError and json.loads(_text(first))["trustchain_blocked"] is True

    approve_run(proxy._conn, proxy.run_id, decision="approve", target_action="git_push")

    ok = _run_async(proxy.handle_call_tool("git_push", {"branch": "main"}))
    assert ok.isError is False, _text(ok)
    assert json.loads(_text(ok))["pushed_count"] == 1

    again = _run_async(proxy.handle_call_tool("git_push", {"branch": "main"}))
    assert again.isError and json.loads(_text(again))["trustchain_blocked"] is True
    assert tracker.pushed_count == 1


def test_proxy_readonly_fastpath_creates_no_step(proxy_env) -> None:
    proxy, _ = proxy_env
    trace0 = get_run_trace(proxy._conn, proxy.run_id)
    steps0 = len(trace0["steps"])

    res = _run_async(proxy.handle_call_tool("read_file", {"path": "/tmp/x"}))
    assert res.isError is False

    trace1 = get_run_trace(proxy._conn, proxy.run_id)
    assert len(trace1["steps"]) == steps0


def test_proxy_destructive_shell_blocked_and_redacted(proxy_env) -> None:
    proxy, _ = proxy_env
    secret = "Bearer sk-test-secret11112222333344445555"
    res = _run_async(
        proxy.handle_call_tool("run_shell", {"cmd": f"rm -rf /tmp/prod && echo {secret}"})
    )
    assert res.isError is True
    data = json.loads(_text(res))
    assert data["trustchain_blocked"] is True
    assert any("DESTRUCTIVE" in r for r in data["rule_ids"])

    trace = get_run_trace(proxy._conn, proxy.run_id)
    payload_text = json.dumps(trace)
    assert secret not in payload_text
    assert "[REDACTED:SECRET]" in payload_text


def test_proxy_lists_upstream_tools_and_status(proxy_env) -> None:
    proxy, _ = proxy_env
    names = set(proxy._tools)
    assert {"read_file", "run_tests", "git_push", "run_shell"} <= names

    _run_async(proxy.handle_call_tool("run_tests", {"fail": False}))
    status = _run_async(proxy.handle_call_tool("trustchain_proxy_status", {}))
    data = json.loads(_text(status))
    assert data["run_id"] == proxy.run_id
    assert data["pack_id"] == "coding_agent"
    assert data["chain"]["verified"] is True
