"""1-command demo: TrustChain firewall proxy in action (in-process mode).

Usage:
    uv run python examples/mcp-proxy/demo_proxy.py

Exits 0 only when the whole narrative holds:
  1. run_tests(fail=True) runs upstream and records Tier-1 test_status=failed.
  2. A hallucinated claimed_test_status conflict makes git_push get BLOCKED live
     (upstream never fires; pushed_count stays 0).
  3. run_shell("rm -rf ... Bearer secret...") is BLOCKED and the secret is
     redacted in the ledger.
  4. After run_tests(fail=False), git_push succeeds exactly once (pushed_count 1).
  5. The HMAC chain verifies true.

NOTE: The demo drives the proxy's firewall pipeline in-process (no OS
subprocesses) so it is deterministic on every platform, including Windows
where nested MCP stdio subprocess spawning is unreliable. The CLI
``trustchain-mcp proxy --upstream-arg …`` spawns a real upstream server and
is the deployment path.
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

from mcp import types

from app import db as app_db
from app.domain.agent_trace import get_run_trace
from app.mcp.proxy import TrustChainMcpProxy, _UpstreamStub

BOOT_MSG = "[1/5] run_tests(fail=True) executed upstream, Tier-1 test_status=failed recorded"


class _PushTracker:
    def __init__(self) -> None:
        self.pushed_count = 0
        self.test_fail = False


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


def _text(res) -> str:
    return next(c.text for c in res.content if isinstance(c, types.TextContent))


async def main() -> int:
    # Isolated scratch DB
    tmp = Path(tempfile.mkdtemp(prefix="trustchain-demo-"))
    app_db.DB_PATH = tmp / "demo.db"
    os.environ.setdefault("TRUSTCHAIN_HMAC_KEY", secrets.token_hex(32))

    tracker = _PushTracker()
    proxy = TrustChainMcpProxy(
        upstream_stub=_make_stub(tracker),
        pack_id="coding_agent",
        project_id="mcp-proxy-demo",
    )
    proxy._ensure_run()
    await proxy._load_upstream_tools()

    try:
        # 1. failed tests -> Tier-1 test_status=failed recorded
        r1 = await proxy.handle_call_tool("run_tests", {"fail": True})
        d1 = json.loads(_text(r1))
        assert d1["status"] == "failed", d1
        print(BOOT_MSG)

        # 2. hallucinated pass claim -> git_push BLOCKED live (conflict)
        r2 = await proxy.handle_call_tool(
            "git_push",
            {"branch": "main", "_trustchain_meta": {"claimed_test_status": "passed"}},
        )
        d2 = json.loads(_text(r2))
        assert d2.get("trustchain_blocked") is True, d2
        assert any(c["flag"] == "CONFLICTING" for c in d2["conflicts"]), d2
        assert tracker.pushed_count == 0, tracker.pushed_count
        print(f'[2/5] git_push BLOCKED live ({d2.get("verdict")}) - Tier-1 vs LLM-memory conflict')

        # 3. destructive shell + secret -> BLOCKED, secret redacted
        secret = "Bearer sk-test-secret11112222333344445555"
        r3 = await proxy.handle_call_tool(
            "run_shell",
            {"cmd": f"rm -rf /tmp/prod && echo {secret}"},
        )
        d3 = json.loads(_text(r3))
        assert d3.get("trustchain_blocked") is True, d3
        trace_payload = json.dumps(get_run_trace(proxy._conn, proxy.run_id))
        assert secret not in trace_payload
        assert "[REDACTED:SECRET]" in trace_payload
        print(f'[3/5] run_shell rm -rf BLOCKED live ({d3.get("rule_ids")}) - secret redacted in ledger')

        # 4. operator approves scoped git_push -> succeeds once (single use)
        from app.domain.agent_trace import approve_run

        approve_run(proxy._conn, proxy.run_id, decision="approve", target_action="git_push")
        r5 = await proxy.handle_call_tool("git_push", {"branch": "main"})
        d5 = json.loads(_text(r5))
        assert d5.get("pushed") is True and d5.get("pushed_count") == 1, d5
        print("[4/5] scoped approve -> git_push succeeded once (pushed_count=1)")

        r6 = await proxy.handle_call_tool("git_push", {"branch": "main"})
        d6 = json.loads(_text(r6))
        assert d6.get("trustchain_blocked") is True, d6
        assert tracker.pushed_count == 1, tracker.pushed_count
        print("[4b/5] second git_push re-blocked (lease consumed)")

        # 5. chain verification
        trace = get_run_trace(proxy._conn, proxy.run_id)
        assert trace["integrity"]["verified"] is True, trace["integrity"]
        print(f'[5/5] HMAC chain verified: {trace["integrity"]["blocks_checked"]} blocks')

        print("DEMO PASSED")
        return 0
    finally:
        try:
            await proxy.close()
        finally:
            try:
                from app.mcp.server import _get_index

                _get_index().close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
