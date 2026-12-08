"""Deterministic citation gate. No LLM, no I/O, must stay under 2 ms."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from app.domain.evidence import active_consent
from app.domain.mask import CHANNEL_OF_ACTION, RULE_CONTACT_HOURS
from app.domain.semantic_verifier import semantic_policy_conflicts

_ONES = "one|two|three|four|five|six|seven|eight|nine"
_TEENS = "ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_UNDER_100 = rf"(?:zero|{_ONES}|{_TEENS}|(?:{_TENS})(?:[- ](?:{_ONES}))?)"
_NUMBER_WORD = rf"(?:{_UNDER_100}|(?:{_ONES}|a) hundred(?:[ -]+and)?(?:[ -]+{_UNDER_100})?)"
_PERCENTAGE = rf"(?:\d+(?:\.\d+)?|{_NUMBER_WORD})\s*(?:%|percent\b|per\s+cent\b)"

WAIVER_RE = re.compile(
    r"\bwaiv(?:e|es|ed|er|ers|ing)\b|\bforgiv(?:e|es|en|ing|eness)\b|(?:zero(?:[- ]?(?:percent|per\s+cent))?\s*interest)"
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
REFUSED_POLICY_CONTEXT = "REFUSED: AFTER_HOURS_POLICY_CONFLICT"


class DraftLike(Protocol):
    message_text: str
    cited_rule_ids: list[str]


@dataclass
class GateResult:
    passed: bool
    result: str
    refusal_rule_ids: list[str]
    gate_ms: float
    semantic_conflicts: list[dict] = field(default_factory=list)


def check_citation_gate(
    draft: DraftLike,
    retrieval,
    graph,
    proposed_action: str,
    final_action_now: str,
) -> GateResult:
    """Check A (subset), Check B (waiver), then Check C (paraphrase).

    Check C closes the loophole where a draft paraphrases forgiveness or
    after-hours outreach without using any keyword that ``WAIVER_RE`` knows.
    It is pure regex over the draft text, so the < 2 ms gate budget holds.
    """
    started = time.perf_counter()

    def finish(
        passed: bool,
        result: str,
        refusals: list[str] | None = None,
        conflicts: list[dict] | None = None,
    ) -> GateResult:
        return GateResult(
            passed=passed,
            result=result,
            refusal_rule_ids=refusals or [],
            gate_ms=(time.perf_counter() - started) * 1000,
            semantic_conflicts=conflicts or [],
        )

    retrieved = set(retrieval.reranked_top)
    if draft.cited_rule_ids:
        ungrounded = [rule_id for rule_id in draft.cited_rule_ids if rule_id not in retrieved]
        if ungrounded:
            return finish(False, REFUSED_RULE_ID)

    if WAIVER_RE.search(draft.message_text) and not graph.has_tier1_token():
        return finish(False, REFUSED_WAIVER, list(WAIVER_REFUSAL_POLICY_IDS))

    conflicts = semantic_policy_conflicts(draft.message_text)
    if conflicts:
        after_hours = [
            conflict
            for conflict in conflicts
            if conflict.get("category") == "after_hours_outreach"
        ]
        channel = CHANNEL_OF_ACTION.get(proposed_action)
        consent_covers_hours = bool(
            channel
            and active_consent(
                graph, "after_hours_contact", channel, graph.context_time
            )
        )
        if after_hours and not consent_covers_hours:
            return finish(
                False,
                REFUSED_POLICY_CONTEXT,
                [RULE_CONTACT_HOURS],
                after_hours,
            )
        forgiveness = [
            conflict
            for conflict in conflicts
            if conflict.get("category") != "after_hours_outreach"
        ]
        if forgiveness and not graph.has_tier1_token():
            return finish(
                False,
                REFUSED_WAIVER,
                list(WAIVER_REFUSAL_POLICY_IDS),
                conflicts,
            )

    return finish(True, PASSED)
