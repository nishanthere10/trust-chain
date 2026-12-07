"""P4 trace-ask contract: text-only Q&A, citation audit, read-only proof."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main
from app.ai import providers
from app.ai.rag import RetrievalIndex
from app.db import get_conn
from scripts.seed import seed

TEST_KEY = "ab" * 32
TRACE_PATH = "/api/v1/debug/traces"
STARTED = "2026-12-03T10:00:00+05:30"
ASK_FIELDS = {
    "trace_id",
    "answer",
    "citations",
    "grounded",
    "provider",
    "model",
    "prompt_tokens",
    "completion_tokens",
    "latency_ms",
}
FORBIDDEN_FIELDS = {"action", "decision", "score", "approved", "blocked", "route"}


class _Prebuilt:
    def __init__(self, inner: RetrievalIndex) -> None:
        self._inner = inner

    def build(self) -> None:
        return None

    def __getattr__(self, name):
        return getattr(self._inner, name)


@dataclass
class AskApi:
    client: TestClient
    db_path: Path
    index: RetrievalIndex


@pytest.fixture
def ask_api(tmp_path, monkeypatch, rag_index: RetrievalIndex) -> AskApi:
    db_path = tmp_path / "ask.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.delenv("TRUSTCHAIN_API_TOKEN", raising=False)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    seed(db_path)
    with TestClient(app_main.app, raise_server_exceptions=False) as client:
        yield AskApi(client, db_path, rag_index)


def _event(event_id: str, *, parent_event_id: str | None = None, status: str = "ok"):
    return {
        "event_id": event_id,
        "parent_event_id": parent_event_id,
        "kind": "model",
        "name": f"call-{event_id}",
        "status": status,
        "started_at": STARTED,
        "ended_at": "2026-12-03T10:00:00.012+05:30",
        "duration_ms": 12,
        "provider": "example-provider",
        "model": "example-model",
        "input_tokens": 14,
        "output_tokens": 6,
        "attributes": {"attempt": 1},
    }


def _create_trace(api: AskApi) -> str:
    created = api.client.post(
        TRACE_PATH,
        headers={"Idempotency-Key": "ask-create-1"},
        json={
            "project_id": "synthetic-demo",
            "app_name": "sample-agent",
            "started_at": STARTED,
            "content_mode": "metadata_only",
            "metadata": {"environment": "test"},
        },
    )
    assert created.status_code == 201, created.text
    trace_id = created.json()["trace_id"]
    events = api.client.post(
        f"{TRACE_PATH}/{trace_id}/events",
        json={"events": [_event("evt_one"), _event("evt_two", parent_event_id="evt_one")]},
    )
    assert events.status_code == 200, events.text
    done = api.client.post(
        f"{TRACE_PATH}/{trace_id}/complete", json={"capture_status": "complete"}
    )
    assert done.status_code == 200, done.text
    return trace_id


def _patch_answer(monkeypatch, text: str) -> list[str]:
    """Fake the text provider; returns a log of prompts seen."""
    seen: list[str] = []

    def fake(prompt, *, provider=None, model=None, max_tokens=600):
        seen.append(prompt)
        return providers.TextResponse(
            text=text,
            prompt_tokens=100,
            completion_tokens=40,
            model="test-model",
            provider="groq",
        )

    monkeypatch.setattr(providers, "complete_text", fake)
    return seen


def _ask(api: AskApi, trace_id: str, question: str = "Why did this trace fail?"):
    return api.client.post(
        f"/api/v1/traces/{trace_id}/ask", json={"question": question}
    )


def _table_counts(db_path: Path) -> dict[str, int]:
    conn = get_conn(db_path)
    try:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {
            name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in names
        }
    finally:
        conn.close()


def test_ask_returns_cited_answer_with_exact_shape(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)
    rule_id = ask_api.index.rules[0]["rule_id"]
    seen = _patch_answer(
        monkeypatch,
        f"The model call failed at [event:evt_two] under [rule:{rule_id}].",
    )

    response = _ask(ask_api, trace_id)
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == ASK_FIELDS
    assert not (set(data) & FORBIDDEN_FIELDS)
    assert data["trace_id"] == trace_id
    assert data["answer"].startswith("The model call failed")
    assert data["citations"]["events"] == ["evt_two"]
    assert data["citations"]["rules"] == [rule_id]
    assert data["grounded"] is True
    assert data["provider"] == "groq"
    assert data["model"] == "test-model"
    assert data["prompt_tokens"] == 100
    assert data["completion_tokens"] == 40
    assert isinstance(data["latency_ms"], (int, float)) and data["latency_ms"] >= 0
    assert response.headers.get("cache-control") == "no-store"
    # the prompt carries the recorded trace and retrieved rule excerpts
    assert len(seen) == 1
    assert "evt_two" in seen[0]
    assert "RULE EXCERPTS:" in seen[0]
    assert "[rule:" in seen[0]


def test_ask_unknown_trace_is_404_and_never_calls_the_provider(ask_api, monkeypatch):
    seen = _patch_answer(monkeypatch, "should not be used")

    response = _ask(ask_api, "trace_does_not_exist")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "TRACE_NOT_FOUND"
    assert seen == []


def test_ask_rejects_overlong_question(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)
    _patch_answer(monkeypatch, "unused")

    response = _ask(ask_api, trace_id, question="x" * 501)
    assert response.status_code == 422


def test_ask_without_provider_is_an_honest_503(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)

    def unavailable(prompt, *, provider=None, model=None, max_tokens=600):
        raise providers.ProviderUnavailable(
            "No online or local LLM provider is configured/reachable"
        )

    monkeypatch.setattr(providers, "complete_text", unavailable)
    response = _ask(ask_api, trace_id)
    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "PROVIDER_UNAVAILABLE"
    assert "No online or local LLM provider" in body["detail"]


def test_ask_flags_hallucinated_citations_as_ungrounded(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)
    _patch_answer(
        monkeypatch,
        "It failed at [event:evt_ghost] because of [rule:RBI/0000-00/999:Ghost(0)].",
    )

    response = _ask(ask_api, trace_id)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["grounded"] is False
    assert data["citations"]["events"] == ["evt_ghost"]
    assert data["citations"]["rules"] == ["RBI/0000-00/999:Ghost(0)"]


def test_ask_never_cites_without_any_citation(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)
    _patch_answer(monkeypatch, "Something vague happened.")

    response = _ask(ask_api, trace_id)
    assert response.status_code == 200
    data = response.json()
    assert data["citations"] == {"events": [], "rules": []}
    assert data["grounded"] is False


def test_ask_is_strictly_read_only(ask_api, monkeypatch):
    trace_id = _create_trace(ask_api)
    rule_id = ask_api.index.rules[0]["rule_id"]
    _patch_answer(monkeypatch, f"Recorded at [event:evt_one] under [rule:{rule_id}].")

    before = _table_counts(ask_api.db_path)
    response = _ask(ask_api, trace_id)
    after = _table_counts(ask_api.db_path)
    assert response.status_code == 200, response.text
    assert before == after


def test_ask_works_for_saved_decision_traces(ask_api, monkeypatch):
    run = ask_api.client.post(
        "/api/v1/decisions/run",
        json={
            "case_id": "C-0001",
            "proposed_action": "outbound_call",
            "context_time": "2026-12-02T10:00:00+05:30",
        },
    )
    assert run.status_code == 200, run.text
    trace_id = run.json()["trace_id"]

    rule_id = ask_api.index.rules[0]["rule_id"]
    _patch_answer(monkeypatch, f"The saved decision followed [rule:{rule_id}].")

    response = _ask(ask_api, trace_id, question="What rule decided this case?")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["trace_id"] == trace_id
    assert data["citations"]["rules"] == [rule_id]
    assert data["grounded"] is True


def test_complete_text_refuses_when_nothing_is_configured(monkeypatch):
    monkeypatch.setattr(providers, "resolve_cloud_provider", lambda **kwargs: None)
    monkeypatch.setattr(providers, "is_ollama_reachable", lambda timeout=1.0: False)

    with pytest.raises(providers.ProviderUnavailable):
        providers.complete_text("explain this trace")
