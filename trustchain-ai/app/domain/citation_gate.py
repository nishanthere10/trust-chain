"""Deterministic citation gate. No LLM, no I/O, must stay under 2 ms."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Protocol

WAIVER_RE = re.compile(
    r"waive|waiver|forgive|zero interest|0%\s*interest|haircut|write[- ]?off"
    r"|discount on (?:principal|emi|dues)"
    r"|reduce (?:your )?(?:principal|interest|dues) by \d+%"
    r"|settle for \d+%",
    re.IGNORECASE,
)
WAIVER_REFUSAL_RULE_IDS = [
    "RBI/2026-27/223:454Y(8)",
    "RBI/2026-27/223:454Z(8)",
]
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
        return finish(False, REFUSED_WAIVER, list(WAIVER_REFUSAL_RULE_IDS))

    return finish(True, PASSED)
