"""Regression tests for §5 guardrails, shadow mode, approval/resume, per-run chains, and §2/§3 fixes."""
from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.cli import format_run_markdown, replay_run_against_pack
from app.domain.agent_trace import verify_agent_chain
from app.domain.evidence import IST
from app.domain.guards import scan_and_redact_payload
from app.domain.packs import parse_pack

TEST_KEY = "1122334455667788" * 4


def _patch_runtime(tmp_path, monkeypatch, rag_index):
    db_path = tmp_path / "guards.db"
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


def test_secret_redaction_before_hmac_and_circuit_breaker(tmp_path, monkeypatch, rag_index) -> None:
    # 1. Standalone secret/PII scanner test
    fake_secret = "sk-proj-abc12345678901234567890"
    cleaned, findings = scan_and_redact_payload({"token": fake_secret, "cmd": "rm -rf /tmp/x"})
    assert "[REDACTED:SECRET]" in cleaned["token"]
    assert fake_secret not in cleaned["token"]
    assert any(f["category"] == "secret" for f in findings)
    assert any(f["category"] == "destructive" for f in findings)

    db_path = _patch_runtime(tmp_path, monkeypatch, rag_index)
    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        run_id = client.post(
            "/api/v1/runs",
            json={"project_id": "ops", "pack_id": "generic_agent", "goal": "Guard secret & loop"},
        ).json()["run_id"]

        # 2. Secret in input is blocked & scrubbed from stored payload
        st = client.post(
            f"/api/v1/runs/{run_id}/steps",
            json={
                "step_type": "tool_call",
                "action_name": "call_api",
                "input_data": {"api_key": fake_secret},
                "observations": [{"field": "system_health", "value": "ok", "source": "system_state", "trust_tier": 1}],
            },
        )
        assert st.status_code == 200
        assert st.json()["verdict"] == "BLOCK"
        assert st.json()["allowed"] is False

        trace = client.get(f"/api/v1/runs/{run_id}").json()
        raw_dump = json.dumps(trace)
        assert fake_secret not in raw_dump
        assert "[REDACTED:SECRET]" in raw_dump

        # 3. Loop circuit breaker blocks after max_consecutive_identical_calls (3)
        loop_run = client.post(
            "/api/v1/runs",
            json={"project_id": "ops", "pack_id": "generic_agent", "goal": "Loop test"},
        ).json()["run_id"]
        for i in range(2):
            r = client.post(
                f"/api/v1/runs/{loop_run}/steps",
                json={
                    "action_name": "poll_status",
                    "input_data": {"id": 42},
                    "observations": [{"field": "system_health", "value": "ok", "source": "system_state", "trust_tier": 1}],
                },
            )
            assert r.json()["allowed"] is True
        tripped = client.post(
            f"/api/v1/runs/{loop_run}/steps",
            json={"action_name": "poll_status", "input_data": {"id": 42}},
        )
        assert tripped.json()["verdict"] == "BLOCK"
        assert "GUARD:CIRCUIT_BREAKER_LOOP" in tripped.json()["policy_check"]["rule_ids"]

    # 4. Per-run indexed chain verification stays valid
    conn = app_db.get_conn(db_path)
    try:
        ver_a = verify_agent_chain(conn, run_id=run_id)
        ver_b = verify_agent_chain(conn, run_id=loop_run)
        assert ver_a["verified"] is True and ver_a["blocks_checked"] == 1
        assert ver_b["verified"] is True and ver_b["blocks_checked"] == 3
    finally:
        conn.close()


def test_shadow_mode_approval_resume_and_dismiss_lesson(tmp_path, monkeypatch, rag_index) -> None:
    db_path = _patch_runtime(tmp_path, monkeypatch, rag_index)
    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        # 1. Shadow mode allows execution while flagging would_block=True
        sh_run = client.post(
            "/api/v1/runs",
            json={
                "project_id": "shadow-svc",
                "pack_id": "coding_agent",
                "goal": "Shadow audit push",
                "meta": {"mode": "shadow"},
            },
        ).json()["run_id"]
        sh_step = client.post(
            f"/api/v1/runs/{sh_run}/steps",
            json={
                "action_name": "git_push",
                "observations": [
                    {"field": "target_files", "value": ["a.ts"], "source": "git_diff", "trust_tier": 2},
                    {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
                ],
            },
        ).json()
        assert sh_step["verdict"] == "SHADOW_BLOCK"
        assert sh_step["would_block"] is True
        assert sh_step["allowed"] is True

        # 2. Blocked run -> Human Approve & Resume -> next step allowed + replay/export work
        blk_run = client.post(
            "/api/v1/runs",
            json={"project_id": "ops", "pack_id": "coding_agent", "goal": "Destructive cleanup"},
        ).json()["run_id"]
        s_blk = client.post(
            f"/api/v1/runs/{blk_run}/steps",
            json={
                "action_name": "run_destructive_shell",
                "observations": [
                    {"field": "target_files", "value": ["tmp.txt"], "source": "git_diff", "trust_tier": 2},
                    {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
                ],
            },
        ).json()
        assert s_blk["verdict"] == "BLOCK"

        apr = client.post(
            f"/api/v1/runs/{blk_run}/approve",
            json={"decision": "approve", "reviewer": "nishant", "notes": "Verified staging target"},
        )
        assert apr.status_code == 200
        assert apr.json()["decision"] == "approve"
        assert apr.json()["status"] == "running"

        s_resumed = client.post(
            f"/api/v1/runs/{blk_run}/steps",
            json={"action_name": "run_destructive_shell", "reasoning": "Resuming after approval"},
        ).json()
        assert s_resumed["verdict"] == "ALLOW"
        assert s_resumed["allowed"] is True

        # 3. Record failure on shadow run -> dismiss extracted lesson
        out = client.post(f"/api/v1/runs/{sh_run}/outcome", json={"actual": "build_broken", "success": False}).json()
        lesson_id = out["learned"]["lesson"]["lesson_id"]
        dis = client.post(f"/api/v1/learning/lessons/{lesson_id}/dismiss")
        assert dis.status_code == 200
        assert dis.json()["status"] == "dismissed"

        # 4. Held-out split exists in /api/v1/evals/replay
        rep = client.post("/api/v1/evals/replay", json={"pack_id": "coding_agent"}).json()
        assert rep["heldout"] is not None and rep["heldout_count"] >= 1

        # 5. CLI replay & markdown export helpers work cleanly
        trace_obj = client.get(f"/api/v1/runs/{blk_run}").json()
        md = format_run_markdown(trace_obj)
        assert "# TrustChain Audit Receipt" in md
        assert "VERIFIED" in md

    conn = app_db.get_conn(db_path)
    try:
        diffs = replay_run_against_pack(conn, blk_run)
        assert len(diffs) >= 2
    finally:
        conn.close()


def test_pack_require_citations_and_per_pack_bm25(rag_index) -> None:
    strict_pack = parse_pack(
        {
            "pack_id": "strict_cite_pack",
            "require_citations": True,
            "rules": [
                {"rule_id": "S:01", "title": "Always verify backups", "text_verbatim": "Backups must exist before deploy."}
            ],
        }
    )
    assert strict_pack.require_citations is True
    rag_index.register_pack_rules("strict_cite_pack", list(strict_pack.rules))
    assert "strict_cite_pack" in rag_index._pack_bm25
    ret = rag_index.retrieve("verify backups", pack_id="strict_cite_pack")
    assert "S:01" in ret.reranked_top


def test_list_traces_surfaces_missing_hmac_key(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "nokey.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY", raising=False)
    app_db.init_db(db_path)

    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        resp = client.get("/api/v1/traces")
        assert resp.status_code == 200
        chain = resp.json()["chain"]
        assert chain is not None
        assert chain["verified"] is False
