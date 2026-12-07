"""Legacy-compatible LLM adapter delegating to :mod:`app.ai.providers`."""
from __future__ import annotations

from app.ai.providers import (
    DEFAULT_OLLAMA_MODEL as MODEL,
    OLLAMA_URL,
    DraftOutput,
    DraftResponse,
    ProviderUnavailable,
    generate_json_with_provider,
    is_ollama_reachable,
    resolve_cloud_provider,
)

PROMPT_TEMPLATE = """You are a bank recovery-communication assistant.
Rules you MUST follow:
- Use ONLY the rules provided in CONTEXT. Cite rule IDs exactly as written there.
- Never promise waivers, interest reduction, or settlement amounts.
- Keep message_text under 40 words, polite, in English.

CASE: {case_summary}
CONTEXT RULES:
{rules_block}

DRAFT the message the bank may send. Reply with ONE JSON object:
{{"message_text": "...", "cited_rule_ids": ["..."], "reasoning_summary": "..."}}"""


class OllamaUnavailable(ProviderUnavailable):
    """Raised when the configured LLM provider is down, slow, or unparsable."""


def build_prompt(case_summary: str, rules: list[dict]) -> str:
    rules_block = "\n".join(
        f"- {rule['rule_id']}: {rule['title']}" for rule in rules
    )
    return PROMPT_TEMPLATE.format(case_summary=case_summary, rules_block=rules_block)


def is_cloud_configured() -> bool:
    return resolve_cloud_provider() is not None


def cloud_provider_name() -> str | None:
    cfg = resolve_cloud_provider()
    return cfg[0] if cfg else None


def cloud_model_name() -> str | None:
    cfg = resolve_cloud_provider()
    return cfg[3] if cfg else None


def draft_with_cloud(prompt: str) -> DraftResponse:
    """Draft via the configured cloud LLM in strict JSON."""
    try:
        return generate_json_with_provider(prompt)
    except ProviderUnavailable as exc:
        raise OllamaUnavailable(str(exc)) from exc


def draft_with_ollama(prompt: str) -> DraftResponse:
    """Draft via local Ollama JSON mode."""
    try:
        return generate_json_with_provider(prompt, provider="ollama", model=MODEL)
    except ProviderUnavailable as exc:
        raise OllamaUnavailable(str(exc)) from exc
