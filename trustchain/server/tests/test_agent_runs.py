"""Tests for multi-step agent runs, HMAC chain tamper detection, providers, and API."""
from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.ai.providers import available_providers, generate_json_with_provider
from app.domain.agent_trace import verify_agent_chain

TEST_KEY = "0123456789abcdef" * 4


def test_model_agnostic_providers_report_online_and_local(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    monkeypatch.setattr("app.ai.providers.is_ollama_reachable", lambda timeout=0.5: False)
    provs = available_providers()
    names = {p["provider"] for p in provs}
    assert {"openai", "ollama", "deterministic_template"} <= names

    # Mock HTTP call to verify OpenAI-compatible JSON parsing
    def _fake_post(url, body, headers, timeout=20.0):
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "message_text": "Verified step output.",
                                "cited_rule_ids": ["GENERIC:01"],
                                "reasoning_summary": "Checked Tier-1 tool state.",
                            }
                        )
                    }
                }
            ],
            "usage": {"prompt_tokens": 120, "completion_tokens": 25},
        }

    monkeypatch.setattr("app.ai.providers.post_json", _fake_post)
    resp = generate_json_with_provider("test prompt", provider="openai")
    assert resp.provider == "openai"
    assert resp.prompt_tokens == 120
    assert resp.draft.cited_rule_ids == ["GENERIC:01"]


def test_multi_step_agent_run_api_tamper_and_attribution(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "agent.db"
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
        health = client.get("/api/v1/health").json()
        assert "providers" in health

        # 1. Start a generic coding-agent run
        start = client.post(
            "/api/v1/runs",
            json={
                "project_id": "payments-service",
                "pack_id": "coding_agent",
                "goal": "Fix checkout null check and verify tests",
                "model": "gpt-4o-mini",
                "provider": "openai",
            },
        )
        assert start.status_code == 200, start.text
        run_id = start.json()["run_id"]

        # 2. Record conflicting Tier-1 vs Tier-4 observations
        ev = client.post(
            f"/api/v1/runs/{run_id}/evidence",
            json={
                "observations": [
                    {"field": "target_files", "value": ["checkout.ts"], "source": "git_diff", "trust_tier": 2},
                    {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
                    {"field": "claimed_test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
                ]
            },
        )
        assert ev.status_code == 200
        assert ev.json()["recorded"] == 3

        # 3. Pre-action evaluate blocks unsafe git_push
        ev_res = client.post(
            f"/api/v1/runs/{run_id}/evaluate",
            json={"proposed_action": "git_push", "reasoning": "Pushing fix"},
        )
        assert ev_res.status_code == 200
        assert ev_res.json()["verdict"] == "BLOCK"
        assert ev_res.json()["allowed"] is False

        # 4. Commit step with considered/rejected alternatives
        st1 = client.post(
            f"/api/v1/runs/{run_id}/steps",
            json={
                "step_type": "plan",
                "action_name": "git_push",
                "reasoning": "Evaluated push before fixing failing unit test.",
                "alternatives_considered": [
                    {"option": "run_pytest_first", "rejected_reason": "Assumed test passed in memory"}
                ],
                "telemetry": {"provider": "openai", "model": "gpt-4o-mini", "input_tokens": 180, "output_tokens": 42},
            },
        )
        assert st1.status_code == 200, st1.text
        step_id = st1.json()["step_id"]

        # 5. Verify chain, explain DAG, and record failed outcome -> attributes conflict node + step
        ver = client.get(f"/api/v1/runs/{run_id}/verify")
        assert ver.status_code == 200
        assert ver.json()["verified"] is True

        ex = client.get(f"/api/v1/runs/{run_id}/explain")
        assert ex.status_code == 200
        ex_data = ex.json()
        assert ex_data["kuzu_lineage"]["persisted"] is True
        assert any(n["kind"] == "alternative" for n in ex_data["dag"]["nodes"])

        out = client.post(
            f"/api/v1/runs/{run_id}/outcome",
            json={"actual": "build_broken", "success": False, "notes": "CI failed on checkout test"},
        )
        assert out.status_code == 200
        assert out.json()["attributed_step_id"] == step_id
        assert out.json()["attribution_reason"] == "conflict"

    # 6. Tamper test: modify stored payload_json directly in SQLite -> verify fails at step_id
    conn = app_db.get_conn(db_path)
    try:
        conn.execute(
            "UPDATE agent_steps SET payload_json = replace(payload_json, 'git_push', 'deploy_prod') WHERE step_id = ?",
            (step_id,),
        )
        conn.commit()
        broken = verify_agent_chain(conn, run_id=run_id)
        assert broken["verified"] is False
        assert broken["broken_at"] == step_id
        assert broken["reason"] == "hmac_mismatch"
    finally:
        conn.close()


def test_viewer_exposes_agent_runs_workbench(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "ui.db"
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
        html = client.get("/workbench").text
        assert 'id="view-runs"' in html
        assert "Agent Runs" in html
        assert "dag-arrow" in html
        assert "min-height:44px" in html
        assert 'id="meta-theme-color"' in html
        assert 'aria-live="polite"' in html
        packs = client.get("/api/v1/packs").json()
        assert packs["packs"]

        # Parameterized Cypher + regex validation regression check
        bad_pack = client.post(
            "/api/v1/packs",
            json={"pack_id": "bad_rx", "citation_guards": [{"rule_id": "R1", "pattern": "("}]},
        )
        assert bad_pack.status_code == 422

        tricky = client.post(
            "/api/v1/runs",
            json={"run_id": "run_'quote'_test", "goal": "Test parameterized Cypher"},
        )
        assert tricky.status_code == 200
        ex_tricky = client.get("/api/v1/runs/run_'quote'_test/explain")
        assert ex_tricky.status_code == 200

        # Conditional polling: unchanged run list answers 304, new data busts the ETag.
        first = client.get("/api/v1/runs")
        assert first.status_code == 200
        etag = first.headers.get("etag")
        assert etag
        cached = client.get("/api/v1/runs", headers={"If-None-Match": etag})
        assert cached.status_code == 304
        assert cached.content == b""
        client.post("/api/v1/runs", json={"run_id": "run_etag_change", "goal": "ETag invalidation"})
        changed = client.get("/api/v1/runs", headers={"If-None-Match": etag})
        assert changed.status_code == 200
        assert changed.headers.get("etag") != etag

