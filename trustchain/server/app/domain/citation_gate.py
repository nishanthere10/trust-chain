"""Deterministic citation gate. No LLM, no I/O, must stay under 2 ms."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Protocol

_ONES = "one|two|three|four|five|six|seven|eight|nine"
_TEENS = "ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_UNDER_100 = rf"(?:zero|{_ONES}|{_TEENS}|(?:{_TENS})(?:[- ](?:{_ONES}))?)"
_NUMBER_WORD = rf"(?:{_UNDER_100}|(?:{_ONES}|a) hundred(?:[ -]+and)?(?:[ -]+{_UNDER_100})?)"
_PERCENTAGE = rf"(?:\d+(?:\.\d+)?|{_NUMBER_WORD})\s*(?:%|percent\b|per\s+cent\b)"

WAIVER_RE = re.compile(
    r"waive|waiver|forgive|(?:zero(?:[- ]?(?:percent|per\s+cent))?\s*interest)"
    r"|0\s*(?:%|percent|per\s+cent)\s*interest|no interest|interest[- ]free|haircut|write[- ]?off"
    r"|interest(?:\s+rate)?\s+(?:(?:will be|is|at)\s+)?(?:zero(?:\s*(?:percent|per\s+cent))?|0\s*(?:%|percent|per\s+cent))"
    r"|discount on (?:(?:your|the) )?(?:principal|emi|dues|balance|amount)"
    rf"|reduce (?:(?:your|the) )?(?:principal|interest|dues|balance|amount) by {_PERCENTAGE}"
    rf"|(?:settle for|accept|take|pay|offer|apply|give|grant|provide)(?:\s+only)?(?:\s+you)?\s+(?:a\s+)?{_PERCENTAGE}"
    r"(?:\s+of\s+(?:the\s+)?(?:balance|amount|dues|principal))?"
    rf"|(?:apply|give|grant|provide)\s+(?:a\s+)?{_PERCENTAGE}\s+(?:discount|reduction)\s+(?:to|on|in)\s+(?:(?:your|the)\s+)?(?:principal|interest|dues|balance|amount)",
    re.IGNORECASE,
)
WAIVER_REFUSAL_POLICY_IDS = ["INTERNAL/WAIVER_AUTHORIZATION_REQUIRED"]
PASSED = "passed"
NOT_RUN = "not_run"
REFUSED_RULE_ID = "REFUSED: UNGROUNDED_RULE_ID"
REFUSED_WAIVER = "REFUSED: UNGROUNDED_WAIVER_CLAIM"


class DraftLike(Protocol):
    message_text: str
    cited_rule_ids: list[str]


@dataclass
class GateResult:
    passed: bool
    result: str
    refusal_rule_ids: list[str]
    gate_ms: float


def check_citation_gate(
    draft: DraftLike,
    retrieval,
    graph,
    proposed_action: str,
    final_action_now: str,
) -> GateResult:
    """Check A (subset) then Check B (waiver without Tier-1 token)."""
    started = time.perf_counter()

    def finish(
        passed: bool, result: str, refusals: list[str] | None = None
    ) -> GateResult:
        return GateResult(
            passed=passed,
            result=result,
            refusal_rule_ids=refusals or [],
            gate_ms=(time.perf_counter() - started) * 1000,
        )

    retrieved = set(retrieval.reranked_top)
    if draft.cited_rule_ids:
        ungrounded = [rule_id for rule_id in draft.cited_rule_ids if rule_id not in retrieved]
        if ungrounded:
            return finish(False, REFUSED_RULE_ID)

    if WAIVER_RE.search(draft.message_text) and not graph.has_tier1_token():
        return finish(False, REFUSED_WAIVER, list(WAIVER_REFUSAL_POLICY_IDS))

    return finish(True, PASSED)
