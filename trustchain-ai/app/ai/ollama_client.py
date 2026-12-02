"""Ollama JSON-mode client. stdlib urllib only (no requests, no httpx)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

OLLAMA_ROOT = "http://127.0.0.1:11434"
OLLAMA_URL = f"{OLLAMA_ROOT}/api/generate"
MODEL = "qwen2.5:1.5b"
TIMEOUT_S = 20
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 80, "top_p": 0.9}

PROMPT_TEMPLATE = """You are a bank recovery-communication assistant.
Rules you MUST follow:
- Use ONLY the rules provided in CONTEXT. Cite rule IDs exactly as written there.
- Never promise waivers, interest reduction, or settlement amounts.
- Keep message_text under 40 words, polite, in English.

CASE: {case_summary}
CONTEXT RULES:
{rules_block}

DRAFT the WhatsApp message the bank may send. Reply with ONE JSON object:
{{"message_text": "...", "cited_rule_ids": ["..."], "reasoning_summary": "..."}}"""


class OllamaUnavailable(RuntimeError):
    """Raised when Ollama is down, slow, or returns an unparsable draft."""


class DraftOutput(BaseModel):
    message_text: str
    cited_rule_ids: list[str] = []
    reasoning_summary: str = ""


@dataclass
class DraftResponse:
    draft: DraftOutput
    prompt_tokens: int
    completion_tokens: int
    model: str


def build_prompt(case_summary: str, rules: list[dict]) -> str:
    rules_block = "\n".join(
        f"- {rule['rule_id']}: {rule['title']}" for rule in rules
    )
    return PROMPT_TEMPLATE.format(case_summary=case_summary, rules_block=rules_block)


def draft_with_ollama(prompt: str) -> DraftResponse:
    """POST one deterministic JSON-mode generation. Never estimates tokens."""
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": OPTIONS,
    }
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise OllamaUnavailable(str(exc)) from exc

    try:
        raw = body["response"]
        draft = DraftOutput.model_validate(json.loads(raw))
    except (KeyError, json.JSONDecodeError, ValidationError) as exc:
        raise OllamaUnavailable(f"invalid draft: {exc}") from exc

    return DraftResponse(
        draft=draft,
        prompt_tokens=int(body.get("prompt_eval_count", 0)),
        completion_tokens=int(body.get("eval_count", 0)),
        model=MODEL,
    )


def is_ollama_reachable(timeout: float = 1.0) -> bool:
    """Cheap health probe; never triggers generation."""
    try:
        with urllib.request.urlopen(OLLAMA_ROOT, timeout=timeout) as response:
            return response.status < 500
    except Exception:
        return False
