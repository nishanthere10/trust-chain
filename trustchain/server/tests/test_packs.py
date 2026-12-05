"""Tests for declarative DomainPacks, pack-scoped RAG, and generic evaluation."""
from __future__ import annotations

from datetime import datetime

import pytest

from app.domain.evidence import IST
from app.domain.generic_eval import check_pack_citation_guards, evaluate_observations
from app.domain.packs import PACK_REGISTRY, get_pack

NOW = datetime(2026, 12, 2, 14, 0, tzinfo=IST)


def test_builtin_packs_load_and_alias() -> None:
    ids = {p.pack_id for p in PACK_REGISTRY.list_packs()}
    assert {"generic_agent", "coding_agent", "rbi_loan_recovery", "insurance_claim"} <= ids
    assert get_pack("loan_recovery").pack_id == "rbi_loan_recovery"

    rbi_pack = get_pack("rbi_loan_recovery")
    assert "INTERNAL/CONTACT_PREFERENCE_DND" in {m.rule_id for m in rbi_pack.mask_rules}
    assert "INTERNAL/WEEKLY_CONTACT_CAP" in {m.rule_id for m in rbi_pack.mask_rules}
    assert "INTERNAL/ACTIVE_GRIEVANCE_FREEZE" in {m.rule_id for m in rbi_pack.mask_rules}
    assert rbi_pack.citation_guards[0].rule_id == "INTERNAL/WAIVER_AUTHORIZATION_REQUIRED"


def test_coding_agent_blocks_push_without_tier1_tests() -> None:
    res = evaluate_observations(
        "coding_agent",
        "git_push",
        [
            {"field": "target_files", "value": ["app.py"], "source": "git_diff", "trust_tier": 2},
            {"field": "test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
        ],
        context_time=NOW,
    )
    assert res.mask.blocked is True
    assert "CODE:BLOCK_UNVERIFIED_DEPLOY_OR_MERGE" in res.mask.rule_ids
    assert res.allowed is False
    assert res.final_action == "human_review"


def test_coding_agent_detects_conflict_and_allows_when_tier1_clean() -> None:
    clean = evaluate_observations(
        "coding_agent",
        "git_push",
        [
            {"field": "target_files", "value": ["app.py"], "source": "git_diff", "trust_tier": 2},
            {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
        ],
        context_time=NOW,
    )
    assert clean.mask.blocked is False
    assert clean.conflicts == []
    assert clean.allowed is True
    assert clean.confidence.route == "act"

    conflicted = evaluate_observations(
        "coding_agent",
        "git_push",
        [
            {"field": "target_files", "value": ["app.py"], "source": "git_diff", "trust_tier": 2},
            {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
            {"field": "claimed_test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
        ],
        context_time=NOW,
    )
    assert len(conflicted.conflicts) == 1
    assert conflicted.conflicts[0].flag == "CONFLICTING"
    assert conflicted.mask.blocked is True
    assert conflicted.allowed is False


def test_pack_citation_guard_blocks_unverified_claim_unless_token_present() -> None:
    pack = get_pack("coding_agent")
    passed, code, refusals = check_pack_citation_guards(
        pack,
        "All tests pass and this is ready to merge.",
        ["CODE:01"],
        ["CODE:01", "CODE:02"],
        [],
    )
    assert passed is False
    assert code == "REFUSED: UNVERIFIED_TEST_CLAIM"
    assert refusals == ["CODE:UNVERIFIED_PASS_CLAIM"]

    passed_ungrounded, code2, _ = check_pack_citation_guards(
        pack,
        "Looks good.",
        ["FAKE:99"],
        ["CODE:01"],
        [],
    )
    assert passed_ungrounded is False
    assert code2 == "REFUSED: UNGROUNDED_RULE_ID"


def test_pack_scoped_rag_retrieval(rag_index) -> None:
    res = rag_index.retrieve("never claim tests pass without runner", pack_id="coding_agent")
    assert "CODE:01" in res.reranked_top
    # Default RBI index remains untouched at 26 rules
    assert len(rag_index.rules) == 26


@pytest.mark.parametrize(
    "field, item",
    [
        ("mask_rules", {"rule_id": "RBI/2026-27/CUSTOM-1"}),
        ("citation_guards", {"rule_id": "RBI/2026-27/CUSTOM-1", "pattern": "safe"}),
        ("rules", {"rule_id": "RBI/2026-27/CUSTOM-1", "title": "Fake clause"}),
    ],
)
def test_non_rbi_pack_cannot_claim_rbi_namespace(field, item) -> None:
    from app.domain.packs import parse_pack

    with pytest.raises(ValueError, match="non-RBI packs must not claim RBI rule IDs"):
        parse_pack({"pack_id": "custom_demo", field: [item]})


def test_parse_pack_rejects_invalid_regex() -> None:
    from app.domain.packs import parse_pack

    try:
        parse_pack(
            {
                "pack_id": "bad_regex_pack",
                "citation_guards": [{"rule_id": "BAD:1", "pattern": "[unclosed"}],
            }
        )
        raise AssertionError("Expected ValueError for invalid regex")
    except ValueError as exc:
        assert "invalid citation_guard regex" in str(exc)
