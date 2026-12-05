"""Retrieval contract: corpus parity, hybrid RRF top-5, determinism, query shape."""
from __future__ import annotations


from app.ai.rag import PROJECT_ROOT, RetrievalIndex, build_query_text
from app.db import get_conn
from app.domain.evidence import load_evidence_graph, parse_ist
from app.domain.mask import apply_mask
from app.domain.scorer import score_case

AT_10 = "2026-12-02T10:00:00+05:30"
AT_21 = "2026-12-02T21:00:00+05:30"


def test_corpus_is_byte_identical() -> None:
    source = PROJECT_ROOT.parent.parent / "requirements" / "05-rbi-guidelines.json"
    copy = PROJECT_ROOT / "data" / "rbi_guidelines.json"
    assert copy.read_bytes() == source.read_bytes()


def test_index_has_26_rules(rag_index: RetrievalIndex) -> None:
    assert len(rag_index.rules) == 26
    assert len(set(rag_index.rule_ids)) == 26
    assert rag_index.mode in (
        "qdrant_hybrid_reranked",
        "hybrid_reranked",
        "hybrid_rrf",
        "bm25_only",
        "keyword_only",
    )


def test_rrf_top5_contact_hours(rag_index: RetrievalIndex) -> None:
    result = rag_index.retrieve("contact hours 9 PM call")

    assert len(result.reranked_top) <= 5
    assert "RBI/2026-27/223:454Y(4)" in result.reranked_top
    top_score = result.scores[result.reranked_top[0]]
    assert top_score == max(result.scores.values())


def test_reranker_fallback_to_rrf(rag_index: RetrievalIndex, monkeypatch) -> None:
    monkeypatch.setattr(rag_index, "_ranker", None)
    result = rag_index.retrieve("contact hours 9 PM call")
    assert result.reranked_top == result.fused_top[:5]


def test_rrf_is_deterministic(rag_index: RetrievalIndex) -> None:
    first = rag_index.retrieve("contact hours 9 PM call")
    second = rag_index.retrieve("contact hours 9 PM call")
    assert first.reranked_top == second.reranked_top
    assert first.scores == second.scores


def test_false_or_misleading_debt_representation_retrieves_clause(rag_index: RetrievalIndex) -> None:
    result = rag_index.retrieve(
        "false or misleading representation about the amount of debt or non-repayment consequences"
    )
    assert "RBI/2026-27/223:454Z(8)" in result.reranked_top


def test_build_query_text_is_bounded_and_deterministic(seeded_db) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = load_evidence_graph("C-0001", conn, parse_ist(AT_10))
        mask = apply_mask(graph.case, "outbound_call", graph.context_time, graph)
        scorer = score_case(graph)
        query = build_query_text(graph, mask, scorer)
        again = build_query_text(graph, mask, scorer)
    finally:
        conn.close()

    tokens = query.split()
    assert 8 <= len(tokens) <= 25, query
    assert query == again
    assert "outbound call" in query
