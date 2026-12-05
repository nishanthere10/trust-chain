from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from urllib.error import URLError

import chatbot.generation as generation_module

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
            "stage_reasons": {"dense": "disabled_by_configuration", "rerank": "model_unavailable_at_startup"},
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
        provider_attempts=("ollama",),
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
    assert result["stage_reasons"]["dense"] == "disabled_by_configuration"
    assert result["stage_reasons"]["rerank"] == "disabled_by_configuration"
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
    assert result["metrics"]["generation_status"] == "ok"
    assert result["metrics"]["generation_ms"] == 2.5
    assert result["metrics"]["provider_attempt_ms"] == 2.5
    assert result["metrics"]["context_precision"] is None
    assert result["metrics"]["context_precision_status"] == "unmeasured_no_labeled_relevance_judgments"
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
    generation_event = next(event for event in client.trace.events if event["name"] == "answer_generation")
    assert generation_event["provider"] == "ollama"
    assert generation_event["input_tokens"] == 12
    assert generation_event["attributes"]["generation_status"] == "ok"
    dense_event = next(event for event in client.trace.events if event["name"] == "dense_embedding")
    assert dense_event["attributes"]["not_run_reason"] == "disabled_by_configuration"
    assert {event["name"] for event in client.trace.events} >= {
        "bm25_search", "dense_embedding", "rrf_fusion", "flashrank_reranking", "context_assembly", "answer_generation"
    }


def test_health_exposes_provider_selection_without_returning_credentials(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("TRUSTCHAIN_CLOUD_MODEL", "qwen/example-test")
    app = create_app(index=FakeIndex(), generator=fake_generation)

    with TestClient(app) as test_client:
        response = test_client.get("/api/health")

    assert response.status_code == 200
    result = response.json()
    assert result["provider_mode"] == "auto"
    assert result["preferred_provider"] == "groq"
    assert result["model"] == "qwen/example-test"
    assert result["groq_configured"] is True
    assert result["cloud_egress"] is True
    assert "synthetic-test-key" not in response.text


def test_retrieval_fallback_trace_is_skipped_not_model_success() -> None:
    client = FakeTraceClient()

    def retrieval_only(question, history, hits):
        return GenerationResult(
            answer="Retrieved text only.", provider=None, model=None,
            input_tokens=None, output_tokens=None, duration_ms=1.0,
            status="retrieval_fallback", citation_check="not_run",
            fallback_reason="groq_unconfigured", provider_attempts=(),
        )

    app = create_app(index=FakeIndex(), generator=retrieval_only, trace_client=client)
    with TestClient(app) as test_client:
        response = test_client.post("/api/chat", json={"question": "contact hours"})

    assert response.status_code == 200
    generation_event = next(event for event in client.trace.events if event["name"] == "answer_generation")
    assert generation_event["status"] == "skipped"
    assert generation_event["attributes"]["generation_status"] == "retrieval_fallback"
    assert generation_event["attributes"]["not_run_reason"] == "groq_unconfigured"
    assert response.json()["metrics"]["provider"] is None
    assert response.json()["metrics"]["generation_ms"] is None
    assert response.json()["metrics"]["provider_attempt_ms"] == 1.0
    assert response.json()["metrics"]["input_tokens"] is None
    assert response.json()["metrics"]["fallback_reason"] == "groq_unconfigured"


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
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "ollama")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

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
    assert result.fallback_reason == "ollama_unavailable"
    assert result.provider_attempts == ("ollama",)


def test_provider_configuration_selects_groq_then_ollama_without_exposing_key(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("TRUSTCHAIN_CLOUD_MODEL", "qwen/example-test")
    monkeypatch.setenv("OLLAMA_MODEL", "local-test-model")

    cloud = generation_module.provider_configuration()
    assert cloud == {
        "provider_mode": "auto",
        "preferred_provider": "groq",
        "model": "qwen/example-test",
        "groq_configured": True,
        "cloud_egress": True,
    }
    assert "synthetic-test-key" not in json.dumps(cloud)

    monkeypatch.delenv("GROQ_API_KEY")
    local = generation_module.provider_configuration()
    assert local["preferred_provider"] == "ollama"
    assert local["model"] == "local-test-model"
    assert local["cloud_egress"] is False


def test_groq_request_uses_configured_model_and_provider_usage(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("TRUSTCHAIN_CLOUD_MODEL", "qwen/example-test")
    hit = {
        "rule_id": "RBI/2026-27/223:454Y(4)",
        "title": "Contact-hour restriction",
        "text_verbatim": "Synthetic fixture passage.",
    }
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return json.dumps({
                "model": "qwen/example-test",
                "choices": [{"message": {"content": "Contact is allowed during the cited hours [RBI/2026-27/223:454Y(4)]."}}],
                "usage": {"prompt_tokens": 23, "completion_tokens": 11},
            }).encode()

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(generation_module.urllib.request, "urlopen", fake_urlopen)
    result = generate_answer("synthetic question", [], [hit])

    assert captured["url"] == generation_module.GROQ_URL
    assert captured["headers"]["Authorization"] == "Bearer synthetic-test-key"
    assert captured["payload"]["model"] == "qwen/example-test"
    assert captured["payload"]["stream"] is False
    assert captured["timeout"] == 30
    assert result.provider == "groq"
    assert result.model == "qwen/example-test"
    assert result.input_tokens == 23 and result.output_tokens == 11
    assert result.status == "ok"
    assert result.provider_attempts == ("groq",)


def test_invalid_groq_response_falls_back_without_leaking_response_content(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")

    class InvalidResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return bytes([255])

    monkeypatch.setattr(generation_module.urllib.request, "urlopen", lambda *args, **kwargs: InvalidResponse())
    hit = {"rule_id": "RBI/2026-27/223:454Y(4)", "text_verbatim": "Synthetic passage."}

    result = generate_answer("question", [], [hit])

    assert result.status == "retrieval_fallback"
    assert result.fallback_reason == "groq_unavailable"
    assert result.provider is None
    assert result.provider_attempts == ("groq",)
    assert "synthetic-test-key" not in result.answer


def test_auto_provider_falls_back_from_groq_to_ollama(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "auto")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(
        generation_module,
        "_groq_response",
        lambda *args: (_ for _ in ()).throw(generation_module.ProviderUnavailable("offline")),
    )
    monkeypatch.setattr(
        generation_module,
        "_ollama_response",
        lambda *args: ("Local answer [RBI/2026-27/223:454Y(4)].", "qwen-local", 8, 3),
    )
    hit = {"rule_id": "RBI/2026-27/223:454Y(4)", "text_verbatim": "passage"}

    result = generate_answer("question", [], [hit])

    assert result.provider == "ollama"
    assert result.status == "provider_fallback"
    assert result.fallback_reason == "groq_unavailable"
    assert result.provider_attempts == ("groq", "ollama")
    assert result.input_tokens == 8 and result.output_tokens == 3


def test_unsupported_citation_uses_retrieved_passages_and_keeps_actual_usage(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(
        generation_module,
        "_groq_response",
        lambda *args: ("Unsupported answer [RBI/FAKE/1].", "qwen-test", 12, 7),
    )
    hit = {
        "rule_id": "RBI/2026-27/223:454Y(4)",
        "title": "Contact-hour restriction",
        "text_verbatim": "Synthetic retrieved passage.",
    }

    result = generate_answer("question", [], [hit])

    assert result.status == "citation_fallback"
    assert result.citation_check == "unsupported_citation_replaced"
    assert result.provider == "groq"
    assert result.input_tokens == 12 and result.output_tokens == 7
    assert "Unsupported answer" not in result.answer
    assert "Synthetic retrieved passage" in result.answer


def test_no_provider_falls_back_without_fabricated_usage(monkeypatch) -> None:
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    hit = {"rule_id": "RBI/2026-27/223:454Y(4)", "text_verbatim": "Synthetic passage."}

    result = generate_answer("question", [], [hit])

    assert result.status == "retrieval_fallback"
    assert result.fallback_reason == "groq_unconfigured"
    assert result.provider is None and result.model is None
    assert result.input_tokens is None and result.output_tokens is None
    assert result.provider_attempts == ()
