from __future__ import annotations

import asyncio
import json
import urllib.request

from app.ai import full_pipeline
from app.ai.providers import generate_json_with_provider, resolve_cloud_provider
from app.ai.ollama_client import OllamaUnavailable
from app.db import get_conn


def _clear_provider_env(monkeypatch) -> None:
    for name in (
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENAI_API_KEY",
        "TRUSTCHAIN_CLOUD_API_KEY",
        "TRUSTCHAIN_LLM_PROVIDER",
        "TRUSTCHAIN_CLOUD_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_groq_is_selected_by_default_when_multiple_cloud_keys_exist(monkeypatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-only")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-only")

    provider = resolve_cloud_provider()

    assert provider is not None
    assert provider[0] == "groq"
    assert provider[2] == "https://api.groq.com/openai/v1"


def test_provider_usage_missing_from_groq_response_stays_unavailable(monkeypatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-only")
    captured: dict = {}

    def fake_post(url, body, headers, timeout=20.0):
        captured["url"] = url
        captured["body"] = body
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "message_text": "Please contact the service desk.",
                                "cited_rule_ids": [],
                                "reasoning_summary": "Synthetic test response.",
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setattr("app.ai.providers.post_json", fake_post)
    response = generate_json_with_provider("synthetic test prompt")

    assert response.provider == "groq"
    assert response.prompt_tokens is None
    assert response.completion_tokens is None
    assert captured["url"].startswith("https://api.groq.com/openai/v1/")
    assert captured["body"]["max_tokens"] == 160


def test_groq_provider_usage_is_propagated_when_reported(monkeypatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-only")

    def fake_post(_url, _body, headers, timeout=20.0):
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "message_text": "Please contact the service desk.",
                                "cited_rule_ids": [],
                                "reasoning_summary": "Synthetic test response.",
                            }
                        )
                    }
                }
            ],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        }

    monkeypatch.setattr("app.ai.providers.post_json", fake_post)
    response = generate_json_with_provider("synthetic test prompt")

    assert response.provider == "groq"
    assert response.prompt_tokens == 12
    assert response.completion_tokens == 8


def test_selected_cloud_failure_uses_template_without_provider_switch(
    monkeypatch, seeded_db, rag_index
) -> None:
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", "cd" * 32)

    def fail_cloud(_prompt):
        raise OllamaUnavailable("synthetic provider failure")

    monkeypatch.setattr(full_pipeline, "is_cloud_configured", lambda: True)
    monkeypatch.setattr(full_pipeline, "cloud_provider_name", lambda: "groq")
    monkeypatch.setattr(full_pipeline, "draft_with_cloud", fail_cloud)
    monkeypatch.setattr(full_pipeline, "is_ollama_reachable", lambda: True)
    monkeypatch.setattr(
        full_pipeline,
        "draft_with_ollama",
        lambda _prompt: (_ for _ in ()).throw(AssertionError("must not switch providers")),
    )

    conn = get_conn(seeded_db)
    try:
        result = asyncio.run(
            full_pipeline.run_full_pipeline(
                "C-0001",
                "whatsapp_message",
                "2026-12-02T10:00:00+05:30",
                conn,
                rag_index,
            )
        )
    finally:
        conn.close()

    assert result.provider == "groq"
    assert result.model == full_pipeline.TEMPLATE_MODEL
    assert result.prompt_tokens is None
    assert result.completion_tokens is None
    assert result.final_action == result.det.final_action
    llm_span = next(span for span in result.spans if span["id"] == "llm")
    assert llm_span["status"] == "warn"
    assert "usage not reported" in llm_span["summary"]
