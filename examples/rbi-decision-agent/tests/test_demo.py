from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from demo import (  # noqa: E402
    ApiResponse,
    calibration_sample_count,
    decision_attributes,
    record_decision_events,
    make_parser,
    record_outcome_event,
    run_demo,
)


class RecordingHandle:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def record(self, **event) -> None:
        self.events.append(event)


class DemoContractTests(unittest.TestCase):
    def test_decision_attributes_keep_sdk_and_legacy_ids_distinct(self) -> None:
        decision = {
            "trace_id": "tr_20261202_c-0006_001",
            "case_id": "C-0006",
            "route": "verify_and_nudge",
            "blocked": True,
            "citation_gate_passed": False,
            "citation_gate_result": "not_run",
            "policy": {"final_action": "whatsapp_message", "rule_ids": ["RBI/2026-27/223:454L"]},
            "confidence": {"prior": 60, "posterior": 50, "final": 56, "band": "medium"},
        }
        saved = {
            "trace_id": decision["trace_id"],
            "policy_check": decision["policy"],
            "confidence": decision["confidence"],
            "reasoning_path": {"gate_result": "not_run"},
            "telemetry": {
                "provider": "groq",
                "model": "llama-test-model",
                "prompt_tokens": 12,
                "completion_tokens": 8,
                "e2e_ms": 18.25,
            },
            "integrity": {"verified": True},
        }

        attrs = decision_attributes(decision, saved)

        self.assertEqual(attrs["legacy_decision_trace_id"], decision["trace_id"])
        self.assertEqual(attrs["rule_ids"], ["RBI/2026-27/223:454L"])
        self.assertTrue(attrs["legacy_decision_hmac_verified"])
        self.assertFalse(attrs["citation_gate_passed"])
        self.assertEqual(attrs["citation_gate_result"], "not_run")
        self.assertEqual(attrs["llm_provider"], "groq")
        self.assertEqual(attrs["llm_model"], "llama-test-model")
        self.assertEqual(attrs["llm_prompt_tokens"], 12)
        self.assertEqual(attrs["llm_completion_tokens"], 8)
        self.assertNotIn("draft_message", attrs)
        self.assertNotIn("borrower_name", attrs)

    def test_returned_spans_are_recorded_in_order_with_server_status_and_duration(self) -> None:
        decision = {
            "trace_id": "tr_20261202_c-0006_001",
            "case_id": "C-0006",
            "route": "verify_and_nudge",
            "policy": {"blocked": True, "final_action": "whatsapp_message", "rule_ids": ["RBI/2026-27/223:454L"]},
            "confidence": {"prior": 60, "posterior": 50, "final": 56, "band": "medium"},
            "spans": [
                {"id": "conflicts", "name": "Conflict checks", "group": "deterministic", "status": "warn", "summary": "CONFLICTING", "duration_ms": 0.25},
                {"id": "llm", "name": "LLM draft", "group": "ai", "status": "ok", "summary": "groq/model (12/8 tok)", "duration_ms": 9.0, "provider": "groq", "model": "model", "input_tokens": 12, "output_tokens": 8},
                {"id": "gate", "name": "Citation gate", "group": "policy", "status": "skipped", "summary": "not_run", "duration_ms": 0.0},
            ],
        }
        handle = RecordingHandle()
        root_id = record_decision_events(
            handle,
            decision,
            {"trace_id": decision["trace_id"], "policy_check": decision["policy"], "confidence": decision["confidence"], "integrity": {"verified": True}},
            ApiResponse({}, 200, 42.5, "2026-12-02T10:00:00Z", "2026-12-02T10:00:00.042Z"),
        )

        self.assertEqual([event["name"] for event in handle.events], ["Decision API result", "Conflict checks", "LLM draft", "Citation gate"])
        self.assertEqual(handle.events[1]["parent_event_id"], root_id)
        self.assertEqual(handle.events[1]["status"], "ok")
        self.assertEqual(handle.events[1]["attributes"]["decision_status"], "warn")
        self.assertEqual(handle.events[1]["duration_ms"], 0.25)
        self.assertEqual(handle.events[2]["attributes"]["provider"], "groq")
        self.assertEqual(handle.events[2]["attributes"]["input_tokens"], 12)
        self.assertEqual(handle.events[3]["status"], "skipped")
        self.assertEqual(handle.events[0]["attributes"]["legacy_decision_trace_id"], decision["trace_id"])
        self.assertEqual(handle.events[0]["attributes"]["decision_api_status"], 200)

    def test_calibration_count_requires_verified_ledger(self) -> None:
        self.assertIsNone(calibration_sample_count({"integrity": {"verified": False}, "buckets": []}, "persona", "action"))
        self.assertEqual(calibration_sample_count({"integrity": {"verified": True}, "buckets": []}, "persona", "action"), 0)
        self.assertEqual(
            calibration_sample_count(
                {"integrity": {"verified": True}, "buckets": [{"persona": "persona", "action": "action", "n": 3}]},
                "persona",
                "action",
            ),
            3,
        )

    def test_outcome_event_marks_only_verified_synthetic_feedback(self) -> None:
        handle = RecordingHandle()
        record_outcome_event(
            handle,
            "decision-root",
            "tr_20261202_c-0006_001",
            {"recorded": True, "actual": "paid", "integrity": {"verified": True}, "bucket": {"n": 1}},
            {"verified": True, "status": "verified"},
            0,
            1,
        )

        event = handle.events[0]
        self.assertEqual(event["status"], "ok")
        self.assertTrue(event["attributes"]["synthetic"])
        self.assertTrue(event["attributes"]["outcome_integrity_verified"])
        self.assertEqual(event["attributes"]["calibration_sample_count_before"], 0)
        self.assertEqual(event["attributes"]["calibration_sample_count_after"], 1)
        self.assertTrue(event["attributes"]["calibration_integrity_verified"])

    def test_decision_api_errors_still_propagate_when_capture_is_disabled(self) -> None:
        args = make_parser().parse_args(["--no-capture"])
        with patch("demo.api_json", side_effect=RuntimeError("decision API unavailable")):
            with self.assertRaisesRegex(RuntimeError, "decision API unavailable"):
                run_demo(args)

    def test_calibration_integrity_needs_verified_sample_count_increment(self) -> None:
        handle = RecordingHandle()
        record_outcome_event(
            handle,
            "decision-root",
            "tr_20261202_c-0006_001",
            {"recorded": True, "actual": "paid", "integrity": {"verified": True}, "bucket": {"n": 1}},
            {"verified": True, "status": "verified"},
            2,
            2,
        )
        self.assertFalse(handle.events[0]["attributes"]["calibration_integrity_verified"])


if __name__ == "__main__":
    unittest.main()
