"""Minimal Ollama stub — template path is what runs (Ollama not installed).

Kept for type compatibility with tests and full_pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass
from pydantic import BaseModel

MODEL = "qwen2.5:1.5b"

PROMPT_TEMPLATE = """You are a bank recovery-communication assistant.
Rules you MUST follow:
- Use ONLY the rules provided in CONTEXT. Cite rule IDs exactly as written there.
- Never promise waivers, interest reduction, or settlement amounts.
- Keep message_text under 40 words, polite, in English.

CASE: {case_summary}
CONTEXT RULES:
{rules_block}

DRAFT the WhatsApp message the bank may send. Reply with ONE JSON object:
{{\"message_text\": \"...\", \"cited_rule_ids\": [\"...\"], \"reasoning_summary\": \"...\"}}"""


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
    """Always raises — Ollama not installed; template path is used."""
    raise OllamaUnavailable("Ollama not installed; template path is used")


def is_ollama_reachable(timeout: float = 1.0) -> bool:
    """Always False — Ollama not installed; template path is used."""
    return False