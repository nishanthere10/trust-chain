from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from urllib.error import URLError

from fastapi.testclient import TestClient

from chatbot.generation import GenerationResult, generate_answer
from chatbot.main import create_app
from chatbot.rag import CORPUS_PATH, RAGIndex

REPO_ROOT = Path(__file__).resolve().parents[3]


class FakeIndex:
    built = True
    mode = "bm25_only"
    rules = ({"rule_id": "synthetic-rule"},)

    def retrieve(self, query: str) -> dict:
        assert query == "contact hours"
        return {
            "mode": self.mode,
            "hits": [{
                "rule_id": "RBI/2026-27/223:454Y(4)",
                "title": "Contact-hour restriction",
                "text_verbatim": "Synthetic fixture passage.",
                "source_url": "https://example.invalid/rule",
                "rank_score": 0.02,
            }],
            "stage_durations_ms": {
                "sparse": 1.25,
                "dense": None,
                "rrf": 0.01,
                "rerank": None,
                "retrieval": 1.3,
            },
            "stage_methods": {"sparse": "bm25s", "dense": None, "fusion": "reciprocal_rank_fusion", "rerank": None},
            "candidate_counts": {"sparse": 1, "dense": 0, "fused": 1, "reranked": 1},
        }


class FakeTrace:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.finish_status = None
        self.client = SimpleNamespace(base_url="http://127.0.0.1:8000")

    def record(self, **event) -> None:
        self.events.append(event)

    def finish(self, **kwargs):
        self.finish_status = kwargs.get("status", "complete")
        return SimpleNamespace(
            trace_id="trace-test-1", capture_status=self.finish_status, error=None
        )


class FakeTraceClient:
    def __init__(self) -> None:
        self.trace = FakeTrace()

    def start_trace(self, *, metadata: dict):
        assert metadata["demo"] == "fictional"
        return self.trace


def fake_generation(question: str, history: list[dict], hits: list[dict]) -> GenerationResult:
    return GenerationResult(
        answer="A synthetic answer [RBI/2026-27/223:454Y(4)].",
        provider="ollama",
        model="local-test-model",
        input_tokens=12,
        output_tokens=6,
        duration_ms=2.5,
        status="ok",
        citation_check="passed",
    )


def test_corpus_copy_matches_the_canonical_public_source() -> None:
    canonical = REPO_ROOT / "requirements" / "05-rbi-guidelines.json"
    assert CORPUS_PATH.read_bytes() == canonical.read_bytes()


def test_local_index_uses_bm25_and_reports_unavailable_stages_as_missing() -> None:
    index = RAGIndex(CORPUS_PATH, enable_dense=False, enable_reranker=False)
    index.build()

    result = index.retrieve("contact hours 9 PM call")

    assert result["mode"] == "bm25_only"
    assert "RBI/2026-27/223:454Y(4)" in [hit["rule_id"] for hit in result["hits"]]
    assert result["stage_durations_ms"]["dense"] is None
    assert result["stage_durations_ms"]["rerank"] is None
    assert result["stage_durations_ms"]["retrieval"] >= 0


def test_chat_api_returns_measured_metrics_sources_and_metadata_only_trace() -> None:
    client = FakeTraceClient()
    app = create_app(index=FakeIndex(), generator=fake_generation, trace_client=client)

    with TestClient(app) as test_client:
        response = test_client.post("/api/chat", json={"question": "contact hours"})
        page = test_client.get("/")

    assert response.status_code == 200
    result = response.json()
    assert result["sources"][0]["rule_id"] == "RBI/2026-27/223:454Y(4)"
    assert result["metrics"]["input_tokens"] == 12
    assert result["metrics"]["context_precision"] is None
    assert result["metrics"]["trace_capture_ms"] >= 0
    assert result["metrics"]["request_ms"] >= result["metrics"]["pipeline_ms"]
    assert result["trace"]["trace_id"] == "trace-test-1"
    assert result["trace"]["viewer_url"] == "http://127.0.0.1:8000/"
    assert page.status_code == 200
    assert "Fictional demo" in page.text
    assert 'id="chat-form"' in page.text
    assert "</script> form" not in page.text
    captured = json.dumps(client.trace.events)
    assert "contact hours" not in captured
    assert "A synthetic answer" not in captured
    assert client.trace.events[0]["name"] == "chat_request"
    root_id = client.trace.events[0]["event_id"]
    assert client.trace.events[0]["attributes"]["pipeline_duration_ms"] >= 0
    assert all(event["parent_event_id"] == root_id for event in client.trace.events[1:])
    assert {event["name"] for event in client.trace.events} >= {
        "bm25_search", "dense_embedding", "rrf_fusion", "flashrank_reranking", "context_assembly", "answer_generation"
    }


def test_pipeline_error_trace_omits_exception_content_and_marks_partial() -> None:
    client = FakeTraceClient()

    def failing_generation(question, history, hits):
        raise RuntimeError(f"upstream echoed input: {question}")

    app = create_app(index=FakeIndex(), generator=failing_generation, trace_client=client)
    with TestClient(app) as test_client:
        response = test_client.post("/api/chat", json={"question": "contact hours"})

    assert response.status_code == 500
    assert response.headers["x-trustchain-trace-id"] == "trace-test-1"
    assert client.trace.finish_status == "partial"
    assert client.trace.events[0]["name"] == "chat_request"
    assert client.trace.events[0]["status"] == "error"
    assert client.trace.events[1]["parent_event_id"] == client.trace.events[0]["event_id"]
    encoded_events = json.dumps(client.trace.events)
    assert "contact hours" not in encoded_events
    assert "upstream echoed input" not in encoded_events
    assert client.trace.events[-1]["attributes"] == {"error_type": "RuntimeError"}
    assert "input" not in client.trace.events[-1]
    assert "output" not in client.trace.events[-1]


def test_trace_initialization_failure_does_not_change_chat_result() -> None:
    class OfflineTraceClient:
        def start_trace(self, *, metadata: dict):
            raise OSError("trace server unavailable")

    app = create_app(index=FakeIndex(), generator=fake_generation, trace_client=OfflineTraceClient())
    with TestClient(app) as test_client:
        response = test_client.post("/api/chat", json={"question": "contact hours"})

    assert response.status_code == 200
    assert response.json()["answer"] == "A synthetic answer [RBI/2026-27/223:454Y(4)]."
    assert response.json()["trace"]["capture_status"] == "disabled"


def test_blank_question_is_rejected() -> None:
    app = create_app(index=FakeIndex(), generator=fake_generation)
    with TestClient(app) as test_client:
        response = test_client.post("/api/chat", json={"question": "   "})
    assert response.status_code == 422


def test_ollama_unavailable_uses_retrieval_fallback_without_fake_token_counts(monkeypatch) -> None:
    def unavailable(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr("chatbot.generation.urllib.request.urlopen", unavailable)
    hit = {
        "rule_id": "RBI/2026-27/223:454Y(4)",
        "title": "Contact-hour restriction",
        "text_verbatim": "Synthetic fixture passage.",
    }

    result = generate_answer("question", [], [hit])

    assert result.status == "retrieval_fallback"
    assert result.provider is None and result.model is None
    assert result.input_tokens is None and result.output_tokens is None
    assert "Synthetic fixture passage" in result.answer
