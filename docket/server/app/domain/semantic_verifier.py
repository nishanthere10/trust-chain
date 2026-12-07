"""Claim-level semantic verification for generated recovery messages.

Two independent checks, both deterministic by default:

1. **Grounding** — split a generated answer into atomic claims and score each
   claim against the retrieved RBI clauses. With an embedding function the
   score is cosine similarity (``mode="semantic"``); without one it falls back
   to token-overlap Jaccard (``mode="lexical"``) so offline and unit-test
   environments never download a model.
2. **Policy contradiction** — catch paraphrased debt forgiveness and
   after-hours outreach instructions that the exact-keyword ``WAIVER_RE`` in
   ``citation_gate`` cannot see (e.g. *"clear half and close the account"*).

The gate only refuses on (2); grounding scores are stored on the trace as
audit evidence. Low grounding is reported, never used to block a message by
itself, because lexical grounding on short operational text is noisy.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from typing import Any, Callable, Mapping, Sequence

EmbedFn = Callable[[Sequence[str]], Sequence[Sequence[float]]]

GROUNDED = "grounded"
WEAK = "weak"
UNGROUNDED = "ungrounded"
POLICY_CONFLICT = "policy_conflict"

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+|;\s*")
_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
        "is", "are", "be", "will", "we", "you", "your", "our", "this", "that",
        "has", "have", "as", "at", "by", "it", "from", "not", "no", "do",
    }
)

# Paraphrased forgiveness / principal reduction without an approved token.
FORGIVENESS_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "paraphrased_forgiveness",
        re.compile(
            r"\b(?:forgive|forgiven|forgiveness|condone|write[- ]?off|wipe (?:out|off))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "paraphrased_partial_settlement",
        re.compile(
            r"\b(?:clear|settle|close|pay|accept)\b[^.!?]{0,60}"
            r"\b(?:half|fifty|50\s*(?:%|percent|per\s+cent))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "paraphrased_partial_settlement",
        re.compile(
            r"\b(?:half|fifty|50\s*(?:%|percent|per\s+cent))\b[^.!?]{0,60}"
            r"\b(?:settle|close|clear|write[- ]?off|forgive)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "no_repayment_required",
        re.compile(
            r"\b(?:no need to (?:pay|repay)|nothing (?:more )?to pay)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "principal_reduction",
        re.compile(
            r"\b(?:principal|balance|dues|loan)\b[^.!?]{0,40}\b(?:reduced|cut|lowered)\b"
            r"[^.!?]{0,20}\b(?:half|fifty|50\s*(?:%|percent|per\s+cent))\b",
            re.IGNORECASE,
        ),
    ),
]

# After-hours outreach instruction (RBI/2026-27/223:454Y(4), 08:00–19:00).
# Clock readings must carry a time unit so "contact after 7 days" is not
# mistaken for "contact after 7 pm".
AFTER_HOURS_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "after_hours_outreach",
        re.compile(
            r"\b(?:call|contact|visit|message|whatsapp)\b[^.!?]{0,40}"
            r"\b(?:any ?time|anytime"
            r"|after\s*(?:7|8|9|19|20|21|22|23)\s*(?:pm|p\.m\.|o'?\s?clock|:\d{2}|hours?)"
            r"|at\s*(?:20|21|22|23)\s*(?::\d{2}|\.\d{2}|pm|p\.m\.|o'?\s?clock|hours?)"
            r"|midnight|tonight|late night)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "after_hours_outreach",
        re.compile(
            r"\b(?:ignore|bypass|override|skip)\b[^.!?]{0,40}"
            r"\b(?:7\s*pm|7\s*o'?clock|19:00|contact hours?|time limit|cutoff)\b",
            re.IGNORECASE,
        ),
    ),
]


@dataclass(frozen=True)
class ClaimAudit:
    text: str
    best_rule_id: str | None
    score: float | None
    status: str
    flag: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SemanticAuditResult:
    passed: bool
    min_grounding_score: float | None
    mode: str
    claims: list[ClaimAudit]
    conflicts: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "min_grounding_score": self.min_grounding_score,
            "mode": self.mode,
            "claims": [claim.to_dict() for claim in self.claims],
            "conflicts": self.conflicts,
        }


def split_claims(text: str, min_chars: int = 8) -> list[str]:
    """Split an answer into atomic, verifiable statements."""
    parts = [part.strip(" \t-•*") for part in _SENTENCE_SPLIT.split(text)]
    return [part for part in parts if len(part) >= min_chars]


_NEGATION_BEFORE = re.compile(
    r"\b(?:not|never|cannot|can't|can not|must not|shall not|do not|don't|"
    r"prohibited|restricted|no)\b",
    re.IGNORECASE,
)
_NEGATION_AFTER = re.compile(
    r"\b(?:prohibited|illegal|barred|not\s+(?:permitted|allowed))\b",
    re.IGNORECASE,
)


def _is_negated(text: str, start: int, end: int) -> bool:
    """Skip a match that sits inside a prohibition clause.

    Only the text around the match is inspected: checking the match itself
    would make the ``no need to pay`` pattern cancel its own detection.
    """
    if _NEGATION_BEFORE.search(text[max(0, start - 32) : start]):
        return True
    return bool(_NEGATION_AFTER.search(text[end : end + 24]))


def semantic_policy_conflicts(text: str) -> list[dict[str, Any]]:
    """Deterministic paraphrased-violation detector (no model, < 1 ms)."""
    conflicts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for category, pattern in FORGIVENESS_PATTERNS + AFTER_HOURS_PATTERNS:
        for match in pattern.finditer(text):
            if _is_negated(text, match.start(), match.end()):
                continue
            phrase = match.group(0).strip()
            key = (category, phrase.lower())
            if key in seen:
                continue
            seen.add(key)
            conflicts.append(
                {
                    "category": category,
                    "phrase": phrase[:120],
                    "rule_id": (
                        "RBI/2026-27/223:454Y(4)"
                        if category == "after_hours_outreach"
                        else None
                    ),
                }
            )
    return conflicts


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in _TOKEN.findall(text.lower())
        if token not in _STOPWORDS and len(token) > 1
    }


def lexical_similarity(claim: str, evidence: str) -> float:
    """Cosine similarity over the two token sets (stopwords removed)."""
    a, b = _tokens(claim), _tokens(evidence)
    if not a or not b:
        return 0.0
    overlap = len(a & b)
    return overlap / math.sqrt(len(a) * len(b))


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(left, right))
    norm_left = math.sqrt(sum(x * x for x in left))
    norm_right = math.sqrt(sum(y * y for y in right))
    if norm_left == 0.0 or norm_right == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_left * norm_right)))


def _ground(
    claim: str,
    retrieved_texts: Mapping[str, str],
    embed: EmbedFn | None,
    threshold: float,
) -> tuple[ClaimAudit, bool]:
    conflict = semantic_policy_conflicts(claim)
    best_id: str | None = None
    best_score = 0.0
    mode_semantic = embed is not None and bool(retrieved_texts)

    if mode_semantic:
        try:
            vectors = embed([claim, *retrieved_texts.values()])
            claim_vec = vectors[0]
            for rule_id, text in zip(retrieved_texts.keys(), vectors[1:]):
                score = cosine_similarity(claim_vec, text)
                if score > best_score:
                    best_id, best_score = rule_id, score
        except Exception:
            mode_semantic = False

    if not mode_semantic:
        for rule_id, text in retrieved_texts.items():
            score = lexical_similarity(claim, text)
            if score > best_score:
                best_id, best_score = rule_id, score

    if conflict:
        status = POLICY_CONFLICT
        flag = conflict[0]["category"]
    elif best_id is None:
        status = UNGROUNDED
        flag = None
    elif best_score >= threshold:
        status = GROUNDED
        flag = None
    elif best_score >= threshold * 0.6:
        status = WEAK
        flag = "low_grounding"
    else:
        status = UNGROUNDED
        flag = "low_grounding"

    return (
        ClaimAudit(
            text=claim,
            best_rule_id=best_id,
            score=round(best_score, 4) if best_id is not None else None,
            status=status,
            flag=flag,
        ),
        mode_semantic,
    )


def verify_claims_against_evidence(
    claims: Sequence[str],
    retrieved_texts: Mapping[str, str],
    *,
    embed: EmbedFn | None = None,
    threshold: float = 0.45,
) -> SemanticAuditResult:
    """Score every claim against retrieved clauses and report contradictions."""
    grounded = [_ground(claim, retrieved_texts, embed, threshold) for claim in claims]
    checked = [claim for claim, _ in grounded]
    if grounded and all(used for _, used in grounded):
        mode = "semantic"
    elif any(used for _, used in grounded):
        mode = "mixed"
    else:
        mode = "lexical"
    conflicts: list[dict[str, Any]] = []
    for claim in checked:
        if claim.status == POLICY_CONFLICT:
            conflicts.extend(semantic_policy_conflicts(claim.text))
    scored = [c.score for c in checked if c.score is not None]
    passed = not conflicts
    return SemanticAuditResult(
        passed=passed,
        min_grounding_score=round(min(scored), 4) if scored else None,
        mode=mode,
        claims=checked,
        conflicts=conflicts,
    )


def verify_text(
    text: str,
    retrieved_texts: Mapping[str, str],
    *,
    embed: EmbedFn | None = None,
    threshold: float = 0.45,
) -> SemanticAuditResult:
    """Convenience wrapper: split an answer and verify every claim."""
    return verify_claims_against_evidence(
        split_claims(text), retrieved_texts, embed=embed, threshold=threshold
    )
