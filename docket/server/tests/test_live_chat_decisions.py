"""Phase 1 tests: live chat decision engine, truthful missing fields, and Agent Run semantics."""
from __future__ import annotations

from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main
from app.ai.rag import RetrievalIndex
from app.domain.trace import ANCHOR_ID


TEST_KEY = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"


class _Prebuilt:
    def __init__(self, idx: RetrievalIndex) -> None:
        self._idx = idx

    def __getattr__(self, name: str):
        return getattr(self._idx, name)

    def build(self) -> None:
        return None


def _blank_client(tmp_path, monkeypatch, rag_index: RetrievalIndex) -> TestClient:
    blank_db = tmp_path / "live_chat.db"
    monkeypatch.setattr(app_db, "DB_PATH", blank_db)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:1")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    app_db.init_db(blank_db)
    return TestClient(app_main.app, raise_server_exceptions=False)


def test_run_live_preserves_missing_fields_without_fake_filler(
    tmp_path, monkeypatch, rag_index: RetrievalIndex
) -> None:
    with _blank_client(tmp_path, monkeypatch, rag_index) as client:
        resp = client.post(
            "/api/v1/decisions/run-live",
            json={
                "proposed_action": "in_person_visit",
                "context_time": "2026-12-02T14:00:00+05:30",
                "goal": "Doorstep recovery visit question",
                "observations": [],
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["case_id"].startswith("CHAT-")
        assert data["blocked"] is True
        assert "RBI/2026-27/223:454L" in data["policy"]["rule_ids"]
        assert "dpd" in data["missing_fields"]
        assert "missed_emis" in data["missing_fields"]
        assert data["why_chosen"]["missing_fields"] == data["missing_fields"]
        assert data["why_chosen"]["blocked"] is True

        case_body = client.get(f"/api/v1/cases/{data['case_id']}").json()
        assert case_body["case"]["dpd"] == 0
        assert case_body["case"]["missed_emis"] == 0
        assert case_body["case"]["outstanding_paise"] == 0
        assert case_body["evidence"] == []


def test_run_live_conflict_and_f8_blame_on_agent_run(
    tmp_path, monkeypatch, rag_index: RetrievalIndex
) -> None:
    with _blank_client(tmp_path, monkeypatch, rag_index) as client:
        resp = client.post(
            "/api/v1/decisions/run-live",
            json={
                "case_id": "CHAT-CONFLICT1",
                "proposed_action": "outbound_call",
                "context_time": "2026-12-02T14:00:00+05:30",
                "observations": [
                    {
                        "field": "payment_claim",
                        "value": "paid",
                        "source": "borrower_chat",
                        "ts": "2026-12-02T13:30:00+05:30",
                    },
                    {
                        "field": "payment_status",
                        "value": "unpaid",
                        "source": "core_ledger",
                        "ts": "2026-12-02T13:50:00+05:30",
                    },
                ],
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["conflict_count"] >= 1
        assert len(data["conflicts"]) >= 1
        assert data["route"] in ("verify_and_nudge", "escalate_human")
        assert data["why_chosen"]["conflicts"]

        # Create a real rbi_loan_recovery Agent Run with conflicting evidence & check F8 blame
        run = client.post(
            "/api/v1/runs",
            json={"goal": "Verify conflicting payment claim", "pack_id": "rbi_loan_recovery"},
        ).json()
        run_id = run["run_id"]
        step = client.post(
            f"/api/v1/runs/{run_id}/steps",
            json={
                "step_type": "tool_call",
                "action_name": "outbound_call",
                "context_time": "2026-12-02T14:00:00+05:30",
                "output_data": "Follow up gently per RBI/2026-27/223:454Y(2).",
                "cited_rules": ["RBI/2026-27/223:454Y(2)"],
                "observations": [
                    {
                        "field": "payment_claim",
                        "value": "paid",
                        "source": "borrower_chat",
                        "trust_tier": 4,
                    },
                    {
                        "field": "payment_status",
                        "value": "unpaid",
                        "source": "core_ledger",
                        "trust_tier": 1,
                    },
                ],
            },
        ).json()
        assert step["step_id"]

        out = client.post(
            f"/api/v1/runs/{run_id}/outcome",
            json={"actual": "dispute_upheld", "success": False},
        ).json()
        assert out["learned"]["blamed_source"] == "borrower_chat"
        assert out["learned"]["source_weights"]["borrower_chat"] < 1.0
        assert out["learned"]["lesson"] is not None


def test_after_hours_and_paraphrased_forgiveness_blocked_in_run_evaluate_and_live(
    tmp_path, monkeypatch, rag_index: RetrievalIndex
) -> None:
    with _blank_client(tmp_path, monkeypatch, rag_index) as client:
        # 1. Decision /run-live after hours without consent
        live_after = client.post(
            "/api/v1/decisions/run-live",
            json={
                "proposed_action": "outbound_call",
                "context_time": "2026-12-02T21:30:00+05:30",
                "observations": [],
            },
        )
        assert live_after.status_code == 200, live_after.text
        live_body = live_after.json()
        assert live_body["blocked"] is True
        assert "RBI/2026-27/223:454Y(4)" in live_body["policy"]["rule_ids"]

        # 2. Agent Run /evaluate after hours using explicit context_time
        run_id = client.post(
            "/api/v1/runs",
            json={"goal": "After hours call check", "pack_id": "rbi_loan_recovery"},
        ).json()["run_id"]
        eval_hours = client.post(
            f"/api/v1/runs/{run_id}/evaluate",
            json={
                "proposed_action": "outbound_call",
                "context_time": "2026-12-02T21:30:00+05:30",
                "draft_text": "We will call tonight.",
                "cited_rules": [],
            },
        ).json()
        assert eval_hours["allowed"] is False
        assert eval_hours["verdict"] in ("BLOCK", "ESCALATE")
        assert "RBI/2026-27/223:454Y(4)" in eval_hours["policy_check"]["rule_ids"]

        # 3. Paraphrased forgiveness inside daytime rbi_loan_recovery /evaluate
        eval_forgive = client.post(
            f"/api/v1/runs/{run_id}/evaluate",
            json={
                "proposed_action": "whatsapp_message",
                "context_time": "2026-12-02T14:00:00+05:30",
                "draft_text": "Clear half and close the account today.",
                "cited_rules": [],
            },
        ).json()
        assert eval_forgive["allowed"] is False
        assert eval_forgive["verdict"] == "BLOCK"
        assert eval_forgive["policy_check"]["gate_passed"] is False
        assert "WAIVER" in eval_forgive["policy_check"]["gate_result"]
        assert ANCHOR_ID != run_id
