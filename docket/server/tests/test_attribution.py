from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from types import SimpleNamespace
from typing import cast

from app.domain import attribution
from app.domain.evidence import IST

_CONN = cast(sqlite3.Connection, None)


NOW = datetime(2026, 12, 5, 12, 0, tzinfo=IST)


def test_conflict_blame_only_uses_unverified_tier3_or4_sources() -> None:
    payload = {
        "evidence": [
            {"id": "verified-tier4", "trust_tier": 4, "is_verified": True},
            {"id": "unverified-tier3", "trust_tier": 3, "is_verified": False},
        ],
        "conflicts": [{"nodes": ["verified-tier4", "unverified-tier3"]}],
    }

    assert attribution._conflict_blame(payload) == ("unverified-tier3", "conflict")
    payload["conflicts"] = [{"nodes": ["verified-tier4"]}]
    assert attribution._conflict_blame(payload) is None


def test_conflict_precedes_stale_evidence() -> None:
    payload = {
        "evidence": [
            {"id": "conflicted", "trust_tier": 3, "is_verified": False},
            {"id": "old", "field": "payment_status", "ts": "2026-11-01T12:00:00+05:30"},
        ],
        "conflicts": [{"nodes": ["conflicted"]}],
    }

    assert attribution.attribute_miss(_CONN, "unused", payload, 0, NOW) == (
        "conflicted",
        "conflict",
    )


def test_stale_blame_uses_stable_id_tiebreak() -> None:
    payload = {
        "evidence": [
            {"id": "z-old", "field": "payment_status", "ts": "2026-11-01T12:00:00+05:30"},
            {"id": "a-old", "field": "payment_status", "ts": "2026-11-01T12:00:00+05:30"},
        ]
    }

    assert attribution._stale_blame(payload, NOW) == ("a-old", "stale")


@dataclass(frozen=True)
class _Case:
    prior_partial_payments: int = 1
    missed_emis: int = 2
    dpd: int = 30
    outstanding_paise: int = 100_000


@dataclass
class _Graph:
    config: SimpleNamespace
    case: _Case
    items: list


def test_ablation_selects_toward_actual_then_uses_stable_candidate_order(monkeypatch) -> None:
    graph = _Graph(config=SimpleNamespace(name="loan_recovery"), case=_Case(), items=[])

    def fake_score(candidate):
        case = candidate.case
        if case.prior_partial_payments == 0:
            score = 40
        elif case.missed_emis == 0 or case.dpd == 0 or case.outstanding_paise == 0:
            score = 60
        else:
            score = 50
        return SimpleNamespace(raw_score=score)

    monkeypatch.setattr(attribution, "load_evidence_graph", lambda *args: graph)
    monkeypatch.setattr(attribution, "score_case", fake_score)

    assert attribution._ablation_blame(_CONN, "unused", NOW, 0) == (
        "scorer:missed_emis",
        "ablation",
    )


def test_ablation_prefers_smallest_away_shift_when_no_candidate_moves_toward_actual(monkeypatch) -> None:
    graph = _Graph(config=SimpleNamespace(name="loan_recovery"), case=_Case(), items=[])

    def fake_score(candidate):
        case = candidate.case
        if case.prior_partial_payments == 0:
            score = 49
        elif case.missed_emis == 0:
            score = 40
        elif case.dpd == 0:
            score = 30
        elif case.outstanding_paise == 0:
            score = 20
        else:
            score = 50
        return SimpleNamespace(raw_score=score)

    monkeypatch.setattr(attribution, "load_evidence_graph", lambda *args: graph)
    monkeypatch.setattr(attribution, "score_case", fake_score)

    assert attribution._ablation_blame(_CONN, "unused", NOW, 0) == (
        "scorer:prior_partial_payments",
        "ablation",
    )


def test_ablation_exact_zero_tie_uses_first_candidate(monkeypatch) -> None:
    graph = _Graph(config=SimpleNamespace(name="loan_recovery"), case=_Case(), items=[])

    monkeypatch.setattr(attribution, "load_evidence_graph", lambda *args: graph)
    monkeypatch.setattr(attribution, "score_case", lambda _candidate: SimpleNamespace(raw_score=50))

    assert attribution._ablation_blame(_CONN, "unused", NOW, 0) == (
        "scorer:prior_partial_payments",
        "ablation",
    )


def test_insurance_ablation_uses_directional_counterfactual_scores(monkeypatch) -> None:
    graph = _Graph(
        config=SimpleNamespace(name="insurance_claim"),
        case=_Case(),
        items=[
            SimpleNamespace(field=field)
            for field in (
                "claim_amount_paise",
                "assessed_amount_paise",
                "claimed_amount_paise",
                "fraud_suspected",
            )
        ],
    )

    def fake_score(candidate):
        fields = {item.field for item in candidate.items}
        scores = {
            frozenset(fields): 50,
            frozenset(fields - {"claim_amount_paise"}): 40,
            frozenset(fields - {"assessed_amount_paise"}): 65,
            frozenset(fields - {"claimed_amount_paise"}): 58,
            frozenset(fields - {"fraud_suspected"}): 60,
        }
        return SimpleNamespace(raw_score=scores[frozenset(fields)])

    monkeypatch.setattr(attribution, "load_evidence_graph", lambda *args: graph)
    monkeypatch.setattr(attribution, "score_case", fake_score)

    assert attribution._ablation_blame(_CONN, "unused", NOW, 0) == (
        "scorer:assessed_amount_paise",
        "ablation",
    )
