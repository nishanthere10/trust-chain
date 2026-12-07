from __future__ import annotations

import json

import pytest

from scripts import bench_scenarios
from scripts.bench_scenarios import SCENARIOS, mean_if_complete, measure_once, p50, p95


def test_p50_uses_arithmetic_median_for_even_and_odd_samples() -> None:
    assert p50([1, 3, 5]) == 3
    assert p50([1, 2, 3, 4]) == 2.5


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([7], 7),
        ([1, 2], 2),
        ([1, 2, 3, 4, 5], 5),
        (list(range(1, 11)), 10),
    ],
)
def test_p95_uses_nearest_rank_for_small_and_ten_samples(values, expected) -> None:
    assert p95(values) == expected


def test_missing_token_usage_stays_unavailable_but_measured_zero_stays_zero() -> None:
    assert mean_if_complete([0, 0, 0]) == 0
    assert mean_if_complete([12, None]) is None


def test_conflict_waiver_benchmark_exercises_injected_gate(monkeypatch) -> None:
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps(
                {
                    "e2e_ms": 1.0,
                    "conflict_count": 1,
                    "citation_gate_passed": False,
                    "citation_gate_result": "REFUSED: UNGROUNDED_WAIVER_CLAIM",
                    "telemetry": {
                        "provider": "redteam_probe",
                        "model": "redteam_probe",
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                    },
                    "spans": [{"id": "gate", "duration_ms": 0.2}],
                }
            ).encode()

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data)
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr("scripts.bench_scenarios.get_server_rss", lambda: None)

    _, case_id, action, ctx, adversarial_draft = SCENARIOS[2]
    result = measure_once(case_id, action, ctx, adversarial_draft)

    assert captured["payload"]["case_id"] == "C-0002"
    assert captured["payload"]["adversarial_draft"]["message_text"].startswith("We can settle")
    assert result["provider"] == "redteam_probe"
    assert result["citation_gate_passed"] is False
    assert result["citation_gate_result"] == "REFUSED: UNGROUNDED_WAIVER_CLAIM"
    assert result["stage_timings_ms"]["gate"] == 0.2


def test_benchmark_fails_without_successful_samples(monkeypatch, tmp_path, capsys) -> None:
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps(
                {
                    "status": "ok",
                    "rag_mode": "synthetic-test",
                    "cloud_llm": {"provider": "groq", "configured": True},
                }
            ).encode()

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: Response())
    def fail_sample(*_args):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(bench_scenarios, "SCENARIOS", [("only scenario", "C-1", "sms", "now", None)])
    monkeypatch.setattr(bench_scenarios, "RUNS", 1)
    monkeypatch.setattr(bench_scenarios, "measure_once", fail_sample)
    monkeypatch.setattr(bench_scenarios, "__file__", str(tmp_path / "scripts" / "bench.py"))
    monkeypatch.setattr("sys.argv", ["bench_scenarios.py"])

    assert bench_scenarios.main() == 1
    assert "0/1 successful samples" in capsys.readouterr().err
    assert not (tmp_path / "data" / "benchmark.json").exists()


def test_percentiles_reject_empty_samples() -> None:
    with pytest.raises(ValueError, match="at least one observation"):
        p50([])
    with pytest.raises(ValueError, match="at least one observation"):
        p95([])
