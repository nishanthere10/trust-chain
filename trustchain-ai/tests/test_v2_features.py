"""V2 tests: Embedded Qdrant, Embedded Kuzu Cypher + Explainability, Analytics & Evals."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app import db as app_db
from app import main as app_main
from app.ai.rag import RetrievalIndex
from app.domain.graph_store import KuzuGraphStore
from scripts.seed import seed

TEST_KEY = "0123456789abcdef" * 4
AT_10 = "2026-12-02T10:00:00+05:30"
AT_21 = "2026-12-02T21:00:00+05:30"


def test_qdrant_persistent_and_rule_ingest(tmp_path) -> None:
    qdrant_dir = tmp_path / "qdrant_db"
    idx = RetrievalIndex(qdrant_path=qdrant_dir)
    idx.build()
    try:
        assert idx.mode == "qdrant_hybrid_reranked"
        assert len(idx.rules) == 26

        custom = idx.add_rule(
            {
                "rule_id": "RBI/2026-27/CUSTOM-99",
                "title": "Digital Consent Cooling Period",
                "text_verbatim": "Lenders must observe a 48 hour digital consent cooling period before automated outbound calls.",
                "circular": "RBI/2026-27/223",
                "para": "CUSTOM-99",
                "lender_type": "all",
                "effective_from": "2026-07-01",
                "source_url": "https://www.rbi.org.in/",
            }
        )
        assert custom["rule_id"] == "RBI/2026-27/CUSTOM-99"
        assert len(idx.rules) == 27
        res = idx.retrieve("48 hour digital consent cooling period")
        assert "RBI/2026-27/CUSTOM-99" in res.reranked_top
    finally:
        idx.close()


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
        # 1. Run after-hours decision (C-0003 at 21:00 IST)
        r = client.post(
            "/api/v1/decisions/run",
            json={"case_id": "C-0003", "proposed_action": "outbound_call", "context_time": AT_21},
        )
        assert r.status_code == 200, r.text
        trace_id = r.json()["trace_id"]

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
            json={"cypher": "MATCH (c:CaseNode)-[:EVALUATED]->(d:DecisionNode) RETURN c.id AS case_id, d.trace_id AS trace_id"},
        )
        assert gq.status_code == 200
        assert gq.json()["row_count"] >= 1

        bad_gq = client.post(
            "/api/v1/graph/query",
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
