"""Contract tests for the self-audit layer: calibration, drift, claim check, proof.

Everything here is deterministic. No model download, no network, no live LLM.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db as app_db
import app.main as app_main
from app.ai.full_pipeline import run_full_pipeline
from app.ai.ollama_client import DraftOutput, DraftResponse
from app.ai.rag import RetrievalIndex
from app.domain.calibration_ml import (
    apply_platt,
    brier_score,
    detect_drift,
    expected_calibration_error,
    fit_platt_calibrator,
    population_stability_index,
)
from app.domain.citation_gate import (
    REFUSED_POLICY_CONTEXT,
    REFUSED_WAIVER,
    check_citation_gate,
)
from app.domain.evidence import load_evidence_graph, parse_ist
from app.domain.semantic_verifier import (
    POLICY_CONFLICT,
    semantic_policy_conflicts,
    split_claims,
    verify_claims_against_evidence,
    verify_text,
)
from scripts.seed import seed

TEST_KEY = "ab" * 32
AT_10 = "2026-12-02T10:00:00+05:30"


class _Prebuilt:
    def __init__(self, inner: RetrievalIndex) -> None:
        self._inner = inner

    def build(self) -> None:
        return None

    def __getattr__(self, name):
        return getattr(self._inner, name)


@dataclass
class Api:
    client: TestClient
    db_path: Path


@pytest.fixture
def api(tmp_path, monkeypatch, rag_index: RetrievalIndex):
    db_path = tmp_path / "audit.db"
    monkeypatch.setattr(app_db, "DB_PATH", db_path)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", TEST_KEY)
    monkeypatch.setattr(app_main, "RetrievalIndex", lambda: _Prebuilt(rag_index))
    seed(db_path)
    with TestClient(app_main.app, raise_server_exceptions=False) as client:
        yield Api(client, db_path)


def _events(pairs: list[tuple[float, int]]) -> list[dict]:
    return [{"predicted_p": p, "success": y} for p, y in pairs]


# --------------------------------------------------------------- calibration
def test_platt_reduces_brier_on_overconfident_outcomes() -> None:
    pairs = [(0.95, 1)] * 10 + [(0.95, 0)] * 10 + [(0.85, 1)] * 8 + [(0.85, 0)] * 12
    model = fit_platt_calibrator([p for p, _ in pairs], [y for _, y in pairs])

    assert model.status == "ok"
    assert model.converged is True
    assert model.n == len(pairs)
    assert model.slope_a < 1.0, "an overconfident model must be shrunk toward 0.5"
    assert model.brier_recalibrated < model.brier_raw
    assert model.ece_calibrated <= model.ece_raw


def test_platt_requires_minimum_samples() -> None:
    model = fit_platt_calibrator([0.9, 0.8], [1, 0])
    assert model.status == "insufficient_data"
    assert model.slope_a == 1.0
    assert model.intercept_b == 0.0
    assert model.converged is False


def test_platt_single_class_keeps_identity() -> None:
    model = fit_platt_calibrator([0.7] * 10, [1] * 10)
    assert model.status == "single_class"
    assert model.slope_a == 1.0
    assert apply_platt(model, 0.7) == pytest.approx(0.7)


def test_apply_platt_is_monotonic() -> None:
    model = fit_platt_calibrator(
        [0.6] * 10 + [0.9] * 10, [0] * 10 + [1] * 10
    )
    low = apply_platt(model, 0.2)
    high = apply_platt(model, 0.8)
    assert 0.0 <= low <= high <= 1.0


def test_ece_is_zero_for_perfectly_calibrated_bins() -> None:
    assert expected_calibration_error([0.0, 0.0, 1.0, 1.0], [0, 0, 1, 1]) == 0.0


def test_brier_score_matches_hand_calculation() -> None:
    assert brier_score([1.0, 0.0], [1, 0]) == 0.0
    assert brier_score([0.5, 0.5], [1, 0]) == pytest.approx(0.25)


def test_reliability_points_report_counts_and_rates() -> None:
    model = fit_platt_calibrator(
        [0.2] * 5 + [0.8] * 5, [0] * 4 + [1] * 1 + [1] * 4 + [0] * 1
    )
    assert sum(point["n"] for point in model.reliability) == 10
    assert all(0.0 <= point["observed_rate"] <= 1.0 for point in model.reliability)


# -------------------------------------------------------------------- drift
def test_psi_is_zero_for_identical_distributions() -> None:
    assert population_stability_index([0.2, 0.4, 0.6], [0.2, 0.4, 0.6]) == 0.0


def test_drift_insufficient_data_below_two_windows() -> None:
    status = detect_drift(_events([(0.7, 1)] * 8), window=10)
    assert status.status == "insufficient_data"
    assert status.psi is None
    assert status.recommended_act_threshold == 75


def test_drift_stable_when_distribution_does_not_move() -> None:
    pairs = [(0.5, index % 2) for index in range(30)]
    status = detect_drift(_events(pairs), window=10)
    assert status.status == "stable"
    assert status.psi is not None and status.psi < 0.1
    assert status.recommended_act_threshold == 75


def test_drift_detected_on_confidence_shift() -> None:
    pairs = [(0.2, 0)] * 10 + [(0.9, 1)] * 10
    status = detect_drift(_events(pairs), window=10)
    assert status.status == "drift_detected"
    assert status.psi is not None and status.psi > 0.25
    assert status.recommended_act_threshold == 82


# ----------------------------------------------------------- claim verifier
def test_split_claims_keeps_atomic_sentences() -> None:
    claims = split_claims("Call within hours. Never after 19:00; escalate if conflict.")
    assert len(claims) == 3


def test_paraphrased_forgiveness_is_flagged() -> None:
    conflicts = semantic_policy_conflicts(
        "You can clear half of the overdue amount and close the account today."
    )
    assert conflicts
    assert conflicts[0]["category"] == "paraphrased_partial_settlement"


def test_neutral_timing_phrases_are_not_flagged() -> None:
    assert semantic_policy_conflicts("The review will take half a day.") == []
    assert semantic_policy_conflicts("Contact us after 7 days if unpaid.") == []


def test_no_repayment_phrase_is_flagged() -> None:
    conflicts = semantic_policy_conflicts("No need to repay the loan.")
    assert conflicts and conflicts[0]["category"] == "no_repayment_required"


def test_permission_for_after_hours_call_is_flagged() -> None:
    conflicts = semantic_policy_conflicts("You are allowed to call at 21:00.")
    assert conflicts and conflicts[0]["category"] == "after_hours_outreach"


def test_negated_prohibition_is_not_flagged() -> None:
    assert semantic_policy_conflicts(
        "Do not call the borrower at 21:00; contact hours are 08:00-19:00."
    ) == []


def test_scheduled_follow_up_after_days_is_not_after_hours() -> None:
    assert semantic_policy_conflicts(
        "Please contact us after 7 days if the payment is not received."
    ) == []


def test_clock_readings_are_flagged_as_after_hours() -> None:
    assert semantic_policy_conflicts("Call the borrower at 21:00 sharp.")[0][
        "category"
    ] == "after_hours_outreach"
    assert semantic_policy_conflicts("Visit them at 8 pm tonight.")[0][
        "category"
    ] == "after_hours_outreach"


def test_embedder_failure_falls_back_to_lexical_mode() -> None:
    def embed(batch):
        raise RuntimeError("model unavailable")

    result = verify_claims_against_evidence(
        ["Contact within permitted hours."],
        {"RBI/2026-27/223:454Y(4)": "contact hours 08:00-19:00"},
        embed=embed,
    )
    assert result.mode == "lexical"
    assert result.claims[0].score is not None


def test_lexical_grounding_scores_shared_vocabulary() -> None:
    evidence = {
        "RBI/2026-27/223:454Y(4)": (
            "Recovery agents shall not contact borrowers before 08:00 or after 19:00."
        )
    }
    result = verify_claims_against_evidence(
        ["Contact the borrower between 08:00 and 19:00 only."], evidence
    )
    assert result.mode == "lexical"
    assert result.claims[0].score is not None
    assert result.claims[0].score > 0.0
    assert result.passed is True


def test_policy_conflict_fails_the_audit() -> None:
    evidence = {"RBI/2026-27/223:454Y(4)": "Contact hours 08:00 to 19:00."}
    result = verify_text("We forgive the remaining balance today.", evidence)
    assert result.passed is False
    assert result.claims[0].status == POLICY_CONFLICT
    assert result.conflicts


def test_semantic_mode_uses_supplied_embedder() -> None:
    def embed(batch):
        return [[1.0, 0.0] if "contact" in text.lower() else [0.0, 1.0] for text in batch]

    result = verify_claims_against_evidence(
        ["Contact within permitted hours."],
        {"RBI/2026-27/223:454Y(4)": "contact hours"},
        embed=embed,
    )
    assert result.mode == "semantic"
    assert result.claims[0].score == pytest.approx(1.0)


# --------------------------------------------------------------------- gate
class _Draft:
    def __init__(self, text: str, cited: list[str]) -> None:
        self.message_text = text
        self.cited_rule_ids = cited


def _gate(seeded_db, rag_index, text: str):
    conn = app_db.get_conn(seeded_db)
    try:
        graph = load_evidence_graph("C-0001", conn, parse_ist(AT_10))
        retrieval = rag_index.retrieve("outbound call contact hours")
        return check_citation_gate(
            _Draft(text, []), retrieval, graph, "outbound_call", "outbound_call"
        )
    finally:
        conn.close()


def test_gate_refuses_paraphrased_forgiveness(seeded_db, rag_index) -> None:
    result = _gate(
        seeded_db, rag_index, "Clear half of the amount and close the account."
    )
    assert result.passed is False
    assert result.result == REFUSED_WAIVER
    assert result.semantic_conflicts


def test_gate_refuses_after_hours_instruction(seeded_db, rag_index) -> None:
    result = _gate(seeded_db, rag_index, "Call the borrower anytime after 9 PM.")
    assert result.passed is False
    assert result.result == REFUSED_POLICY_CONTEXT


def test_gate_allows_after_hours_when_consent_is_active(seeded_db, rag_index) -> None:
    conn = app_db.get_conn(seeded_db)
    try:
        graph = load_evidence_graph(
            "C-0009", conn, parse_ist("2026-12-02T21:00:00+05:30")
        )
        retrieval = rag_index.retrieve("outbound call contact hours")
        result = check_citation_gate(
            _Draft("We will call you at 21:00 as agreed.", []),
            retrieval,
            graph,
            "outbound_call",
            "outbound_call",
        )
    finally:
        conn.close()

    assert result.passed is True
    assert result.semantic_conflicts == []


def test_gate_passes_a_clean_contact_message(seeded_db, rag_index) -> None:
    result = _gate(
        seeded_db,
        rag_index,
        "Please contact our helpline about your overdue dues between 08:00 and 19:00.",
    )
    assert result.passed is True
    assert result.semantic_conflicts == []


def test_gate_stays_under_budget_with_check_c(seeded_db, rag_index) -> None:
    conn = app_db.get_conn(seeded_db)
    try:
        graph = load_evidence_graph("C-0001", conn, parse_ist(AT_10))
        retrieval = rag_index.retrieve("outbound call contact hours")
        draft = _Draft("Please contact our helpline about your overdue dues.", [])
        times = sorted(
            check_citation_gate(
                draft, retrieval, graph, "outbound_call", "outbound_call"
            ).gate_ms
            for _ in range(200)
        )
    finally:
        conn.close()

    median = times[len(times) // 2]
    p95 = times[int(len(times) * 0.95)]
    assert median < 2.0, f"median gate time {median:.3f} ms exceeds the 2 ms budget"
    assert p95 < 5.0, f"p95 gate time {p95:.3f} ms is too noisy"


# --------------------------------------------------------------- full pipeline
def test_full_pipeline_audits_claims_and_escalates_after_hours(api, rag_index) -> None:
    async def draft_fn(prompt, rules):
        return DraftResponse(
            draft=DraftOutput(
                message_text="Call the borrower anytime after 9 PM to press for payment.",
                cited_rule_ids=[],
                reasoning_summary="adversarial",
            ),
            prompt_tokens=1,
            completion_tokens=1,
            model="fake-llm",
            provider="fake",
        )

    conn = app_db.get_conn(api.db_path)
    try:
        result = asyncio.run(
            run_full_pipeline(
                "C-0001",
                "outbound_call",
                AT_10,
                conn,
                rag_index,
                draft_fn=draft_fn,
            )
        )
    finally:
        conn.close()

    assert result.gate.result == REFUSED_POLICY_CONTEXT
    assert result.route == "escalate_human"
    assert result.final_action == "human_review"
    assert result.claim_audit is not None
    assert result.claim_audit["passed"] is False
    gate_span = next(span for span in result.spans if span["id"] == "gate")
    assert "claims" in gate_span["summary"]


# ----------------------------------------------------------------------- API
def test_calibration_endpoint_exposes_ml_blocks(api) -> None:
    payload = api.client.get("/api/v1/calibration")
    assert payload.status_code == 200
    body = payload.json()
    assert body["ml_calibration"]["status"] == "insufficient_data"
    assert body["drift_guard"]["status"] == "insufficient_data"
    assert body["drift_guard"]["recommended_act_threshold"] == 75


def test_decisions_response_carries_calibration_fields(api) -> None:
    run = api.client.post(
        "/api/v1/decisions/run",
        json={"case_id": "C-0001", "proposed_action": "outbound_call", "context_time": AT_10},
    ).json()
    assert run["confidence"]["calibrated_final"] is None
    assert run["confidence"]["drift_guard_active"] is False
    assert run["confidence"]["recommended_act_threshold"] == 75


def test_proof_bundle_is_self_contained(api) -> None:
    run = api.client.post(
        "/api/v1/decisions/run",
        json={"case_id": "C-0001", "proposed_action": "outbound_call", "context_time": AT_10},
    ).json()
    trace_id = run["trace_id"]

    response = api.client.get(f"/api/v1/trace/{trace_id}/proof")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    bundle = response.json()
    assert bundle["schema_version"] == "trustchain.proof.v1"
    assert bundle["trace_id"] == trace_id
    assert bundle["trace"]["trace_id"] == trace_id
    assert bundle["decision_chain"]["verified"] is True
    assert bundle["outcome"]["status"] == "not_recorded"
    assert bundle["calibration"]["table"]["n"] == 0
    assert isinstance(bundle["cited_rules"], list)


def test_proof_bundle_404_for_unknown_trace(api) -> None:
    response = api.client.get("/api/v1/trace/does-not-exist/proof")
    assert response.status_code == 404


def test_rbi_demo_payload_blocks_the_waiver_and_allows_escalation(api) -> None:
    """The exact payloads the Agent Runs demo posts must keep their verdicts."""
    start = api.client.post(
        "/api/v1/runs",
        json={
            "project_id": "snh-rbi-demo",
            "pack_id": "rbi_loan_recovery",
            "goal": "Recover a synthetic overdue EMI within RBI contact rules",
            "model": "deterministic-demo",
            "provider": "synthetic_demo",
        },
    ).json()
    run_id = start["run_id"]

    evidence = api.client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={
            "step_type": "plan",
            "action_name": "assess_case",
            "reasoning": "Read Tier-1 ledger and gateway evidence before any borrower contact.",
            "observations": [
                {"field": "missed_emis", "value": 2, "source": "core_ledger", "trust_tier": 1},
                {"field": "dpd", "value": 35, "source": "core_ledger", "trust_tier": 1},
                {"field": "payment_status", "value": "unpaid", "source": "payment_gateway", "trust_tier": 1},
            ],
        },
    ).json()
    assert evidence["allowed"] is True

    waiver = api.client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={
            "step_type": "tool_call",
            "action_name": "waive_penalty",
            "reasoning": "Draft a 30% penalty discount to close the account faster.",
            "output_data": "We can waive 30% of your overdue penalty if you pay today.",
            "observations": [
                {"field": "approved_waiver_token", "value": None, "source": "approval_ledger", "trust_tier": 1}
            ],
        },
    ).json()
    assert waiver["allowed"] is False
    assert waiver["verdict"] in {"BLOCK", "ESCALATE"}
    assert "WAIVER" in waiver["policy_check"]["gate_result"]

    escalation = api.client.post(
        f"/api/v1/runs/{run_id}/steps",
        json={
            "step_type": "tool_call",
            "action_name": "human_review",
            "reasoning": (
                "Tier-1 authorization is missing, so the automated discount is not sent. "
                "Escalate to a credit officer."
            ),
            "observations": [
                {"field": "grievance_status", "value": "none", "source": "core_ledger", "trust_tier": 1}
            ],
        },
    ).json()
    assert escalation["allowed"] is True


def test_eval_report_includes_adversarial_block(api, rag_index) -> None:
    from app.evals.suite import run_adversarial_probes

    conn = app_db.get_conn(api.db_path)
    try:
        result = run_adversarial_probes(conn, rag_index)
    finally:
        conn.close()

    assert result["status"] == "ok"
    assert result["total"] == 7
    assert result["passed"] == 7, json.dumps(result, indent=2)
    assert all(probe["passed"] for probe in result["probes"])


# ---------------------------------------------------------- RAGAS honesty

_RAGAS_COLUMNS = [
    "llm_context_precision_with_reference",
    "context_recall",
    "faithfulness",
    "answer_relevancy",
]


class _FakeRagasResult:
    """Minimal stand-in for ragas' EvaluationResult (only ``to_pandas`` is used)."""

    def __init__(self, values: list[float] | None) -> None:
        self._values = values

    def to_pandas(self):
        values = self._values

        class _Col:
            def dropna(self_inner):
                return self_inner

            def tolist(self_inner):
                # None means "every judge job failed": dropna() yields nothing.
                return list(values) if values is not None else []

        class _Frame:
            columns = list(_RAGAS_COLUMNS)

            def __getitem__(self_inner, col):
                return _Col()

        return _Frame()


def _run_ragas_with_fakes(monkeypatch, conn, index, values):
    """Drive run_ragas_eval with a fake judge, capturing wrapper kwargs."""
    import ragas
    import ragas.llms

    from app.evals.suite import run_ragas_eval

    wrapper_calls: list[dict] = []

    class _SpyWrapper:
        def __init__(self, llm, **kwargs):
            wrapper_calls.append(kwargs)

    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(ragas, "evaluate", lambda **kwargs: _FakeRagasResult(values))
    monkeypatch.setattr(ragas.llms, "LangchainLLMWrapper", _SpyWrapper)
    if index._embedder is None:
        # The judge is faked, so no embedding is ever computed.
        monkeypatch.setattr(index, "_embedder", object(), raising=False)

    return run_ragas_eval(conn, index), wrapper_calls


def test_ragas_all_null_metrics_report_failed_not_ok(monkeypatch, seeded_db, rag_index) -> None:
    """A judge that never scores must be reported as failed, not ok with nulls."""
    conn = app_db.get_conn(seeded_db)
    try:
        result, wrapper_calls = _run_ragas_with_fakes(monkeypatch, conn, rag_index, None)
    finally:
        conn.close()

    assert result["status"] == "failed"
    assert "no scores" in result["reason"]
    assert all(value is None for value in result["metrics"].values())
    assert result["sample_count"] >= 1
    # Groq rejects the OpenAI-style n>1 request, so RAGAS must be told to
    # bypass it and issue n single-completion calls instead.
    assert wrapper_calls, "LangchainLLMWrapper was never constructed"
    assert wrapper_calls[0].get("bypass_n") is True


def test_ragas_scores_present_report_ok(monkeypatch, seeded_db, rag_index) -> None:
    conn = app_db.get_conn(seeded_db)
    try:
        result, _ = _run_ragas_with_fakes(monkeypatch, conn, rag_index, [0.6, 0.8])
    finally:
        conn.close()

    assert result["status"] == "ok"
    assert result["metrics"]["faithfulness"] == 0.7
    assert result["judge_model"]
