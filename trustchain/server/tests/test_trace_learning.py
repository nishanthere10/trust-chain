"""Tests for 3-level monotonic trace learning, Trace-to-Eval replay, and CLI bootstrap."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.cli import _configure_db_path, ensure_dev_hmac_key, load_local_pack_if_present
from app.domain.generic_eval import evaluate_observations
from app.domain.packs import PACK_REGISTRY

TEST_KEY = "fedcba9876543210" * 4


def _patch_runtime(tmp_path, monkeypatch, rag_index):
    db_path = tmp_path / "learn.db"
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


def test_trace_learning_loop_and_before_after_replay(tmp_path, monkeypatch, rag_index) -> None:
    _patch_runtime(tmp_path, monkeypatch, rag_index)

    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        # 1. Start a generic run using an agent_note that passes baseline threshold (>=75 -> act)
        r1 = client.post(
            "/api/v1/runs",
            json={
                "project_id": "payments-svc",
                "pack_id": "generic_agent",
                "goal": "Sync webhook cache status",
            },
        ).json()
        run1 = r1["run_id"]

        s1 = client.post(
            f"/api/v1/runs/{run1}/steps",
            json={
                "step_type": "tool_call",
                "action_name": "sync_cache",
                "reasoning": "Read cache state from Tier-1 system and Tier-3 agent note.",
                "observations": [
                    {"field": "cache_ready", "value": True, "source": "system_state", "trust_tier": 1},
                    {"field": "cache_hint", "value": True, "source": "agent_note", "trust_tier": 3},
                ],
            },
        )
        assert s1.status_code == 200, s1.text
        assert s1.json()["verdict"] == "ALLOW"
        assert s1.json()["learning"]["act_threshold"] == 75

        # 2. Record actual failure -> downweights blamed agent_note, extracts lesson, auto-promotes eval
        out1 = client.post(
            f"/api/v1/runs/{run1}/outcome",
            json={"actual": "failed", "success": False, "notes": "Stale hint caused cache miss"},
        )
        assert out1.status_code == 200, out1.text
        learned = out1.json()["learned"]
        assert learned["lesson"] is not None
        assert "sync_cache" in learned["lesson"]["lesson_text"]
        assert learned["promoted_eval"] is not None

        # 3. Verify /api/v1/learning exposes learned state
        state = client.get("/api/v1/learning", params={"pack_id": "generic_agent"})
        assert state.status_code == 200
        st_data = state.json()
        assert len(st_data["failure_lessons"]) >= 1
        assert len(st_data["promoted_evals"]) >= 1
        assert st_data["adaptive_thresholds"][0]["act_threshold"] > 75

        # 4. Run a second run for the same action -> adaptive threshold & Failure Lesson trigger VERIFY!
        r2 = client.post(
            "/api/v1/runs",
            json={
                "project_id": "payments-svc",
                "pack_id": "generic_agent",
                "goal": "Retry cache sync",
            },
        ).json()
        run2 = r2["run_id"]
        s2 = client.post(
            f"/api/v1/runs/{run2}/steps",
            json={
                "step_type": "tool_call",
                "action_name": "sync_cache",
                "reasoning": "Retrying sync_cache with same sources.",
                "observations": [
                    {"field": "cache_ready", "value": True, "source": "system_state", "trust_tier": 1},
                    {"field": "cache_hint", "value": True, "source": "agent_note", "trust_tier": 3},
                ],
            },
        )
        assert s2.status_code == 200
        s2_data = s2.json()
        assert s2_data["verdict"] == "VERIFY"
        assert s2_data["learning"]["act_threshold"] > 75
        assert len(s2_data["learning"]["matched_lessons"]) >= 1

        # 5. Replay Before vs After Learning shows concrete safety gain & Brier reduction
        rep = client.post("/api/v1/evals/replay", json={"pack_id": "generic_agent"})
        assert rep.status_code == 200
        rep_data = rep.json()
        assert rep_data["delta"]["safety_gain"] > 0
        assert rep_data["delta"]["brier_reduction"] > 0
        assert rep_data["delta"]["cases_tightened"] >= 1


def test_monotonic_safety_never_relaxes_hard_mask(tmp_path, monkeypatch, rag_index) -> None:
    db_path = _patch_runtime(tmp_path, monkeypatch, rag_index)
    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        # Record multiple positive runs in coding_agent
        for idx in range(3):
            run_id = client.post(
                "/api/v1/runs",
                json={"project_id": "repo", "pack_id": "coding_agent", "goal": f"Clean push {idx}"},
            ).json()["run_id"]
            client.post(
                f"/api/v1/runs/{run_id}/steps",
                json={
                    "step_type": "tool_call",
                    "action_name": "git_push",
                    "observations": [
                        {"field": "target_files", "value": ["a.py"], "source": "git_diff", "trust_tier": 2},
                        {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
                    ],
                },
            )
            client.post(f"/api/v1/runs/{run_id}/outcome", json={"actual": "tests_passed", "success": True})

    conn = app_db.get_conn(db_path)
    try:
        blocked = evaluate_observations(
            "coding_agent",
            "git_push",
            [
                {"field": "target_files", "value": ["a.py"], "source": "git_diff", "trust_tier": 2},
                {"field": "test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
            ],
            conn=conn,
        )
        assert blocked.mask.blocked is True
        assert blocked.allowed is False
        assert blocked.act_threshold >= 75
    finally:
        conn.close()


def test_cli_bootstrap_key_and_local_pack(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    trust_dir = tmp_path / ".trustchain"

    src1 = ensure_dev_hmac_key(trust_dir)
    assert src1.startswith("generated:")
    assert (trust_dir / "hmac.key").is_file()

    # Re-reading uses persisted file cleanly
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY", raising=False)
    src2 = ensure_dev_hmac_key(trust_dir)
    assert str(trust_dir / "hmac.key") == src2

    (trust_dir / "pack.json").write_text(
        json.dumps({"pack_id": "custom_cli_pack", "description": "CLI auto-loaded pack"}),
        encoding="utf-8",
    )
    loaded = load_local_pack_if_present(trust_dir)
    assert loaded == "custom_cli_pack"
    assert PACK_REGISTRY.get("custom_cli_pack").pack_id == "custom_cli_pack"


def test_cli_db_path_preserves_existing_legacy_database(tmp_path, monkeypatch) -> None:
    server_root = tmp_path / "trustchain" / "server"
    legacy_db = tmp_path / "trustchain-ai" / "data" / "trustchain.db"
    server_root.mkdir(parents=True)
    legacy_db.parent.mkdir(parents=True)
    legacy_db.write_bytes(b"preserve-existing-database")
    monkeypatch.setattr("app.cli.PROJECT_ROOT", server_root)
    monkeypatch.setattr("app.cli.LEGACY_DB_PATH", legacy_db)
    monkeypatch.delenv("TRUSTCHAIN_DB_PATH", raising=False)
    monkeypatch.chdir(tmp_path)

    resolved = _configure_db_path(tmp_path / ".trustchain")

    assert resolved.resolve() == legacy_db.resolve()
    assert legacy_db.read_bytes() == b"preserve-existing-database"
    assert not (server_root / "data" / "trustchain.db").exists()
