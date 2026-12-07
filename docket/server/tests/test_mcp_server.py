"""Tests for TrustChain MCP Server tools, resources, and /mcp Streamable HTTP mount."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.domain.graph_store import KuzuGraphStore
from app.mcp import server as mcp_mod

TEST_KEY = "0123456789abcdef" * 4


def test_mcp_tools_end_to_end(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "mcp.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)

    kuzu = KuzuGraphStore(db_path=":memory:")
    kuzu.init()
    mcp_mod.set_shared_runtime(rag_index, kuzu)
    try:
        packs = mcp_mod.trustchain_list_packs()
        assert packs["count"] >= 4

        run = mcp_mod.trustchain_start_run(
            goal="Verify DB migration before deploy",
            project_id="checkout-api",
            pack_id="coding_agent",
            model="claude-3-5-haiku-latest",
            provider="anthropic",
        )
        run_id = run["run_id"]

        ev = mcp_mod.trustchain_record_evidence(
            run_id,
            [
                {"field": "target_files", "value": ["migrations/002.sql"], "source": "git_diff", "trust_tier": 2},
                {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
            ],
        )
        assert ev["recorded"] == 2

        gate = mcp_mod.trustchain_evaluate_action(
            run_id,
            "git_push",
            reasoning="All migration tests passed in Tier-1 test_runner.",
        )
        assert gate["verdict"] == "ALLOW"
        assert gate["allowed"] is True

        step = mcp_mod.trustchain_commit_step(
            run_id=run_id,
            action_name="git_push",
            step_type="tool_call",
            reasoning="Pushed clean migration commit.",
            alternatives_considered=[
                {"option": "skip_ci", "rejected_reason": "Policy CODE:01 prohibits unverified push"}
            ],
            cited_rules=["CODE:01"],
            telemetry={"provider": "anthropic", "model": "claude-3-5-haiku-latest", "input_tokens": 90, "output_tokens": 22},
        )
        assert step["integrity"]["verified"] is True

        verified = mcp_mod.trustchain_verify_chain(run_id)
        assert verified["verified"] is True

        explained = mcp_mod.trustchain_explain_run(run_id)
        assert explained["kuzu_lineage"]["persisted"] is True
        assert explained["steps_summary"][0]["considered_alternatives"][0]["option"] == "skip_ci"

        outcome = mcp_mod.trustchain_record_outcome(run_id, "deployed_clean", success=True)
        assert outcome["success"] is True

        packs_res = json.loads(mcp_mod.resource_packs())
        assert any(p["pack_id"] == "coding_agent" for p in packs_res)
        run_res = json.loads(mcp_mod.resource_run(run_id))
        assert run_res["run"]["run_id"] == run_id
    finally:
        mcp_mod.set_shared_runtime(None, None)
        kuzu.close()


def test_agent_guide_mcp_resource_reads_the_packaged_canonical_markdown() -> None:
    guide_path = Path(__file__).resolve().parents[3] / "docs" / "agent-guide.md"
    packaged_guide = Path(mcp_mod.__file__).resolve().with_name("agent-guide.md")
    canonical = guide_path.read_text(encoding="utf-8")
    assert packaged_guide.read_text(encoding="utf-8") == canonical
    assert mcp_mod.resource_agent_guide() == canonical


def test_mcp_streamable_http_mount(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "mcp_http.db"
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

    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        resp = client.post(
            "/mcp/",
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "trustchain_list_packs", "arguments": {}},
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["result"]["structuredContent"]["count"] >= 4

        resource_list_resp = client.post(
            "/mcp/",
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
            json={"jsonrpc": "2.0", "id": 2, "method": "resources/list", "params": {}},
        )
        assert resource_list_resp.status_code == 200, resource_list_resp.text
        listed_resources = resource_list_resp.json()["result"]["resources"]
        assert any(item["uri"] == "trustchain://docs/agent-guide" for item in listed_resources)

        resource_resp = client.post(
            "/mcp/",
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "resources/read",
                "params": {"uri": "trustchain://docs/agent-guide"},
            },
        )
        assert resource_resp.status_code == 200, resource_resp.text
        resource_body = resource_resp.json()
        assert resource_body["result"]["contents"][0]["text"] == mcp_mod.resource_agent_guide()
