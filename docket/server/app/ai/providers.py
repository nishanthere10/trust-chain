"""Model-agnostic LLM provider layer supporting cloud and local runtimes equally.

Supported providers:
- Cloud: Gemini, OpenAI, Anthropic, Groq, OpenRouter, custom OpenAI-compatible
- Local: Ollama (local or remote ``OLLAMA_HOST``)
- Deterministic fallback: template path when no provider is configured/reachable
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

DEFAULT_OLLAMA_MODEL = os.environ.get("TRUSTCHAIN_OLLAMA_MODEL", "qwen2.5:1.5b")

OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")


class ProviderUnavailable(RuntimeError):
    """Raised when an LLM provider is unconfigured, unreachable, or returns invalid output."""


class DraftOutput(BaseModel):
    message_text: str
    cited_rule_ids: list[str] = []
    reasoning_summary: str = ""


@dataclass
class DraftResponse:
    draft: DraftOutput
    prompt_tokens: int | None
    completion_tokens: int | None
    model: str
    provider: str = "unknown"


def _usage_count(usage: dict[str, Any], field: str) -> int | None:
    if not isinstance(usage, dict):
        return None
    value = usage.get(field)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return None


def strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    return text


def post_json(
    url: str, body: dict[str, Any], headers: dict[str, str], timeout: float = 20.0
) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "TrustChain-AI/0.1",
            **headers,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:300]
        raise ProviderUnavailable(f"LLM HTTP {exc.code}: {detail or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderUnavailable(f"LLM request failed: {exc}") from exc


def resolve_cloud_provider(
    preferred_provider: str | None = None,
    model_override: str | None = None,
) -> tuple[str, str, str, str] | None:
    """Return ``(provider_kind, api_key, base_url, model)`` for the first configured cloud key."""
    candidates = [
        ("gemini", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta", "gemini-2.5-flash"),
        ("anthropic", "ANTHROPIC_API_KEY", "https://api.anthropic.com/v1", "claude-3-5-haiku-latest"),
        ("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1", "llama-3.1-8b-instant"),
        ("openrouter", "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "qwen/qwen-2.5-7b-instruct"),
        ("openai", "OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
        (
            "openai_compat",
            "TRUSTCHAIN_CLOUD_API_KEY",
            os.environ.get("TRUSTCHAIN_CLOUD_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            "gpt-4o-mini",
        ),
    ]
    if preferred_provider is None:
        preferred_provider = os.environ.get("TRUSTCHAIN_LLM_PROVIDER", "groq").strip().lower()
    if preferred_provider != "ollama":
        candidates = sorted(candidates, key=lambda c: 0 if c[0] == preferred_provider else 1)
    else:
        candidates = []

    for kind, env_var, base_url, default_model in candidates:
        key = os.environ.get(env_var, "").strip()
        if not key:
            continue
        if preferred_provider and preferred_provider != kind:
            continue
        model = (model_override or os.environ.get("TRUSTCHAIN_CLOUD_MODEL") or default_model).strip()
        return (kind, key, base_url, model)
    return None


def is_ollama_reachable(timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def available_providers() -> list[dict[str, Any]]:
    """Report all configured online and local providers for /health and SDK discovery."""
    found: list[dict[str, Any]] = []
    for name in ("gemini", "anthropic", "groq", "openrouter", "openai", "openai_compat"):
        cfg = resolve_cloud_provider(preferred_provider=name)
        if cfg is not None:
            found.append({"provider": cfg[0], "mode": "online", "model": cfg[3], "ready": True})
    ollama_ok = is_ollama_reachable(timeout=0.5)
    found.append(
        {
            "provider": "ollama",
            "mode": "local",
            "model": DEFAULT_OLLAMA_MODEL,
            "ready": ollama_ok,
        }
    )
    found.append(
        {
            "provider": "deterministic_template",
            "mode": "deterministic",
            "model": "deterministic_template",
            "ready": True,
        }
    )
    return found


def generate_json_with_provider(
    prompt: str,
    *,
    provider: str | None = None,
    model: str | None = None,
) -> DraftResponse:
    """Invoke any configured cloud or local provider and validate JSON into DraftOutput."""
    if provider == "ollama":
        return _call_ollama(prompt, model=model or DEFAULT_OLLAMA_MODEL)

    cfg = resolve_cloud_provider(preferred_provider=provider, model_override=model)
    if cfg is not None:
        return _call_cloud(prompt, *cfg)

    if provider is None and is_ollama_reachable():
        return _call_ollama(prompt, model=model or DEFAULT_OLLAMA_MODEL)

    raise ProviderUnavailable("No online or local LLM provider is configured/reachable")


def _call_cloud(
    prompt: str, kind: str, api_key: str, base_url: str, model: str
) -> DraftResponse:
    if kind == "gemini":
        url = f"{base_url}/models/{model}:generateContent?key={api_key}"
        data = post_json(
            url,
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
            },
            headers={},
        )
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            in_tok = _usage_count(usage, "promptTokenCount")
            out_tok = _usage_count(usage, "candidatesTokenCount")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected Gemini payload: {exc}") from exc
    elif kind == "anthropic":
        url = f"{base_url}/messages"
        data = post_json(
            url,
            {
                "model": model,
                "max_tokens": 512,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            },
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
        )
        try:
            text = data["content"][0]["text"]
            usage = data.get("usage", {})
            in_tok = _usage_count(usage, "input_tokens")
            out_tok = _usage_count(usage, "output_tokens")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected Anthropic payload: {exc}") from exc
    else:
        url = f"{base_url}/chat/completions"
        data = post_json(
            url,
            {
                "model": model,
                "temperature": 0,
                "max_tokens": 160,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            },
            headers={"Authorization": f"Bearer {api_key}"},
        )
        try:
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            in_tok = _usage_count(usage, "prompt_tokens")
            out_tok = _usage_count(usage, "completion_tokens")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected OpenAI-compatible payload: {exc}") from exc

    try:
        parsed = DraftOutput.model_validate_json(strip_json_fences(text))
    except Exception as exc:
        raise ProviderUnavailable(f"Invalid JSON draft from {kind}: {exc}") from exc

    return DraftResponse(
        draft=parsed,
        prompt_tokens=in_tok,
        completion_tokens=out_tok,
        model=model,
        provider=kind,
    )


def _call_ollama(prompt: str, model: str = DEFAULT_OLLAMA_MODEL) -> DraftResponse:
    data = post_json(
        f"{OLLAMA_URL}/api/generate",
        {
            "model": model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_predict": 160, "top_p": 0.9},
        },
        headers={},
    )
    try:
        parsed = DraftOutput.model_validate_json(strip_json_fences(data["response"]))
    except Exception as exc:
        raise ProviderUnavailable(f"Invalid JSON draft from Ollama: {exc}") from exc

    return DraftResponse(
        draft=parsed,
        prompt_tokens=_usage_count(data, "prompt_eval_count"),
        completion_tokens=_usage_count(data, "eval_count"),
        model=model,
        provider="ollama",
    )


# ── Plain-text completion (read-only explanations, e.g. trace Q&A) ──────────
# Separate from the draft path above on purpose: drafts are JSON-constrained at
# 160 tokens for the decision pipeline, while explanations need free text at a
# higher budget. Neither path modifies the other.


@dataclass
class TextResponse:
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None
    model: str
    provider: str = "unknown"


def _call_cloud_text(
    prompt: str,
    kind: str,
    api_key: str,
    base_url: str,
    model: str,
    max_tokens: int = 600,
) -> TextResponse:
    """Free-text completion against a configured cloud provider (temperature 0)."""
    if kind == "gemini":
        url = f"{base_url}/models/{model}:generateContent?key={api_key}"
        data = post_json(
            url,
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0, "maxOutputTokens": max_tokens},
            },
            headers={},
        )
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            in_tok = _usage_count(usage, "promptTokenCount")
            out_tok = _usage_count(usage, "candidatesTokenCount")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected Gemini payload: {exc}") from exc
    elif kind == "anthropic":
        url = f"{base_url}/messages"
        data = post_json(
            url,
            {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            },
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
        )
        try:
            text = data["content"][0]["text"]
            usage = data.get("usage", {})
            in_tok = _usage_count(usage, "input_tokens")
            out_tok = _usage_count(usage, "output_tokens")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected Anthropic payload: {exc}") from exc
    else:
        # OpenAI-compatible (Groq/OpenRouter/OpenAI/custom): plain text, no
        # response_format constraint, so the model answers in prose.
        url = f"{base_url}/chat/completions"
        data = post_json(
            url,
            {
                "model": model,
                "temperature": 0,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            headers={"Authorization": f"Bearer {api_key}"},
        )
        try:
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            in_tok = _usage_count(usage, "prompt_tokens")
            out_tok = _usage_count(usage, "completion_tokens")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable(f"Unexpected OpenAI-compatible payload: {exc}") from exc

    if not isinstance(text, str) or not text.strip():
        raise ProviderUnavailable(f"Empty text completion from {kind}")
    return TextResponse(
        text=text.strip(),
        prompt_tokens=in_tok,
        completion_tokens=out_tok,
        model=model,
        provider=kind,
    )


def _call_ollama_text(
    prompt: str, model: str = DEFAULT_OLLAMA_MODEL, max_tokens: int = 600
) -> TextResponse:
    data = post_json(
        f"{OLLAMA_URL}/api/generate",
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "num_predict": max_tokens, "top_p": 0.9},
        },
        headers={},
    )
    text = data.get("response")
    if not isinstance(text, str) or not text.strip():
        raise ProviderUnavailable("Empty text completion from Ollama")
    return TextResponse(
        text=text.strip(),
        prompt_tokens=_usage_count(data, "prompt_eval_count"),
        completion_tokens=_usage_count(data, "eval_count"),
        model=model,
        provider="ollama",
    )


def complete_text(
    prompt: str,
    *,
    provider: str | None = None,
    model: str | None = None,
    max_tokens: int = 600,
) -> TextResponse:
    """Invoke any configured cloud or local provider for a free-text answer.

    Raises ``ProviderUnavailable`` when nothing is configured/reachable; the
    caller decides how to surface that (the ask endpoint maps it to 503).
    """
    if provider == "ollama":
        return _call_ollama_text(prompt, model=model or DEFAULT_OLLAMA_MODEL, max_tokens=max_tokens)

    cfg = resolve_cloud_provider(preferred_provider=provider, model_override=model)
    if cfg is not None:
        return _call_cloud_text(prompt, *cfg, max_tokens=max_tokens)

    if provider is None and is_ollama_reachable():
        return _call_ollama_text(prompt, model=model or DEFAULT_OLLAMA_MODEL, max_tokens=max_tokens)

    raise ProviderUnavailable("No online or local LLM provider is configured/reachable")
