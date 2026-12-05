#!/usr/bin/env python3
"""Run one synthetic decision and passively capture its returned telemetry."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
import uuid
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

OUTCOMES = ("paid", "no_response", "promise_broken", "dispute_upheld")
DEFAULT_CASE = "C-0006"
DEFAULT_ACTION = "in_person_visit"
DEFAULT_CONTEXT_TIME = "2026-12-02T10:00:00+05:30"


@dataclass(frozen=True)
class ApiResponse:
    data: dict
    status: int
    duration_ms: float
    started_at: str
    ended_at: str


class ApiError(RuntimeError):
    def __init__(self, status: int, code: str):
        super().__init__(f"TrustChain API returned HTTP {status} ({code})")
        self.status = status
        self.code = code


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def validate_base_url(value: str, name: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError(f"{name} must be an HTTP(S) origin without embedded credentials")
    if parsed.query or parsed.fragment:
        raise ValueError(f"{name} must not include a query string or fragment")
    return value.rstrip("/")


def api_json(
    base_url: str,
    path: str,
    *,
    token: str | None = None,
    payload: dict | None = None,
    timeout: float = 30.0,
) -> ApiResponse:
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    started_at = now_utc()
    start = time.perf_counter()
    request = urllib.request.Request(f"{base_url}{path}", data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            detail = {}
        raise ApiError(exc.code, str(detail.get("code") or detail.get("title") or "REQUEST_FAILED")) from None
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        ended_at = now_utc()

    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"TrustChain API returned invalid JSON for {path}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"TrustChain API returned an unexpected response for {path}")
    return ApiResponse(data, status, duration_ms, started_at, ended_at)


def calibration_sample_count(calibration: dict | None, persona: str | None, action: str) -> int | None:
    if not calibration or calibration.get("integrity", {}).get("verified") is not True:
        return None
    for bucket in calibration.get("buckets", []):
        if bucket.get("persona") == persona and bucket.get("action") == action:
            count = bucket.get("n")
            return count if isinstance(count, int) and count >= 0 else None
    return 0


def decision_attributes(decision: dict, signed_trace: dict | None) -> dict:
    policy = (signed_trace or {}).get("policy_check") or decision.get("policy") or {}
    confidence = (signed_trace or {}).get("confidence") or decision.get("confidence") or {}
    reasoning = (signed_trace or {}).get("reasoning_path") or {}
    telemetry = (signed_trace or {}).get("telemetry") or decision.get("telemetry") or {}
    return {
        "event_type": "decision_result",
        "case_id": decision.get("case_id"),
        "legacy_decision_trace_id": decision.get("trace_id"),
        "legacy_decision_hmac_verified": (signed_trace or {}).get("integrity", {}).get("verified"),
        "route": decision.get("route"),
        "blocked": bool(policy.get("blocked", decision.get("blocked", False))),
        "final_action": policy.get("final_action"),
        "rule_ids": list(policy.get("rule_ids") or []),
        "confidence_prior": confidence.get("prior"),
        "confidence_posterior": confidence.get("posterior"),
        "confidence_final": confidence.get("final"),
        "confidence_band": confidence.get("band"),
        "citation_gate_passed": decision.get("citation_gate_passed"),
        "citation_gate_result": reasoning.get("gate_result") or decision.get("citation_gate_result"),
        "llm_provider": telemetry.get("provider"),
        "llm_model": telemetry.get("model"),
        "llm_prompt_tokens": telemetry.get("prompt_tokens"),
        "llm_completion_tokens": telemetry.get("completion_tokens"),
        "server_e2e_ms": telemetry.get("e2e_ms", decision.get("e2e_ms")),
        "span_source": "decision_api_response",
    }


def record_decision_events(handle, decision: dict, signed_trace: dict | None, client_result: ApiResponse) -> str:
    root_id = f"decision-{uuid.uuid4().hex}"
    attrs = decision_attributes(decision, signed_trace)
    handle.record(
        kind="decision",
        name="Decision API result",
        status="ok",
        event_id=root_id,
        started_at=client_result.started_at,
        ended_at=client_result.ended_at,
        duration_ms=client_result.duration_ms,
        attributes={**attrs, "decision_api_status": client_result.status, "client_observed_request_ms": round(client_result.duration_ms, 3)},
    )

    for span in decision.get("spans", []):
        legacy_status = str(span.get("status") or "ok")
        span_attributes = {
            "event_type": "decision_stage",
            "legacy_decision_trace_id": decision.get("trace_id"),
            "legacy_span_id": span.get("id"),
            "group": span.get("group"),
            "decision_status": legacy_status,
            "summary": span.get("summary"),
            "duration_source": "decision_api_response",
        }
        if span.get("id") == "llm":
            span_attributes.update({
                "provider": span.get("provider"),
                "model": span.get("model"),
                "input_tokens": span.get("input_tokens"),
                "output_tokens": span.get("output_tokens"),
            })
        handle.record(
            kind="span",
            name=str(span.get("name") or span.get("id") or "Decision stage"),
            status="skipped" if legacy_status == "skipped" else "ok",
            event_id=f"{root_id}-{span.get('id') or uuid.uuid4().hex}",
            parent_event_id=root_id,
            duration_ms=span.get("duration_ms"),
            attributes=span_attributes,
        )
    return root_id


def record_outcome_event(
    handle,
    root_id: str,
    decision_id: str,
    outcome: dict,
    verification: dict | None,
    before_count: int | None,
    after_count: int | None,
) -> None:
    verified = bool(verification and verification.get("verified") is True and outcome.get("integrity", {}).get("verified") is True)
    calibration_verified = bool(
        verified
        and outcome.get("recorded") is True
        and before_count is not None
        and after_count == before_count + 1
    )
    handle.record(
        kind="outcome",
        name="Synthetic outcome and verification",
        status="ok" if verified else "error",
        parent_event_id=root_id,
        attributes={
            "event_type": "synthetic_outcome",
            "legacy_decision_trace_id": decision_id,
            "synthetic": True,
            "actual": outcome.get("actual"),
            "outcome_recorded": bool(outcome.get("recorded")),
            "outcome_integrity_status": (verification or {}).get("status", "unavailable"),
            "outcome_integrity_verified": verified,
            "calibration_integrity_verified": calibration_verified,
            "calibration_sample_count_before": before_count,
            "calibration_sample_count_after": after_count,
        },
    )


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Capture one synthetic SNH-AI-05 decision journey")
    parser.add_argument("--case-id", default=DEFAULT_CASE)
    parser.add_argument("--action", default=DEFAULT_ACTION)
    parser.add_argument("--context-time", default=DEFAULT_CONTEXT_TIME)
    parser.add_argument("--synthetic-outcome", choices=OUTCOMES, help="Explicitly record a synthetic test outcome")
    parser.add_argument("--no-capture", action="store_true", help="Run the decision without generic SDK capture")
    return parser


def run_demo(args: argparse.Namespace) -> dict:
    server_url = validate_base_url(os.environ.get("TRUSTCHAIN_SERVER_URL", "http://127.0.0.1:8000"), "TRUSTCHAIN_SERVER_URL")
    project_id = os.environ.get("TRUSTCHAIN_PROJECT_ID", "synthetic-rbi-decision-demo")
    token = os.environ.get("TRUSTCHAIN_API_TOKEN")
    trace_token = os.environ.get("TRUSTCHAIN_TRACE_API_TOKEN", token)

    handle = None
    capture_setup_error = None
    if not args.no_capture:
        try:
            trace_url = validate_base_url(os.environ.get("TRUSTCHAIN_TRACE_URL", server_url), "TRUSTCHAIN_TRACE_URL")
            capture_timeout = float(os.environ.get("TRUSTCHAIN_TRACE_TIMEOUT_SECONDS", "1"))
            if not math.isfinite(capture_timeout) or capture_timeout <= 0:
                raise ValueError("timeout must be positive and finite")
            from trustchain_debug import DebugTraceClient

            client = DebugTraceClient(
                base_url=trace_url,
                project_id=project_id,
                app_name="rbi-decision-agent",
                api_token=trace_token,
                content_mode="metadata_only",
                metadata={"synthetic": True, "scenario": "snh-ai-05-decision-demo", "case_id": args.case_id},
                timeout=capture_timeout,
            )
            handle = client.start_trace()
        except Exception as exc:
            capture_setup_error = f"SDK capture could not start ({type(exc).__name__})"

    app_error: Exception | None = None
    decision_result: ApiResponse | None = None
    decision: dict | None = None
    signed_trace: dict | None = None
    case_info: dict | None = None
    decision_verification: dict | None = None
    outcome_result: dict | None = None
    outcome_verification: dict | None = None
    calibration_before: dict | None = None
    calibration_after: dict | None = None
    root_event_id: str | None = None

    try:
        decision_result = api_json(
            server_url,
            "/api/v1/decisions/run",
            token=token,
            payload={"case_id": args.case_id, "proposed_action": args.action, "context_time": args.context_time},
        )
        decision = decision_result.data
        decision_id = decision.get("trace_id")
        if not isinstance(decision_id, str) or not decision_id:
            raise RuntimeError("Decision API returned no signed trace ID")

        signed_trace = api_json(server_url, f"/api/v1/trace/{decision_id}.json", token=token).data
        decision_verification = api_json(server_url, f"/api/v1/trace/{decision_id}/verify", token=token).data
        if signed_trace.get("trace_id") != decision_id or signed_trace.get("integrity", {}).get("verified") is not True or decision_verification.get("verified") is not True:
            raise RuntimeError("Saved decision trace did not pass its integrity checks")
        case_info = api_json(server_url, f"/api/v1/cases/{args.case_id}", token=token).data

        if args.synthetic_outcome:
            try:
                calibration_before = api_json(server_url, "/api/v1/calibration", token=token).data
            except Exception:
                calibration_before = None
            outcome_result = api_json(
                server_url,
                "/api/v1/outcomes",
                token=token,
                payload={"trace_id": decision_id, "actual": args.synthetic_outcome},
            ).data
            outcome_verification = api_json(
                server_url, f"/api/v1/outcomes/{decision_id}/verify", token=token
            ).data
            try:
                calibration_after = api_json(server_url, "/api/v1/calibration", token=token).data
            except Exception:
                calibration_after = None
    except Exception as exc:
        app_error = exc

    if handle is not None:
        if decision and decision_result:
            try:
                root_event_id = record_decision_events(handle, decision, signed_trace, decision_result)
            except Exception as exc:
                capture_setup_error = f"Decision event capture failed ({type(exc).__name__})"
        else:
            root_event_id = f"decision-{uuid.uuid4().hex}"
            handle.record(
                kind="decision",
                name="Decision API request",
                status="error",
                event_id=root_event_id,
                attributes={"event_type": "decision_request", "case_id": args.case_id, "error_type": type(app_error).__name__ if app_error else "unknown"},
            )

        if args.synthetic_outcome and root_event_id and outcome_result:
            before_count = calibration_sample_count(
                calibration_before,
                (case_info or {}).get("case", {}).get("persona"),
                (signed_trace or {}).get("policy_check", {}).get("final_action", ""),
            )
            after_count = calibration_sample_count(
                calibration_after,
                (case_info or {}).get("case", {}).get("persona"),
                (signed_trace or {}).get("policy_check", {}).get("final_action", ""),
            )
            try:
                record_outcome_event(
                    handle,
                    root_event_id,
                    str((decision or {}).get("trace_id") or ""),
                    outcome_result,
                    outcome_verification,
                    before_count,
                    after_count,
                )
            except Exception as exc:
                capture_setup_error = f"Outcome event capture failed ({type(exc).__name__})"
        elif args.synthetic_outcome and app_error and root_event_id:
            handle.record(
                kind="outcome",
                name="Synthetic outcome request",
                status="error",
                parent_event_id=root_event_id,
                attributes={"event_type": "synthetic_outcome", "synthetic": True, "error_type": type(app_error).__name__},
            )

        capture_started = time.perf_counter()
        try:
            capture_result = handle.finish("partial" if app_error or capture_setup_error else "complete")
            capture_elapsed_ms = (time.perf_counter() - capture_started) * 1000
            capture_status = capture_result.capture_status
            generic_trace_id = capture_result.trace_id
            capture_error = capture_result.error or capture_setup_error
        except Exception as exc:
            capture_elapsed_ms = (time.perf_counter() - capture_started) * 1000
            capture_status = "failed"
            generic_trace_id = handle.trace_id
            capture_error = f"SDK capture failed ({type(exc).__name__})"
    else:
        capture_elapsed_ms = 0.0
        capture_status = "disabled" if args.no_capture else "failed"
        generic_trace_id = None
        capture_error = None if args.no_capture else capture_setup_error

    if app_error:
        raise app_error

    if decision is None or decision_result is None or signed_trace is None:
        raise RuntimeError("Decision run completed without a verified saved decision record")

    policy = signed_trace.get("policy_check") or {}
    confidence = signed_trace.get("confidence") or {}
    outcome_summary = None
    if args.synthetic_outcome:
        before_count = calibration_sample_count(
            calibration_before,
            (case_info or {}).get("case", {}).get("persona"),
            policy.get("final_action", ""),
        )
        after_count = calibration_sample_count(
            calibration_after,
            (case_info or {}).get("case", {}).get("persona"),
            policy.get("final_action", ""),
        )
        outcome_summary = {
            "synthetic": True,
            "actual": outcome_result.get("actual") if outcome_result else args.synthetic_outcome,
            "integrity_status": (outcome_verification or {}).get("status", "unavailable"),
            "verified": bool(outcome_verification and outcome_verification.get("verified") is True),
            "calibration_sample_count_before": before_count,
            "calibration_sample_count_after": after_count,
        }

    result = {
        "data_label": "SYNTHETIC TEST DATA",
        "decision": {
            "case_id": decision.get("case_id"),
            "legacy_decision_trace_id": decision.get("trace_id"),
            "decision_hmac_verified": bool(decision_verification and decision_verification.get("verified")),
            "route": decision.get("route"),
            "blocked": bool(policy.get("blocked")),
            "final_action": policy.get("final_action"),
            "rule_ids": list(policy.get("rule_ids") or []),
            "confidence": confidence,
            "decision_api_status": decision_result.status,
            "stage_spans": [
                {key: span.get(key) for key in ("id", "name", "group", "status", "duration_ms", "summary")}
                for span in decision.get("spans", [])
            ],
            "citation_gate_passed": decision.get("citation_gate_passed"),
            "citation_gate_result": decision.get("citation_gate_result"),
            "response_message_sha256": hashlib.sha256(str(decision.get("draft_message") or "").encode("utf-8")).hexdigest(),
            "client_observed_request_ms": round(decision_result.duration_ms, 3),
            "server_measured_e2e_ms": signed_trace.get("telemetry", {}).get("e2e_ms"),
        },
        "outcome": outcome_summary,
        "generic_trace": {
            "trace_id": generic_trace_id,
            "capture_status": capture_status,
            "capture_duration_ms": round(capture_elapsed_ms, 3),
            "error": capture_error,
        },
    }
    if outcome_summary and not outcome_summary["verified"]:
        result["outcome"]["verification_error"] = "Outcome integrity did not verify"
    return result


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    try:
        result = run_demo(args)
    except Exception as exc:
        print(f"Demo failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    if result.get("outcome") and not result["outcome"].get("verified"):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
