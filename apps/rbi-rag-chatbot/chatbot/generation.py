from __future__ import annotations

import json
import logging
import math
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

LOGGER = logging.getLogger(__name__)
CITATION_RE = re.compile(r"\[(RBI/[^\]\s]+)\]")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
PROVIDER_MODES = {"auto", "groq", "ollama"}


class ProviderUnavailable(RuntimeError):
    pass


@dataclass
class GenerationResult:
    answer: str
    provider: str | None
    model: str | None
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: float | None
    status: str
    citation_check: str
    fallback_reason: str | None = None
    provider_attempts: tuple[str, ...] = ()


def _extractive_answer(
    hits: list[dict[str, Any]],
    reason: str = "No model response was available",
) -> str:
    if not hits:
        return "I couldn't find a relevant passage in the loaded RBI corpus. Try asking about a specific requirement in the source text."
    sections = [f"{reason}, so this is a retrieval-only response from the public RBI text:"]
    for hit in hits[:3]:
        rule_id = str(hit["rule_id"])
        title = str(hit.get("title", "Untitled passage"))
        passage = str(hit.get("text_verbatim", ""))
        sections.append(f"[{rule_id}] {title}\n{passage}")
    return "\n\n".join(sections)


def _prompt(question: str, history: list[dict[str, str]], hits: list[dict[str, Any]]) -> list[dict[str, str]]:
    context = "\n\n".join(
        f"[{hit['rule_id']}] {hit.get('title', '')}\n{hit.get('text_verbatim', '')}"
        for hit in hits
    )
    system = (
        "You are a helpful, plain-English assistant for a local RBI loan-recovery compliance demo. "
        "If the user sends a greeting (such as hi, hello, hey, or thanks) or asks what you can do, "
        "reply warmly and naturally in 1-2 sentences and invite them to ask about RBI rules or test a recovery scenario. "
        "For compliance and policy questions, answer directly in plain language grounded in the supplied passages "
        "and cite relevant rule IDs in square brackets like [RBI/2026-27/223:454Y(4)]. "
        "Do not invent rules, borrower facts, or legal advice.\n\n"
        f"RETRIEVED PASSAGES:\n{context}"
    )
    messages = [{"role": "system", "content": system}]
    messages.extend(history[-6:])
    messages.append({"role": "user", "content": question})
    return messages


def provider_configuration() -> dict[str, Any]:
    mode = os.environ.get("RBI_CHATBOT_PROVIDER", "auto").strip().lower()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_model = os.environ.get("TRUSTCHAIN_CLOUD_MODEL", "").strip() or DEFAULT_GROQ_MODEL
    ollama_model = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
    if mode == "auto":
        preferred = "groq" if groq_key else "ollama"
    elif mode in ("groq", "ollama"):
        preferred = mode
    else:
        preferred = None
    model = groq_model if preferred == "groq" else ollama_model if preferred == "ollama" else None
    return {
        "provider_mode": mode,
        "preferred_provider": preferred,
        "model": model,
        "groq_configured": bool(groq_key),
        "cloud_egress": preferred == "groq",
    }


def _groq_response(
    question: str, history: list[dict[str, str]], hits: list[dict[str, Any]]
) -> tuple[str, str, int | None, int | None]:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ProviderUnavailable("Groq is not configured")
    model = os.environ.get("TRUSTCHAIN_CLOUD_MODEL", "").strip() or DEFAULT_GROQ_MODEL
    payload = json.dumps(
        {
            "model": model,
            "messages": _prompt(question, history, hits),
            "temperature": 0,
            "max_tokens": 512,
            "stream": False,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        GROQ_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "TrustChain-RBI-RAG/0.1",
        },
        method="POST",
    )
    timeout = _request_timeout("RBI_CHATBOT_GROQ_TIMEOUT_SECONDS", "30")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ProviderUnavailable(f"Groq HTTP {exc.code}") from exc
    except (OSError, urllib.error.URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderUnavailable("Groq request failed") from exc
    if not isinstance(data, dict):
        raise ProviderUnavailable("Groq returned an unexpected response")
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderUnavailable("Groq returned an unexpected response") from exc
    if not isinstance(text, str) or not text.strip():
        raise ProviderUnavailable("Groq returned no message content")
    usage_value = data.get("usage")
    usage: dict[str, Any] = usage_value if isinstance(usage_value, dict) else {}
    return (
        text.strip(),
        str(data.get("model") or model),
        _optional_count(usage.get("prompt_tokens")),
        _optional_count(usage.get("completion_tokens")),
    )


def _ollama_response(
    question: str, history: list[dict[str, str]], hits: list[dict[str, Any]]
) -> tuple[str, str, int | None, int | None]:
    base_url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
    timeout = _request_timeout("OLLAMA_TIMEOUT_SECONDS", "45")
    payload = json.dumps(
        {"model": model, "messages": _prompt(question, history, hits), "stream": False},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ProviderUnavailable(f"Ollama HTTP {exc.code}") from exc
    except (OSError, urllib.error.URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderUnavailable("Ollama request failed") from exc
    if not isinstance(data, dict):
        raise ProviderUnavailable("Ollama returned an unexpected response")
    message = data.get("message", {})
    text = message.get("content") if isinstance(message, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise ProviderUnavailable("Ollama returned no message content")
    return (
        text.strip(),
        str(data.get("model") or model),
        _optional_count(data.get("prompt_eval_count")),
        _optional_count(data.get("eval_count")),
    )


def _greeting_reply() -> str:
    return (
        "Hi! I'm the RBI Recovery Compliance Assistant. Ask me any question about RBI/2026-27/223 guidelines "
        "(contact hours, notice periods, distress rules), or try an operational scenario—like a late-night call, "
        "conflicting UPI payment claim, doorstep visit, or fee waiver—and Docket will audit the decision live."
    )


def generate_answer(
    question: str,
    history: list[dict[str, str]],
    hits: list[dict[str, Any]],
) -> GenerationResult:
    from chatbot.audit import is_greeting

    if not hits:
        if is_greeting(question):
            return GenerationResult(
                _greeting_reply(), None, None, None, None, None,
                "ok", "not_applicable", fallback_reason=None,
            )
        return GenerationResult(
            _extractive_answer(hits), None, None, None, None, None,
            "no_context", "not_run", fallback_reason="no_retrieved_passages",
        )

    config = provider_configuration()
    mode = config["provider_mode"]
    preferred = config["preferred_provider"]
    if mode not in PROVIDER_MODES or preferred is None:
        return GenerationResult(
            _extractive_answer(hits, "The configured generation provider is unsupported"),
            None, None, None, None, None, "retrieval_fallback", "not_run",
            fallback_reason="unsupported_provider_mode",
        )
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    providers = ["groq", "ollama"] if mode == "auto" and groq_key else [preferred]
    started = time.perf_counter()
    attempted: list[str] = []
    failed: list[str] = []
    for provider in providers:
        if provider == "groq" and not groq_key:
            continue
        attempted.append(provider)
        try:
            result = _groq_response(question, history, hits) if provider == "groq" else _ollama_response(question, history, hits)
        except ProviderUnavailable:
            LOGGER.warning("RBI chatbot provider unavailable: %s", provider)
            failed.append(provider)
            if mode == "auto":
                continue
            break
        text, model, input_tokens, output_tokens = result
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        allowed = {str(hit["rule_id"]) for hit in hits}
        cited = set(CITATION_RE.findall(text))
        unsupported = cited - allowed
        fallback_reason = f"{failed[0]}_unavailable" if failed else None
        if unsupported:
            return GenerationResult(
                _extractive_answer(hits, "The generated answer cited a source that was not retrieved"),
                provider, model, input_tokens, output_tokens, duration_ms,
                "citation_fallback", "unsupported_citation_replaced",
                fallback_reason="unsupported_citation",
                provider_attempts=tuple(attempted),
            )
        return GenerationResult(
            text, provider, model, input_tokens, output_tokens, duration_ms,
            "provider_fallback" if failed else "ok",
            "passed" if cited else "no_citations",
            fallback_reason=fallback_reason,
            provider_attempts=tuple(attempted),
        )

    duration_ms = round((time.perf_counter() - started) * 1000, 3) if attempted else None
    if failed:
        fallback_reason = "_and_".join(failed) + "_unavailable"
    elif mode == "groq" and not groq_key:
        fallback_reason = "groq_unconfigured"
    else:
        fallback_reason = "no_provider_available"
    LOGGER.info("RBI chatbot used retrieval fallback: %s", fallback_reason)
    if is_greeting(question):
        return GenerationResult(
            _greeting_reply(),
            None, None, None, None, duration_ms, "ok", "not_applicable",
            fallback_reason=None,
            provider_attempts=tuple(attempted),
        )
    return GenerationResult(
        _extractive_answer(hits, "No configured model returned an answer"),
        None, None, None, None, duration_ms, "retrieval_fallback", "not_run",
        fallback_reason=fallback_reason,
        provider_attempts=tuple(attempted),
    )


def _request_timeout(name: str, default: str) -> float:
    try:
        timeout = float(os.environ.get(name, default))
    except ValueError as exc:
        raise ProviderUnavailable("Invalid provider timeout configuration") from exc
    if not math.isfinite(timeout) or timeout <= 0:
        raise ProviderUnavailable("Invalid provider timeout configuration")
    return timeout


def _optional_count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
