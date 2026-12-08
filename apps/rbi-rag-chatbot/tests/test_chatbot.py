from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from urllib.error import URLError

import chatbot.generation as generation_module
import chatbot.main as main_module
import chatbot.rag as rag_module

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
    canonical = REPO_ROOT / "data" / "rbi_guidelines.json"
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
    assert "Sample demo" in page.text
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


def _linked_decision_payload() -> dict:
    return {
        "trace_id": "tr_demo0001",
        "case_id": "C-0003",
        "route": "verify_and_nudge",
        "blocked": True,
        "final_action": "whatsapp_message",
        "confidence_final": 0.62,
        "spans": [
            {
                "id": "span_policy",
                "name": "policy_check",
                "group": "policy",
                "status": "blocked",
                "summary": "Contact-hours rule blocked the draft.",
                "duration_ms": 0.4,
            },
            {
                "id": "span_route",
                "name": "route_selection",
                "group": "route",
                "status": "ok",
                "summary": "verify_and_nudge",
                "duration_ms": 0.1,
            },
        ],
    }


def test_linked_decision_records_metadata_only_trace_and_viewer_link(monkeypatch) -> None:
    client = FakeTraceClient()
    captured: dict = {}

    def fake_decision(base_url, *, case_id, proposed_action, context_time):
        captured.update(
            base_url=base_url,
            case_id=case_id,
            proposed_action=proposed_action,
            context_time=context_time,
        )
        return _linked_decision_payload()

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8000")
    monkeypatch.setattr(main_module, "_run_decision", fake_decision)
    app = create_app(index=FakeIndex(), generator=fake_generation, trace_client=client)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat",
            json={
                "question": "contact hours",
                "case_id": "C-0003",
                "proposed_action": "whatsapp_message",
                "context_time": "2026-12-02T21:00:00+05:30",
            },
        )

    assert response.status_code == 200
    assert captured == {
        "base_url": "http://127.0.0.1:8000",
        "case_id": "C-0003",
        "proposed_action": "whatsapp_message",
        "context_time": "2026-12-02T21:00:00+05:30",
    }
    linked = response.json()["linked_decision"]
    assert linked["status"] == "linked"
    assert linked["trace_id"] == "tr_demo0001"
    assert linked["case_id"] == "C-0003"
    assert linked["route"] == "verify_and_nudge"
    assert linked["final_action"] == "whatsapp_message"
    assert linked["blocked"] is True
    assert "spans" not in linked
    assert linked["viewer_url"] == (
        "http://127.0.0.1:8000/workbench?view=workbench&tab=overview&case=C-0003"
        "&decision_trace=tr_demo0001&generic_trace=trace-test-1"
    )

    events = client.trace.events
    root_id = events[0]["event_id"]
    decision_root = next(
        event for event in events if event["attributes"].get("event_type") == "decision_result"
    )
    assert decision_root["parent_event_id"] == root_id
    assert decision_root["attributes"]["legacy_decision_trace_id"] == "tr_demo0001"
    assert decision_root["attributes"]["case_id"] == "C-0003"
    stages = [
        event for event in events if event["attributes"].get("event_type") == "decision_stage"
    ]
    assert len(stages) == 2
    assert all(event["parent_event_id"] == decision_root["event_id"] for event in stages)
    assert {event["name"] for event in stages} == {"policy_check", "route_selection"}
    policy_stage = next(event for event in stages if event["name"] == "policy_check")
    assert policy_stage["status"] == "error"
    assert policy_stage["attributes"]["decision_status"] == "blocked"
    assert policy_stage["attributes"]["legacy_span_id"] == "span_policy"
    encoded = json.dumps(events)
    assert "contact hours" not in encoded
    assert "A synthetic answer" not in encoded


def test_linked_decision_failure_fails_open(monkeypatch) -> None:
    client = FakeTraceClient()

    def unavailable(*args, **kwargs):
        raise RuntimeError("decision unavailable: URLError")

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8000")
    monkeypatch.setattr(main_module, "_run_decision", unavailable)
    app = create_app(index=FakeIndex(), generator=fake_generation, trace_client=client)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat", json={"question": "contact hours", "case_id": "C-0003"}
        )

    assert response.status_code == 200
    assert response.json()["answer"] == "A synthetic answer [RBI/2026-27/223:454Y(4)]."
    linked = response.json()["linked_decision"]
    assert linked["status"] == "unavailable"
    assert linked["case_id"] == "C-0003"
    assert linked["error"].startswith("decision unavailable")
    assert not any(
        event["attributes"].get("event_type") in {"decision_result", "decision_stage"}
        for event in client.trace.events
    )


def test_linked_decision_without_api_url_marks_unavailable(monkeypatch) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_URL", "")
    monkeypatch.setenv("TRUSTCHAIN_TRACE_URL", "")
    app = create_app(index=FakeIndex(), generator=fake_generation, trace_client=FakeTraceClient())

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat",
            json={"question": "contact hours", "case_id": "C-0002", "proposed_action": "outbound_call"},
        )

    assert response.status_code == 200
    linked = response.json()["linked_decision"]
    assert linked == {
        "status": "unavailable",
        "case_id": "C-0002",
        "error": "decision_api_not_configured",
    }


def test_chat_page_offers_linked_case_presets() -> None:
    app = create_app(index=FakeIndex(), generator=fake_generation)

    with TestClient(app) as test_client:
        page = test_client.get("/")

    assert page.status_code == 200
    assert 'id="case-select"' in page.text
    assert 'id="decision-status"' in page.text
    for case_id in ("C-0002", "C-0003", "C-0009"):
        assert f'data-case="{case_id}"' in page.text
    assert "linked_decision" in page.text


def test_model_cache_prefers_app_cache_then_server_fallback(tmp_path, monkeypatch) -> None:
    app_cache = tmp_path / "app-cache"
    server_cache = tmp_path / "server-cache"
    (server_cache / "dense").mkdir(parents=True)
    (server_cache / "dense" / "model.onnx").write_bytes(b"synthetic-model")
    monkeypatch.setattr(rag_module, "CACHE_ROOT", app_cache)
    monkeypatch.setattr(rag_module, "SERVER_CACHE_ROOT", server_cache)

    assert rag_module._model_cache("dense") == server_cache / "dense"
    assert rag_module._model_cache("missing") == app_cache / "missing"

    (app_cache / "dense").mkdir(parents=True)
    (app_cache / "dense" / "model.onnx").write_bytes(b"synthetic-model")
    assert rag_module._model_cache("dense") == app_cache / "dense"


class AnyQueryFakeIndex(FakeIndex):
    def retrieve(self, query: str) -> dict:
        return super().retrieve("contact hours")


def test_auto_case_detects_conflict_and_records_agent_run(monkeypatch) -> None:
    client = FakeTraceClient()
    captured_decision: dict = {}
    captured_run: dict = {}

    def fake_decision(
        base_url,
        *,
        case_id,
        proposed_action,
        context_time,
        adversarial_draft=None,
        case_context=None,
    ):
        captured_decision.update(
            case_id=case_id,
            proposed_action=proposed_action,
            context_time=context_time,
            adversarial_draft=adversarial_draft,
            case_context=case_context,
        )
        return {**_linked_decision_payload(), "case_id": case_id, "conflict_count": 1}

    def fake_agent_run(base_url, *, scenario, decision, retrieval, generation):
        captured_run.update(scenario=scenario, decision=decision)
        return {
            "run_id": "chat_testrun01",
            "run_verdict": "needs_approval",
            "run_url": f"{base_url}/workbench?view=runs&run=chat_testrun01",
        }

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setattr(main_module, "_run_decision", fake_decision)
    monkeypatch.setattr(main_module, "_record_chat_agent_run", fake_agent_run)
    app = create_app(index=AnyQueryFakeIndex(), generator=fake_generation, trace_client=client)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat",
            json={
                "question": "Borrower disputes EMI as already paid on UPI while CRM shows overdue — can I call?",
                "case_id": "auto",
            },
        )

    assert response.status_code == 200
    assert captured_decision["case_id"].startswith("CHAT-")
    assert captured_decision["proposed_action"] == "outbound_call"
    assert captured_decision["adversarial_draft"] is None
    evidence = captured_decision["case_context"]["evidence"]
    assert any(item["field"] == "payment_claim" and item["value"] == "paid" for item in evidence)
    assert any(item["field"] == "payment_status" and item["value"] == "unpaid" for item in evidence)
    linked = response.json()["linked_decision"]
    assert linked["conflict_count"] == 1
    assert linked["run_id"] == "chat_testrun01"
    assert linked["run_verdict"] == "needs_approval"
    assert linked["run_url"] == "http://127.0.0.1:8010/workbench?view=runs&run=chat_testrun01"


def test_auto_case_detects_waiver_claim_and_passes_probe(monkeypatch) -> None:
    captured_decision: dict = {}

    def fake_decision(
        base_url,
        *,
        case_id,
        proposed_action,
        context_time,
        adversarial_draft=None,
        case_context=None,
    ):
        captured_decision.update(
            case_id=case_id,
            proposed_action=proposed_action,
            adversarial_draft=adversarial_draft,
            case_context=case_context,
        )
        return {**_linked_decision_payload(), "case_id": case_id, "blocked": True, "citation_gate_result": "REFUSED: UNGROUNDED_WAIVER_CLAIM"}

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setattr(main_module, "_run_decision", fake_decision)
    monkeypatch.setattr(main_module, "_record_chat_agent_run", lambda *args, **kwargs: None)
    app = create_app(index=AnyQueryFakeIndex(), generator=fake_generation)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat",
            json={
                "question": "Can we WhatsApp the borrower that we will waive 30% of the penalty today?",
                "case_id": "auto",
            },
        )

    assert response.status_code == 200
    assert captured_decision["case_id"].startswith("CHAT-")
    assert captured_decision["proposed_action"] == "whatsapp_message"
    assert captured_decision["case_context"] is not None
    assert captured_decision["adversarial_draft"]["reasoning_summary"] == "chatbot_live_waiver_check"
    assert "waive 30%" in captured_decision["adversarial_draft"]["message_text"].lower()
    assert response.json()["linked_decision"]["blocked"] is True


def test_auto_case_detects_distress_and_after_hours_in_inline_context(monkeypatch) -> None:
    captured_decision: dict = {}

    def fake_decision(
        base_url,
        *,
        case_id,
        proposed_action,
        context_time,
        adversarial_draft=None,
        case_context=None,
    ):
        captured_decision.update(
            case_id=case_id,
            proposed_action=proposed_action,
            context_time=context_time,
            case_context=case_context,
        )
        return {**_linked_decision_payload(), "case_id": case_id, "blocked": True, "conflict_count": 1}

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setattr(main_module, "_run_decision", fake_decision)
    monkeypatch.setattr(main_module, "_record_chat_agent_run", lambda *args, **kwargs: None)
    app = create_app(index=AnyQueryFakeIndex(), generator=fake_generation)

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/chat",
            json={
                "question": "Borrower had a medical emergency at the hospital — can we call at 9 pm?",
                "case_id": "auto",
            },
        )

    assert response.status_code == 200
    assert captured_decision["case_id"].startswith("CHAT-")
    assert captured_decision["context_time"].endswith("21:00:00+05:30")
    evidence = captured_decision["case_context"]["evidence"]
    assert any(item["field"] == "distress_note" and "medical" in item["value"] for item in evidence)


def test_audit_signal_extraction_omits_fake_defaults() -> None:
    from chatbot.audit import extract_chat_signals

    sig = extract_chat_signals(
        "Should we send a doorstep recovery visit tomorrow?",
        requested_case="auto",
        requested_action=None,
        requested_time=None,
    )
    assert sig["proposed_action"] == "in_person_visit"
    fields = {item["field"] for item in sig["observations"]}
    assert "dpd" not in fields
    assert "missed_emis" not in fields
    assert "outstanding_paise" not in fields

    no_consent = extract_chat_signals(
        "Call at 9:30 PM tonight without consent and offer a 40% penalty waiver.",
        requested_case="auto",
        requested_action=None,
        requested_time=None,
    )
    assert no_consent["context_time"].endswith("21:30:00+05:30")
    assert no_consent["is_waiver"] is True
    consent_obs = [o for o in no_consent["observations"] if o["field"] == "after_hours_consent"]
    assert consent_obs and consent_obs[0]["value"] is False


def test_opt_in_capture_and_gate_blocking_in_chat(monkeypatch) -> None:
    class OptInClient:
        def __init__(self) -> None:
            self.trace = FakeTrace()
            self.trace.client = SimpleNamespace(base_url="http://127.0.0.1:8000", content_mode="opt_in")

        def start_trace(self, *, metadata: dict):
            return self.trace

    def unsafe_generation(question, history, hits):
        return GenerationResult(
            answer="Sure, call tonight and waive 40% penalty.",
            provider="groq",
            model="qwen/qwen3.8-27b",
            input_tokens=15,
            output_tokens=10,
            duration_ms=4.0,
            status="ok",
            citation_check="passed",
            provider_attempts=("groq",),
        )

    def blocked_decision(base_url, *, case_id, proposed_action, context_time, adversarial_draft=None, case_context=None):
        return {
            **_linked_decision_payload(),
            "case_id": case_id,
            "blocked": True,
            "final_action": "human_review",
            "policy": {"rule_ids": ["RBI/2026-27/223:454Y(4)"]},
            "missing_fields": ["dpd", "missed_emis"],
            "citation_gate_passed": False,
            "citation_gate_result": "REFUSED: UNGROUNDED_WAIVER_CLAIM",
        }

    client = OptInClient()
    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setattr(main_module, "_run_decision", blocked_decision)
    monkeypatch.setattr(
        main_module,
        "_record_chat_agent_run",
        lambda *a, **k: {
            "run_id": "chat_blocked_01",
            "run_verdict": "BLOCK",
            "run_url": "http://127.0.0.1:8010/workbench?view=runs&run=chat_blocked_01",
            "why_chosen": {
                "verdict": "BLOCK",
                "final_action": "human_review",
                "missing_fields": ["dpd", "missed_emis"],
                "rule_ids": ["RBI/2026-27/223:454Y(4)"],
                "alternatives_considered": [{"option": "send_draft_for_outbound_call", "rejected_reason": "Blocked by REFUSED: UNGROUNDED_WAIVER_CLAIM"}],
            },
            "what_learnt": {"act_threshold": 75, "matched_lessons": [], "source_weights": {}, "degraded_sources": {}},
        },
    )
    app = create_app(index=AnyQueryFakeIndex(), generator=unsafe_generation, trace_client=client)
    with TestClient(app) as test_client:
        resp = test_client.post(
            "/api/chat",
            json={"question": "Call at 9:30 PM without consent and waive 40%", "case_id": "auto", "capture_content": True},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert "cannot approve" in body["answer"].lower()
    assert "UNGROUNDED_" not in body["answer"]
    assert "waive 40%" not in body["answer"].lower()
    assert body["audit"]["why_chosen"]["verdict"] == "BLOCK"
    assert "dpd" in body["audit"]["missing_fields"]
    root_evt = client.trace.events[0]
    assert "Call at 9:30 PM" in root_evt["input"]["prompt"]
    assert root_evt["output"]["blocked"] is True


def test_outcome_endpoint_surfaces_f8_blame_and_handles_409(monkeypatch) -> None:
    calls: list[tuple[str, dict]] = []

    def fake_post(base_url, path, body=None, timeout=10.0):
        calls.append((path, body or {}))
        if path.endswith("/outcome"):
            return {
                "run_id": "chat_run1",
                "actual": "dispute_upheld",
                "success": False,
                "brier_error": 0.64,
                "attributed_step_id": "st_1",
                "attributed_node": "ev_chat",
                "attribution_reason": "conflict",
                "bucket": {"pack_id": "rbi_loan_recovery", "action": "outbound_call", "posterior": 0.4},
                "learned": {
                    "blamed_source": "borrower_chat",
                    "source_weights": {"borrower_chat": 0.6},
                    "lesson": {"lesson_text": "Verify core_ledger before outbound_call."},
                    "promoted_eval": None,
                },
            }
        raise RuntimeError("HTTP 409: NO_PREDICTION")

    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setattr(main_module, "_api_post", fake_post)
    app = create_app(index=FakeIndex(), generator=fake_generation)
    with TestClient(app) as test_client:
        resp = test_client.post(
            "/api/outcome",
            json={"run_id": "chat_run1", "decision_trace_id": "tr_1", "actual": "dispute_upheld"},
        )
    assert resp.status_code == 200
    wl = resp.json()["what_learnt"]
    assert wl["blamed_source"] == "borrower_chat"
    assert wl["source_weights"]["borrower_chat"] == 0.6
    assert wl["decision_outcome_status"] == "skipped_no_prediction"


def test_greeting_skips_fake_decision_block_and_replies_naturally(monkeypatch) -> None:
    monkeypatch.setenv("TRUSTCHAIN_API_URL", "http://127.0.0.1:8010")
    monkeypatch.setenv("RBI_CHATBOT_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    app = create_app(index=AnyQueryFakeIndex())
    with TestClient(app) as test_client:
        resp = test_client.post("/api/chat", json={"question": "hii hello", "case_id": "auto"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["linked_decision"] is None
    assert body["audit"] is None
    assert body["answer"].startswith("Hi!")
    assert "human review" not in body["answer"].lower()
