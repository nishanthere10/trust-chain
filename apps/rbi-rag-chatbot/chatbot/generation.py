from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

LOGGER = logging.getLogger(__name__)
CITATION_RE = re.compile(r"\[(RBI/[^\]\s]+)\]")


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


def _extractive_answer(
    hits: list[dict[str, Any]],
    reason: str = "Local Ollama is unavailable",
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
        "You answer questions about a public RBI circular using only the supplied passages. "
        "Cite factual claims with the exact rule ID in square brackets, such as [RBI/2026-27/223:454Y(4)]. "
        "If the passages do not answer the question, say so. Do not invent rules, borrower facts, or legal advice. "
        "This is a fictional local demo, not a real financial service.\n\n"
        f"RETRIEVED PASSAGES:\n{context}"
    )
    messages = [{"role": "system", "content": system}]
    messages.extend(history[-6:])
    messages.append({"role": "user", "content": question})
    return messages


def generate_answer(
    question: str,
    history: list[dict[str, str]],
    hits: list[dict[str, Any]],
) -> GenerationResult:
    if not hits:
        return GenerationResult(_extractive_answer(hits), None, None, None, None, None, "no_context", "not_run")

    base_url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
    timeout = float(os.environ.get("OLLAMA_TIMEOUT_SECONDS", "45"))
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
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        duration_ms = (time.perf_counter() - started) * 1000
        message = data.get("message", {})
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Ollama returned no message content")
        allowed = {str(hit["rule_id"]) for hit in hits}
        cited = set(CITATION_RE.findall(text))
        unsupported = cited - allowed
        if unsupported:
            return GenerationResult(
                _extractive_answer(hits, "The generated answer cited a source that was not retrieved"),
                "ollama",
                str(data.get("model") or model),
                _optional_count(data.get("prompt_eval_count")),
                _optional_count(data.get("eval_count")),
                duration_ms,
                "citation_fallback",
                "unsupported_citation_replaced",
            )
        return GenerationResult(
            text.strip(),
            "ollama",
            str(data.get("model") or model),
            _optional_count(data.get("prompt_eval_count")),
            _optional_count(data.get("eval_count")),
            duration_ms,
            "ok",
            "passed" if cited else "no_citations",
        )
    except (OSError, urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        LOGGER.warning("Local Ollama generation unavailable: %s", exc)
        return GenerationResult(
            _extractive_answer(hits), None, None, None, None,
            (time.perf_counter() - started) * 1000,
            "retrieval_fallback",
            "not_run",
        )


def _optional_count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
