"""Live Ollama checks. Skipped automatically when the daemon is not running."""
from __future__ import annotations

import pytest

from app.ai.ollama_client import (
    DraftOutput,
    build_prompt,
    draft_with_ollama,
    is_ollama_reachable,
)

RULES = [
    {
        "rule_id": "RBI/2026-27/223:454Y(4)",
        "title": "Permitted contact hours (08:00 to 19:00)",
        "text_verbatim": "Contact the borrower only between 08:00 and 19:00.",
    }
]

pytestmark = pytest.mark.skipif(
    not is_ollama_reachable(), reason="Ollama daemon not installed/running"
)


def test_draft_matches_schema_and_measures_tokens() -> None:
    prompt = build_prompt(
        "case=C-0003 persona=salaried missed_emis=2 dpd=65", RULES
    )
    response = draft_with_ollama(prompt)

    assert isinstance(response.draft, DraftOutput)
    assert response.draft.message_text.strip()
    assert response.prompt_tokens > 0
    assert response.completion_tokens > 0
    assert response.model == "qwen2.5:1.5b"


def test_draft_is_deterministic_with_seed() -> None:
    prompt = build_prompt("case=C-0001 persona=salaried missed_emis=1 dpd=15", RULES)
    first = draft_with_ollama(prompt)
    second = draft_with_ollama(prompt)

    assert first.draft.message_text == second.draft.message_text
