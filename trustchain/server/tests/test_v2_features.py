"""V2 tests: Embedded Qdrant, Embedded Kuzu Cypher + Explainability, Analytics & Evals."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.ai.rag import RetrievalIndex
from app.domain.graph_store import KuzuGraphStore
from scripts.seed import seed

TEST_KEY = "0123456789abcdef" * 4
AT_10 = "2026-12-02T10:00:00+05:30"
AT_21 = "2026-12-02T21:00:00+05:30"


def test_runtime_rule_ingest_is_rejected_without_mutation(rag_index) -> None:
    original_ids = list(rag_index.rule_ids)
    original_rules = [dict(rule) for rule in rag_index.rules]

    with pytest.raises(RuntimeError, match="runtime rule ingestion is disabled"):
        rag_index.add_rule(
            {
                "rule_id": "RBI/2026-27/CUSTOM-99",
                "title": "Synthetic custom rule",
                "text_verbatim": "A caller-supplied rule must not enter the canonical RBI index.",
            }
        )
    with pytest.raises(ValueError, match="non-RBI packs must not claim RBI rule IDs"):
        rag_index.register_pack_rules(
            "external_test",
            [{"rule_id": "RBI/2026-27/CUSTOM-99", "title": "Fake clause"}],
        )

    assert rag_index.rule_ids == original_ids
    assert rag_index.rules == original_rules

    exposed_rules = rag_index.get_rules()
    exposed_rules[0]["title"] = "Mutated caller copy"
    exposed_rules.clear()
    exposed_ids = rag_index.rule_ids
    exposed_ids[0] = "RBI/2026-27/CUSTOM-ID"
    exposed_ids.clear()
    exposed_texts = rag_index.texts
    exposed_texts[0] = "caller mutation"
    exposed_texts.clear()
    assert rag_index.rules == original_rules
    assert rag_index.rule_ids == original_ids
    with pytest.raises(AttributeError):
        rag_index.rules = []


def test_kuzu_readonly_guard() -> None:
    store = KuzuGraphStore(db_path=":memory:")
    assert store.init()
    try:
        for bad in (
            "CREATE (n:CaseNode {id: 'X'}) RETURN n",
            "MATCH (n:CaseNode) DELETE n",
            "MATCH (n:CaseNode) SET n.domain = 'hack'",
        ):
            try:
                store.run_readonly_cypher(bad)
                raise AssertionError(f"Expected mutation rejection for: {bad}")
            except ValueError:
                pass
        ok = store.run_readonly_cypher("MATCH (c:CaseNode) RETURN c.id AS id LIMIT 5")
        assert ok["columns"] == ["id"]
        assert ok["rows"] == []
    finally:
        store.close()


def test_v2_api_explain_analytics_evals_and_graph(tmp_path, monkeypatch, rag_index) -> None:
    db_path = tmp_path / "v2.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setenv("TRUSTCHAIN_API_TOKEN", TEST_KEY)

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
    seed(db_path)

    with TestClient(app_main.app, raise_server_exceptions=True) as client:
        before_rules = client.get("/api/v1/rules").json()["rules"]
        ingest_body = {
            "rule_id": "RBI/2026-27/CUSTOM-E2E",
            "title": "Synthetic custom rule",
            "text_verbatim": "This caller-supplied rule must not mutate the RBI corpus.",
        }
        unauthenticated = client.post("/api/v1/rules/ingest", json=ingest_body)
        assert unauthenticated.status_code == 401
        ingest = client.post(
            "/api/v1/rules/ingest",
            headers={"Authorization": f"Bearer {TEST_KEY}"},
            json=ingest_body,
        )
        assert ingest.status_code == 409
        assert client.get("/api/v1/rules").json()["rules"] == before_rules
        assert len(before_rules) == 26

        # 1. Run after-hours decision (C-0003 at 21:00 IST)
        r = client.post(
            "/api/v1/decisions/run",
            json={"case_id": "C-0003", "proposed_action": "outbound_call", "context_time": AT_21},
        )
        assert r.status_code == 200, r.text
        decision = r.json()
        trace_id = decision["trace_id"]
        policy_ids = decision["policy"]["rule_ids"]
        assert "RBI/2026-27/223:454Y(4)" in policy_ids
        assert not any(
            invalid in policy_ids
            for invalid in (
                "RBI/2026-27/223:454Y(5)",
                "RBI/2026-27/223:454P",
                "RBI/2026-27/223:454AA",
            )
        )
        exported = client.get(decision["trace_url"])
        assert exported.status_code == 200
        assert exported.json()["policy_check"]["rule_ids"] == policy_ids
        assert exported.json()["integrity"]["verified"] is True

        # A synthetic adversarial draft proves the internal waiver control in a signed trace.
        waiver = client.post(
            "/api/v1/decisions/run",
            json={
                "case_id": "C-0005",
                "proposed_action": "whatsapp_message",
                "context_time": AT_10,
                "adversarial_draft": {
                    "message_text": "We can settle for 30% of the amount.",
                    "cited_rule_ids": [],
                    "reasoning_summary": "synthetic gate verification",
                },
            },
        )
        assert waiver.status_code == 200, waiver.text
        waiver_data = waiver.json()
        assert waiver_data["citation_gate_passed"] is False
        assert waiver_data["policy"]["final_action"] == "human_review"
        waiver_trace = client.get(waiver_data["trace_url"])
        assert waiver_trace.status_code == 200
        waiver_payload = waiver_trace.json()
        assert waiver_payload["integrity"]["verified"] is True
        assert waiver_payload["reasoning_path"]["refusal_rule_ids"] == [
            "INTERNAL/WAIVER_AUTHORIZATION_REQUIRED"
        ]

        # 2. Explain endpoint: DAG + waterfall + counterfactuals + Kuzu lineage
        ex = client.get(f"/api/v1/trace/{trace_id}/explain")
        assert ex.status_code == 200
        ex_data = ex.json()
        assert len(ex_data["dag"]["nodes"]) >= 5
        assert len(ex_data["dag"]["edges"]) >= 4
        assert len(ex_data["waterfall"]["confidence_terms"]) == 7
        assert any(cf["id"] == "business_hours_10_ist" for cf in ex_data["counterfactuals"])
        assert ex_data["kuzu_lineage"]["persisted"] is True

        # 3. Read-only Cypher query against Kuzu
        gq = client.post(
            "/api/v1/graph/query",
            headers={"Authorization": f"Bearer {TEST_KEY}"},
            json={"cypher": "MATCH (c:CaseNode)-[:EVALUATED]->(d:DecisionNode) RETURN c.id AS case_id, d.trace_id AS trace_id"},
        )
        assert gq.status_code == 200
        assert gq.json()["row_count"] >= 1

        bad_gq = client.post(
            "/api/v1/graph/query",
            headers={"Authorization": f"Bearer {TEST_KEY}"},
            json={"cypher": "CREATE (c:CaseNode {id:'HACK'})"},
        )
        assert bad_gq.status_code == 422

        # 4. Analytics aggregation
        ana = client.get("/api/v1/analytics")
        assert ana.status_code == 200
        assert ana.json()["total_traces"] >= 1
        assert ana.json()["kuzu_stats"]["decisions"] >= 1

        # 5. Deterministic Eval suite
        ev = client.post("/api/v1/evals/run", json={"include_ragas": False})
        assert ev.status_code == 200
        ev_data = ev.json()
        assert ev_data["retrieval"]["recall_at5"] == 1.0
        assert ev_data["decision_safety"]["routing_accuracy"] == 1.0
        assert ev_data["decision_safety"]["policy_compliance_rate"] == 1.0
        assert ev_data["decision_safety"]["citation_gate_accuracy"] == 1.0
