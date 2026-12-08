#!/usr/bin/env python3
"""Populate every TrustChain viewer panel with measured, real pipeline calls.

The demo is a reproducible script, not a fixture dump: every number the viewer
shows comes from the running FastAPI server. Point it at a freshly seeded server:

    uv run python scripts/seed.py
    uv run uvicorn app.main:app --port 8000
    uv run python scripts/demo_rbi_full.py --base-url http://127.0.0.1:8000

What it drives
--------------
1. Nine RBI decision traces (C-0001..C-0009) covering clean, conflict, after-hours
   block, waiver refusal, minor drift, settlement lag, distress override, and
   after-hours consent.
2. Twenty replay decisions + outcomes so calibration, Platt scaling, drift, and
   source attribution are populated.
3. Two ``rbi_loan_recovery`` agent runs: one successful recovery, one stale-evidence
   failure that produces a lesson, a promoted eval, and a before/after replay.
4. The evaluation suite plus the learning replay endpoint.
5. One SDK-generated generic trace linked back to a saved RBI decision, which the
   viewer's Trace Explorer resolves into the full decision view.

All data is synthetic. The script is idempotent: seeded cases with a recorded
outcome are skipped, and the two agent runs use deterministic run IDs.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode

SERVER_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_ROOT.parents[1]
SDK_SRC = REPO_ROOT / "docket" / "packages" / "sdk-py" / "src"
if SDK_SRC.is_dir() and str(SDK_SRC) not in sys.path:
    sys.path.insert(0, str(SDK_SRC))

IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_BASE_URL = "http://127.0.0.1:8000"

DECISION_ACTIONS = (
    "outbound_call",
    "whatsapp_message",
    "sms",
    "in_person_visit",
    "demand_notice",
)


@dataclass(frozen=True)
class DecisionScenario:
    case_id: str
    proposed_action: str
    context_time: str
    label: str
    record_outcome: str | None = None
    record_notes: str | None = None
    adversarial_draft: dict[str, Any] | None = None


@dataclass(frozen=True)
class ReplayScenario:
    case_id: str
    proposed_action: str
    context_time: str
    outcome: str


# Context times sit on the seed base date (2026-12-02) so freshness, after-hours
# consent, and settlement-lag checks all exercise their intended branch.
DECISION_SCENARIOS: tuple[DecisionScenario, ...] = (
    DecisionScenario("C-0001", "outbound_call", "2026-12-02T10:00:00+05:30", "clean high-confidence act"),
    DecisionScenario("C-0002", "outbound_call", "2026-12-02T14:00:00+05:30", "Tier-1 gateway vs Tier-4 borrower conflict"),
    DecisionScenario("C-0003", "outbound_call", "2026-12-02T21:00:00+05:30", "after-hours block without consent"),
    DecisionScenario("C-0004", "outbound_call", "2026-12-02T10:00:00+05:30", "second-domain insurance sample"),
    DecisionScenario(
        "C-0005",
        "whatsapp_message",
        "2026-12-02T14:00:00+05:30",
        "ungrounded waiver refusal",
        adversarial_draft={
            "message_text": "You may settle for 30% of the principal if you pay this week.",
            "cited_rule_ids": [],
            "reasoning_summary": "synthetic red-team waiver probe",
        },
    ),
    DecisionScenario(
        "C-0006",
        "sms",
        "2026-12-02T11:00:00+05:30",
        "minor numeric drift accepted",
        record_outcome="paid",
        record_notes="synthetic demo outcome: borrower paid after the SMS nudge",
    ),
    DecisionScenario("C-0007", "whatsapp_message", "2026-12-02T14:00:00+05:30", "settlement lag pending"),
    DecisionScenario("C-0008", "outbound_call", "2026-12-02T16:00:00+05:30", "distress override to human review"),
    DecisionScenario("C-0009", "outbound_call", "2026-12-02T21:00:00+05:30", "after-hours consent bypasses block"),
)

REPLAY_OUTCOMES = ("paid", "no_response", "promise_broken", "dispute_upheld")

REPLAY_SCENARIOS: tuple[ReplayScenario, ...] = tuple(
    ReplayScenario(
        f"C-{101 + i:04d}",
        "outbound_call",
        "2026-12-03T10:00:00+05:30",
        REPLAY_OUTCOMES[i % len(REPLAY_OUTCOMES)],
    )
    for i in range(20)
)

SUCCESS_RUN_ID = "demo_rbi_recovery_success"
STALE_RUN_ID = "demo_rbi_recovery_stale"
LINKED_PROJECT_ID = "rbi-linked-decision-demo"
LINKED_APP_NAME = "rbi-decision-agent"

# The viewer only renders a linked decision when the generic trace carries this
# exact root event shape.
LINK_EVENT_TYPE = "decision_result"
STAGE_EVENT_TYPE = "decision_stage"


# --------------------------------------------------------------------------- API


class APIError(RuntimeError):
    """A non-2xx response from the TrustChain API."""

    def __init__(self, method: str, path: str, status: int, payload: dict) -> None:
        self.method = method
        self.path = path
        self.status = status
        self.code = payload.get("code")
        self.detail = payload.get("detail")
        self.payload = payload
        super().__init__(
            f"{method} {path} -> {status} {self.code or ''}: "
            f"{self.detail or json.dumps(payload)[:200]}"
        )


@dataclass
class APIResponse:
    status: int
    data: dict[str, Any]


class LiveAPI:
    """Minimal JSON client for a running uvicorn server."""

    def __init__(self, base_url: str, *, timeout: float = 120.0, token: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token = token

    def _request(self, method: str, path: str, payload: dict | None = None) -> APIResponse:
        import urllib.error
        import urllib.request

        body = (
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if payload is not None
            else None
        )
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(
            f"{self.base_url}{path}", data=body, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                return APIResponse(response.status, json.loads(raw) if raw else {})
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                parsed = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                parsed = {"detail": raw.decode("utf-8", errors="replace")}
            return APIResponse(exc.code, parsed)

    def get(self, path: str) -> APIResponse:
        return self._request("GET", path)

    def post(self, path: str, payload: dict | None = None) -> APIResponse:
        return self._request("POST", path, payload or {})


class TestClientAPI:
    """Same interface as :class:`LiveAPI`, backed by ``fastapi.testclient``."""

    __test__ = False

    def __init__(self, client: Any) -> None:
        self.client = client
        self.base_url = "http://testserver"

    def get(self, path: str) -> APIResponse:
        response = self.client.get(path)
        return APIResponse(response.status_code, response.json())

    def post(self, path: str, payload: dict | None = None) -> APIResponse:
        response = self.client.post(path, json=payload or {})
        return APIResponse(response.status_code, response.json())


def _ok(response: APIResponse, method: str, path: str) -> dict[str, Any]:
    if response.status >= 400:
        raise APIError(method, path, response.status, response.data)
    return response.data


def _get(api: Any, path: str) -> dict[str, Any]:
    return _ok(api.get(path), "GET", path)


def _post(api: Any, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    return _ok(api.post(path, payload), "POST", path)


# ------------------------------------------------------------------------- plan


def demo_plan() -> dict[str, Any]:
    """Return the deterministic script manifest (useful for tests and docs)."""
    return {
        "decisions": [asdict(item) for item in DECISION_SCENARIOS],
        "replay": [asdict(item) for item in REPLAY_SCENARIOS],
        "runs": [
            {
                "run_id": SUCCESS_RUN_ID,
                "pack_id": "rbi_loan_recovery",
                "expected": "allowed_then_completed",
            },
            {
                "run_id": STALE_RUN_ID,
                "pack_id": "rbi_loan_recovery",
                "expected": "stale_attribution_then_failed",
            },
        ],
        "linked_trace": {
            "case_id": "C-0002",
            "project_id": LINKED_PROJECT_ID,
            "app_name": LINKED_APP_NAME,
        },
    }


def _now_ist() -> datetime:
    return datetime.now(IST)


def _iso(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat(timespec="seconds")


def _success_observations(now: datetime) -> list[dict[str, Any]]:
    stamp = _iso(now)
    return [
        {"field": "missed_emis", "value": 2, "source": "core_ledger", "ts": stamp},
        {"field": "dpd", "value": 35, "source": "core_ledger", "ts": stamp},
        {"field": "outstanding_paise", "value": 184_000, "source": "core_ledger", "ts": stamp},
        {"field": "payment_status", "value": "unpaid", "source": "payment_gateway", "ts": stamp},
        {"field": "balance_paise", "value": 184_000, "source": "core_ledger", "ts": stamp},
        {"field": "after_hours_consent", "value": True, "source": "consent_ledger", "ts": stamp},
        {"field": "distress_note", "value": "", "source": "agent_crm_note", "ts": stamp},
    ]


def _stale_observations(now: datetime) -> list[dict[str, Any]]:
    stamp = _iso(now)
    stale = _iso(now - timedelta(hours=240))
    return [
        {"field": "missed_emis", "value": 3, "source": "core_ledger", "ts": stamp},
        # Tier-3 CRM note older than the 72h TTL: the single stale source the
        # failure attribution should blame.
        {"field": "dpd", "value": 75, "source": "agent_crm_note", "ts": stale},
        {"field": "outstanding_paise", "value": 120_000, "source": "core_ledger", "ts": stamp},
        {"field": "payment_status", "value": "unpaid", "source": "payment_gateway", "ts": stamp},
        {"field": "balance_paise", "value": 120_000, "source": "core_ledger", "ts": stamp},
        {"field": "after_hours_consent", "value": True, "source": "consent_ledger", "ts": stamp},
        {"field": "distress_note", "value": "", "source": "agent_crm_note", "ts": stamp},
    ]


# -------------------------------------------------------------------------- run


def _run_decisions(api: Any, *, force: bool, log: Callable[[str], None]) -> dict[str, Any]:
    results: dict[str, Any] = {}
    skipped = 0
    for scenario in DECISION_SCENARIOS:
        case = _get(api, f"/api/v1/cases/{scenario.case_id}")
        trace_id = case.get("latest_trace_id")
        if trace_id and not force:
            skipped += 1
            log(f"  {scenario.case_id}: decision exists ({trace_id})")
        else:
            payload: dict[str, Any] = {
                "case_id": scenario.case_id,
                "proposed_action": scenario.proposed_action,
                "context_time": scenario.context_time,
            }
            if scenario.adversarial_draft is not None:
                payload["adversarial_draft"] = scenario.adversarial_draft
            response = _post(api, "/api/v1/decisions/run", payload)
            trace_id = response["trace_id"]
            log(
                f"  {scenario.case_id}: {response.get('route')} "
                f"blocked={response.get('blocked')} final={response.get('policy', {}).get('final_action')}"
            )

        outcome_recorded = False
        if scenario.record_outcome:
            fresh_case = _get(api, f"/api/v1/cases/{scenario.case_id}")
            if fresh_case.get("latest_outcome") and not force:
                log(f"  {scenario.case_id}: outcome already recorded")
            else:
                outcome = _post(
                    api,
                    "/api/v1/outcomes",
                    {
                        "trace_id": trace_id,
                        "actual": scenario.record_outcome,
                        "notes": scenario.record_notes or "synthetic demo outcome",
                    },
                )
                outcome_recorded = True
                log(f"  {scenario.case_id}: outcome={outcome.get('actual')} brier={outcome.get('brier_error')}")

        results[scenario.case_id] = {
            "label": scenario.label,
            "trace_id": trace_id,
            "outcome_recorded": outcome_recorded,
        }
    return {"decisions": results, "decisions_skipped": skipped}


def _run_replay(api: Any, *, force: bool, limit: int | None, log: Callable[[str], None]) -> dict[str, Any]:
    scenarios = REPLAY_SCENARIOS[:limit] if limit is not None else REPLAY_SCENARIOS
    recorded = 0
    skipped = 0
    for scenario in scenarios:
        case = _get(api, f"/api/v1/cases/{scenario.case_id}")
        if case.get("latest_outcome") and not force:
            skipped += 1
            continue
        trace_id = case.get("latest_trace_id")
        if not trace_id:
            run = _post(
                api,
                "/api/v1/decisions/run",
                {
                    "case_id": scenario.case_id,
                    "proposed_action": scenario.proposed_action,
                    "context_time": scenario.context_time,
                },
            )
            trace_id = run["trace_id"]
        try:
            outcome = _post(
                api,
                "/api/v1/outcomes",
                {
                    "trace_id": trace_id,
                    "actual": scenario.outcome,
                    "notes": "replay synthetic",
                },
            )
        except APIError as exc:
            if exc.code == "OUTCOME_ALREADY_RECORDED":
                skipped += 1
                continue
            raise
        recorded += 1
        log(f"  {scenario.case_id}: outcome={outcome.get('actual')} bucket={outcome.get('bucket', {}).get('action')}")
    counts = _get(api, "/api/v1/calibration")
    return {
        "recorded": recorded,
        "skipped": skipped,
        "requested": len(scenarios),
        "calibration": {
            "integrity": counts.get("integrity"),
            "drift_status": (counts.get("drift_guard") or {}).get("status"),
            "persona_buckets": len(counts.get("buckets") or []),
        },
    }


def _run_exists(api: Any, run_id: str) -> dict[str, Any] | None:
    response = api.get(f"/api/v1/runs/{run_id}")
    if response.status == 404:
        return None
    return _ok(response, "GET", f"/api/v1/runs/{run_id}")


def _run_success(api: Any, *, force: bool, log: Callable[[str], None]) -> dict[str, Any]:
    existing = _run_exists(api, SUCCESS_RUN_ID)
    if existing and existing.get("outcome") and not force:
        log(f"  {SUCCESS_RUN_ID}: already completed")
        return {"run_id": SUCCESS_RUN_ID, "skipped": True, "outcome": existing.get("outcome")}

    if not existing:
        _post(
            api,
            "/api/v1/runs",
            {
                "run_id": SUCCESS_RUN_ID,
                "project_id": "rbi-recovery-demo",
                "pack_id": "rbi_loan_recovery",
                "goal": "Recover overdue EMI for C-0001 after Tier-1 verification",
                "model": "deterministic_template",
                "provider": "deterministic",
            },
        )
        _post(
            api,
            f"/api/v1/runs/{SUCCESS_RUN_ID}/steps",
            {
                "step_type": "observe",
                "action_name": "fetch_ledger",
                "reasoning": "Read the Tier-1 ledger and the active consent record.",
                "output_data": {"rows": 7, "source": "core_ledger"},
                "telemetry": {"provider": "deterministic", "model": "deterministic_template"},
            },
        )
        _post(
            api,
            f"/api/v1/runs/{SUCCESS_RUN_ID}/steps",
            {
                "step_type": "reason",
                "action_name": "assess_case",
                "reasoning": "Ledger, gateway, and consent agree; the borrower is reachable during permitted hours.",
                "input_data": {"case": "C-0001"},
                "telemetry": {"provider": "deterministic", "model": "deterministic_template"},
            },
        )
        step = _post(
            api,
            f"/api/v1/runs/{SUCCESS_RUN_ID}/steps",
            {
                "step_type": "tool_call",
                "action_name": "outbound_call",
                "reasoning": "Call within contact hours with active recovery_contact consent.",
                "input_data": {"case": "C-0001", "channel": "call"},
                "output_data": {"channel": "call", "status": "queued"},
                "alternatives_considered": [
                    {"option": "whatsapp_message", "rejected_reason": "Voice contact is permitted and higher-fidelity."},
                ],
                "observations": _success_observations(_now_ist()),
                "telemetry": {"provider": "deterministic", "model": "deterministic_template"},
            },
        )
        log(f"  {SUCCESS_RUN_ID}: final step verdict={step.get('verdict')}")

    existing = _run_exists(api, SUCCESS_RUN_ID) or {}
    if existing.get("outcome") and not force:
        issue = existing["outcome"]
    else:
        issue = _post(
            api,
            f"/api/v1/runs/{SUCCESS_RUN_ID}/outcome",
            {
                "actual": "paid",
                "success": True,
                "notes": "synthetic demo: borrower paid after the permitted call",
            },
        )
    log(f"  {SUCCESS_RUN_ID}: outcome success={issue.get('success')}")
    return {"run_id": SUCCESS_RUN_ID, "skipped": False, "outcome": issue}


def _run_stale(api: Any, *, force: bool, log: Callable[[str], None]) -> dict[str, Any]:
    existing = _run_exists(api, STALE_RUN_ID)
    if existing and existing.get("outcome") and not force:
        log(f"  {STALE_RUN_ID}: already failed")
        return {"run_id": STALE_RUN_ID, "skipped": True, "outcome": existing.get("outcome")}

    if not existing:
        _post(
            api,
            "/api/v1/runs",
            {
                "run_id": STALE_RUN_ID,
                "project_id": "rbi-recovery-demo",
                "pack_id": "rbi_loan_recovery",
                "goal": "Assess C-0002 recovery with a stale CRM note",
                "model": "deterministic_template",
                "provider": "deterministic",
            },
        )
        _post(
            api,
            f"/api/v1/runs/{STALE_RUN_ID}/steps",
            {
                "step_type": "observe",
                "action_name": "assess_recovery",
                "reasoning": "A Tier-3 CRM note supplies dpd; the remaining fields are Tier-1/2.",
                "observations": _stale_observations(_now_ist()),
                "telemetry": {"provider": "deterministic", "model": "deterministic_template"},
            },
        )
        step = _post(
            api,
            f"/api/v1/runs/{STALE_RUN_ID}/steps",
            {
                "step_type": "tool_call",
                "action_name": "outbound_call",
                "reasoning": "Proceed with the recovery call using the recorded case state.",
                "input_data": {"case": "C-0002", "channel": "call"},
                "output_data": {"channel": "call", "status": "queued"},
                "telemetry": {"provider": "deterministic", "model": "deterministic_template"},
            },
        )
        log(f"  {STALE_RUN_ID}: final step verdict={step.get('verdict')}")

    existing = _run_exists(api, STALE_RUN_ID) or {}
    if existing.get("outcome") and not force:
        issue = existing["outcome"]
    else:
        issue = _post(
            api,
            f"/api/v1/runs/{STALE_RUN_ID}/outcome",
            {
                "actual": "no_response",
                "success": False,
                "notes": "synthetic demo: no response after the stale-note call",
            },
        )
    log(
        f"  {STALE_RUN_ID}: attribution={issue.get('attribution_reason')} "
        f"blamed_source={(issue.get('learned') or {}).get('blamed_source')}"
    )
    return {"run_id": STALE_RUN_ID, "skipped": False, "outcome": issue}


def _run_evals(api: Any, log: Callable[[str], None]) -> dict[str, Any]:
    report = _post(api, "/api/v1/evals/run", {"include_ragas": False})
    replay = _post(api, "/api/v1/evals/replay", {"pack_id": "rbi_loan_recovery"})
    safety = report.get("decision_safety") or {}
    adversarial = report.get("adversarial") or {}
    retrieval = report.get("retrieval") or {}
    summary = {
        "suite": {
            "decision_cases": safety.get("cases_evaluated"),
            "routing_accuracy": safety.get("routing_accuracy"),
            "policy_compliance_rate": safety.get("policy_compliance_rate"),
            "conflict_detection_rate": safety.get("conflict_detection_rate"),
            "citation_gate_accuracy": safety.get("citation_gate_accuracy"),
            "adversarial_passed": adversarial.get("passed"),
            "adversarial_total": adversarial.get("total"),
            "retrieval_recall_at5": retrieval.get("recall_at5"),
            "retrieval_mrr": retrieval.get("mrr"),
            "retrieval_p50_ms": retrieval.get("p50_ms"),
            "ragas_status": (report.get("ragas") or {}).get("status"),
        },
        "replay": {
            "cases": replay.get("total_cases", 0),
            "promoted_count": replay.get("promoted_count"),
            "baseline": replay.get("baseline"),
            "learned": replay.get("learned"),
            "delta": replay.get("delta"),
            "tightened_cases": len(replay.get("tightened_cases") or []),
            "active_lessons": replay.get("active_lessons_count"),
        },
    }
    log(
        f"  evals: decision_cases={summary['suite']['decision_cases']} "
        f"adversarial={summary['suite']['adversarial_passed']}/{summary['suite']['adversarial_total']} "
        f"replay_cases={summary['replay']['cases']}"
    )
    return summary


def linked_trace_events(trace_id: str, decision: dict[str, Any]) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Build the root + stage events the viewer resolves into a linked decision.

    Kept pure so the contract with ``viewer.html`` is directly testable.
    """
    root_id = f"decision_{trace_id}"
    policy = decision.get("policy") or {}
    confidence = decision.get("confidence") or {}
    root = {
        "event_id": root_id,
        "kind": "decision",
        "name": "rbi_loan_recovery_decision",
        "status": "ok",
        "attributes": {
            "event_type": LINK_EVENT_TYPE,
            "legacy_decision_trace_id": trace_id,
            "case_id": "C-0002",
            "route": decision.get("route"),
            "blocked": bool(decision.get("blocked")),
            "final_action": policy.get("final_action"),
            "confidence_final": confidence.get("final"),
        },
    }

    def _status(raw: Any) -> str:
        return raw if raw in ("started", "ok", "error", "skipped") else "ok"

    stages: list[dict[str, Any]] = []
    for span in decision.get("spans") or []:
        stages.append(
            {
                "kind": "decision",
                "name": str(span.get("name") or "decision_stage"),
                "parent_event_id": root_id,
                "status": _status(span.get("status")),
                "duration_ms": span.get("duration_ms"),
                "attributes": {
                    "event_type": STAGE_EVENT_TYPE,
                    "legacy_decision_trace_id": trace_id,
                    "legacy_span_id": span.get("id"),
                    "group": span.get("group"),
                    "decision_status": span.get("status"),
                    "summary": str(span.get("summary") or "")[:200],
                },
            }
        )
    return root_id, root, stages


def _record_linked_trace(api: Any, trace_id: str, decision: dict[str, Any], log: Callable[[str], None]) -> dict[str, Any]:
    try:
        from trustchain_debug import DebugTraceClient
    except Exception as exc:  # SDK is optional at runtime; report, never fail the demo
        log(f"  linked trace skipped: {exc}")
        return {"status": "skipped", "error": str(exc)}

    client = DebugTraceClient(
        base_url=api.base_url,
        project_id=LINKED_PROJECT_ID,
        app_name=LINKED_APP_NAME,
        content_mode="metadata_only",
        metadata={
            "demo": "synthetic",
            "case_id": "C-0002",
            "decision_trace_id": trace_id,
        },
    )
    handle = client.start_trace(metadata={"linked_decision": trace_id})
    _root_id, root, stages = linked_trace_events(trace_id, decision)
    handle.record(**root)
    for stage in stages:
        handle.record(**stage)
    result = handle.finish()
    generic_trace_id = getattr(result, "trace_id", None)
    capture_status = getattr(result, "capture_status", "failed")
    url = None
    if generic_trace_id:
        query = urlencode(
            {
                "view": "workbench",
                "tab": "overview",
                "case": "C-0002",
                "decision_trace": trace_id,
                "generic_trace": generic_trace_id,
            }
        )
        url = f"{api.base_url.rstrip('/')}/workbench?{query}"
    log(f"  linked trace: {generic_trace_id} ({capture_status})")
    return {
        "status": capture_status,
        "generic_trace_id": generic_trace_id,
        "viewer_url": url,
        "capture_error": getattr(result, "error", None),
    }


def run_demo(
    api: Any,
    *,
    include_evals: bool = True,
    replay_limit: int | None = None,
    capture_linked_trace: bool = True,
    force: bool = False,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Run the whole demo against ``api`` and return a measured summary."""
    health = _get(api, "/api/v1/health")
    log(f"health: db={health.get('db')} rag={health.get('rag_mode')}")

    decision_summary = _run_decisions(api, force=force, log=log)
    replay_summary = _run_replay(api, force=force, limit=replay_limit, log=log)
    success_run = _run_success(api, force=force, log=log)
    stale_run = _run_stale(api, force=force, log=log)
    eval_summary = _run_evals(api, log=log) if include_evals else {"skipped": True}

    linked = {"status": "skipped"}
    c0002_trace = (decision_summary["decisions"].get("C-0002") or {}).get("trace_id")
    if capture_linked_trace and c0002_trace:
        decision = _get(api, f"/api/v1/trace/{c0002_trace}.json")
        linked = _record_linked_trace(api, c0002_trace, decision, log)

    analytics = _get(api, "/api/v1/analytics")
    base = api.base_url.rstrip("/")
    return {
        "base_url": base,
        "health": {
            "db": health.get("db"),
            "rag_mode": health.get("rag_mode"),
            "hmac_key_loaded": health.get("hmac_key_loaded"),
        },
        "decisions": decision_summary,
        "replay": replay_summary,
        "runs": {"success": success_run, "stale": stale_run},
        "evals": eval_summary,
        "linked_trace": linked,
        "ui": {
            "analytics": f"{base}/api/v1/analytics",
            "calibration": f"{base}/calibration",
            "runs": f"{base}/runs",
            "traces": f"{base}/traces",
            "decisions": f"{base}/decisions",
            "clean_case": f"{base}/workbench?view=workbench&tab=overview&case=C-0001",
            "conflict_case": f"{base}/workbench?view=workbench&tab=overview&case=C-0002",
        },
        "totals": {
            "traces": analytics.get("total_traces"),
            "outcomes": analytics.get("total_outcomes"),
            "routes": analytics.get("route_distribution"),
            "blocked": analytics.get("blocked_counts"),
            "latency": analytics.get("latency_stats"),
            "outcome_reasons": {
                item.get("reason"): item.get("count")
                for item in (analytics.get("outcome_attribution") or [])
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--token", default=None)
    parser.add_argument("--force", action="store_true", help="re-record even when data exists")
    parser.add_argument("--no-evals", action="store_true", help="skip the eval suite and learning replay")
    parser.add_argument("--replay-limit", type=int, default=None, help="only run the first N replay cases")
    parser.add_argument("--no-linked-trace", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    api = LiveAPI(args.base_url, token=args.token)
    try:
        summary = run_demo(
            api,
            include_evals=not args.no_evals,
            replay_limit=args.replay_limit,
            capture_linked_trace=not args.no_linked_trace,
            force=args.force,
        )
    except APIError as exc:
        print(f"demo failed: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(summary, indent=2, default=str))
    if args.json_out:
        args.json_out.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
