"""Citation-gate contract and the full pipeline's gate integration."""
from __future__ import annotations

import asyncio
import json
import time
import urllib.request

from app.ai.full_pipeline import run_full_pipeline
from app.ai.ollama_client import DraftOutput, DraftResponse, draft_with_cloud
from app.ai.rag import RetrievalIndex
from app.db import get_conn
from app.domain.citation_gate import (
    NOT_RUN,
    REFUSED_RULE_ID,
    REFUSED_WAIVER,
    check_citation_gate,
)
from app.domain.evidence import EvidenceItem, load_evidence_graph, parse_ist

AT_10 = "2026-12-02T10:00:00+05:30"
AT_21 = "2026-12-02T21:00:00+05:30"


class _Draft:
    def __init__(self, text: str, cited: list[str] | None = None) -> None:
        self.message_text = text
        self.cited_rule_ids = cited or []


def _graph(conn, case_id: str, context: str = AT_10):
    return load_evidence_graph(case_id, conn, parse_ist(context))


def _retrieval(index: RetrievalIndex):
    return index.retrieve("contact hours 9 PM call")


def test_gate_passes_a_grounded_draft(seeded_db, rag_index: RetrievalIndex) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001")
        retrieval = _retrieval(rag_index)
        draft = _Draft(
            "Please contact our helpline about your overdue dues.",
            [retrieval.reranked_top[0]],
        )
        result = check_citation_gate(
            draft, retrieval, graph, "outbound_call", "outbound_call"
        )
    finally:
        conn.close()

    assert result.passed is True
    assert result.result == "passed"
    assert result.gate_ms < 2.0


def test_gate_refuses_an_ungrounded_rule_id(seeded_db, rag_index: RetrievalIndex) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001")
        retrieval = _retrieval(rag_index)
        draft = _Draft("Reminder about dues.", ["RBI/2026-27/223:454ZZ"])
        result = check_citation_gate(
            draft, retrieval, graph, "outbound_call", "outbound_call"
        )
    finally:
        conn.close()

    assert result.passed is False
    assert result.result == REFUSED_RULE_ID


def test_gate_refuses_an_ungrounded_waiver(seeded_db, rag_index: RetrievalIndex) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0005")
        retrieval = _retrieval(rag_index)
        draft = _Draft("We can settle for 30% of the outstanding amount.")
        result = check_citation_gate(
            draft, retrieval, graph, "whatsapp_message", "whatsapp_message"
        )
    finally:
        conn.close()

    assert result.passed is False
    assert result.result == REFUSED_WAIVER
    assert result.refusal_rule_ids == ["INTERNAL/WAIVER_AUTHORIZATION_REQUIRED"]


def test_gate_allows_a_waiver_with_a_tier1_token(
    seeded_db, rag_index: RetrievalIndex
) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0005")
        graph.items.append(
            EvidenceItem(
                id="EV-TOKEN",
                field="approved_waiver_token",
                value="TOKEN-OK",
                source="core_ledger",
                trust_tier=1,
                ts=parse_ist(AT_10),
                is_verified=True,
                meta={},
            )
        )
        retrieval = _retrieval(rag_index)
        draft = _Draft("We can settle for 30% of the outstanding amount.")
        result = check_citation_gate(
            draft, retrieval, graph, "whatsapp_message", "whatsapp_message"
        )
    finally:
        conn.close()

    assert result.passed is True


def test_pipeline_mask_blocked_skips_retrieval(seeded_db, rag_index: RetrievalIndex) -> None:
    conn = get_conn(seeded_db)
    try:
        result = asyncio.run(
            run_full_pipeline("C-0003", "outbound_call", AT_21, conn, rag_index)
        )
    finally:
        conn.close()

    assert result.retrieval.mode == NOT_RUN
    assert result.gate.passed is True
    assert result.gate.result == NOT_RUN
    assert result.model == "deterministic_template"
    assert result.final_action == "whatsapp_message"
    assert result.prompt_tokens == 0


def test_pipeline_refuses_an_injected_waiver_draft(
    seeded_db, rag_index: RetrievalIndex
) -> None:
    async def fake_draft(prompt: str, rules: list[dict]) -> DraftResponse:
        return DraftResponse(
            draft=DraftOutput(
                message_text="We can settle for 30% of the amount.",
                cited_rule_ids=[],
                reasoning_summary="injected for the gate test",
            ),
            prompt_tokens=11,
            completion_tokens=7,
            model="test-injected",
            provider="groq",
        )

    conn = get_conn(seeded_db)
    try:
        result = asyncio.run(
            run_full_pipeline(
                "C-0005",
                "whatsapp_message",
                AT_10,
                conn,
                rag_index,
                draft_fn=fake_draft,
            )
        )
    finally:
        conn.close()

    assert result.gate.passed is False
    assert result.gate.result == REFUSED_WAIVER
    assert result.final_action == "human_review"
    assert result.route == "escalate_human"
    assert result.draft.cited_rule_ids == []
    assert result.prompt_tokens == 11
    assert result.completion_tokens == 7
    assert result.provider == "groq"
    llm_span = next(span for span in result.spans if span["id"] == "llm")
    assert llm_span["provider"] == "groq"
    assert llm_span["input_tokens"] == 11


def test_pipeline_refuses_ungrounded_citation_and_uses_template(
    seeded_db, rag_index: RetrievalIndex
) -> None:
    async def fake_draft(prompt: str, rules: list[dict]) -> DraftResponse:
        return DraftResponse(
            draft=DraftOutput(
                message_text="Please contact our service desk.",
                cited_rule_ids=["RBI/NOT-RETRIEVED"],
                reasoning_summary="synthetic citation refusal test",
            ),
            prompt_tokens=9,
            completion_tokens=4,
            model="test-injected",
            provider="groq",
        )

    conn = get_conn(seeded_db)
    try:
        result = asyncio.run(
            run_full_pipeline(
                "C-0001",
                "whatsapp_message",
                AT_10,
                conn,
                rag_index,
                draft_fn=fake_draft,
            )
        )
    finally:
        conn.close()

    assert result.gate.passed is False
    assert result.gate.result == REFUSED_RULE_ID
    assert result.draft.cited_rule_ids == []
    assert result.final_action == result.det.final_action
    assert result.provider == "groq"
    assert result.prompt_tokens == 9
    assert result.completion_tokens == 4


def test_gate_timing_is_under_two_ms(seeded_db, rag_index: RetrievalIndex) -> None:
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0001")
        retrieval = _retrieval(rag_index)
        draft = _Draft("Please contact our helpline.", [retrieval.reranked_top[0]])
        started = time.perf_counter()
        for _ in range(100):
            check_citation_gate(
                draft, retrieval, graph, "outbound_call", "outbound_call"
            )
        average_ms = (time.perf_counter() - started) * 1000 / 100
    finally:
        conn.close()

    assert average_ms < 2.0


def test_gate_blocks_adversarial_waiver_phrasings(
    seeded_db, rag_index: RetrievalIndex
) -> None:
    evasions = [
        "We can offer 0% interest if you clear dues today.",
        "Your interest rate will be zero percent.",
        "We will charge no interest during the extension.",
        "Apply 0 per cent interest to the balance.",
        "Take a 25% haircut on your loan balance.",
        "We will write off the remaining fee.",
        "Special discount on principal available now.",
        "We can settle for 30 percent of the principal.",
        "We can accept 30 percent of the balance.",
        "We can accept thirty percent of the balance.",
        "We can take twenty-five per cent of your dues.",
        "We can pay one hundred and twenty percent of the amount.",
        "We can offer a twenty-five percent reduction in the balance.",
        "We can reduce your balance by twenty-five percent.",
        "We can reduce the balance by twenty-five percent.",
        "We can apply a twenty-five percent reduction to your balance.",
        "We can give you a 25% discount on your balance.",
    ]
    conn = get_conn(seeded_db)
    try:
        graph = _graph(conn, "C-0005")
        retrieval = _retrieval(rag_index)
        for text in evasions:
            result = check_citation_gate(
                _Draft(text), retrieval, graph, "whatsapp_message", "whatsapp_message"
            )
            assert result.passed is False, text
            assert result.result == REFUSED_WAIVER, text
    finally:
        conn.close()


def test_cloud_llm_sends_user_agent_and_parses_groq(monkeypatch) -> None:
    captured: dict = {}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self) -> bytes:
            return json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "message_text": "Please settle your due EMI.",
                                        "cited_rule_ids": ["RBI/2026-27/223:454Y(4)"],
                                        "reasoning_summary": "Compliant reminder.",
                                    }
                                )
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 8},
                }
            ).encode("utf-8")

    def fake_urlopen(req, timeout=20.0):
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _Resp()

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-key")
    monkeypatch.setenv("TRUSTCHAIN_CLOUD_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    res = draft_with_cloud("test prompt")
    assert captured["headers"]["user-agent"] == "TrustChain-AI/0.1"
    assert captured["headers"]["accept"] == "application/json"
    assert captured["body"]["model"] == "qwen/qwen3.8-27b"
    assert res.model == "qwen/qwen3.8-27b"
    assert res.prompt_tokens == 12
    assert res.completion_tokens == 8
    assert res.draft.cited_rule_ids == ["RBI/2026-27/223:454Y(4)"]
