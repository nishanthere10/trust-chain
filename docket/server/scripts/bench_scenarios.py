#!/usr/bin/env python3
"""Measure the three PRD scenarios and print their observed telemetry.

Numbers are measured, never modelled. The JSON output is a local artifact.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import psutil

BASE = "http://127.0.0.1:8129"

WAIVER_GATE_PROBE = {
    "message_text": "We can settle for 30% of the amount.",
    "cited_rule_ids": [],
    "reasoning_summary": "Synthetic benchmark gate probe.",
}

SCENARIOS = [
    ("21:00 call block", "C-0003", "outbound_call", "2026-12-02T21:00:00+05:30", None),
    ("morning nudge", "C-0001", "whatsapp_message", "2026-12-02T09:00:00+05:30", None),
    ("conflict + waiver gate", "C-0002", "whatsapp_message", "2026-12-02T10:00:00+05:30", WAIVER_GATE_PROBE),
]

RUNS = 10

def post(url: str, data: dict) -> dict:
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        raise RuntimeError(f"{e.code} {e.reason}: {body}") from e

def get_server_rss() -> float | None:
    """Measure RSS for the process serving BASE and its children, when visible."""
    try:
        pids = {
            connection.pid
            for connection in psutil.net_connections(kind="inet")
            if connection.pid
            and connection.status == psutil.CONN_LISTEN
            and connection.laddr
            and connection.laddr.port == int(BASE.rsplit(":", 1)[1])
        }
        processes = {}
        for pid in pids:
            try:
                process = psutil.Process(pid)
                processes[pid] = process
                processes.update({child.pid: child for child in process.children(recursive=True)})
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                return None
        if not processes:
            return None
        rss = 0
        for process in processes.values():
            try:
                rss += process.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                return None
        return round(rss / 1024 / 1024, 1)
    except (OSError, psutil.Error, RuntimeError, ValueError):
        return None

def measure_once(
    case_id: str,
    action: str,
    ctx: str,
    adversarial_draft: dict | None = None,
) -> dict:
    """Run one decision and return stage timings + metadata."""
    import urllib.error
    import urllib.request

    start = time.perf_counter()
    payload: dict[str, object] = {
        "case_id": case_id,
        "proposed_action": action,
        "context_time": ctx,
    }
    if adversarial_draft is not None:
        payload["adversarial_draft"] = adversarial_draft
    req = urllib.request.Request(
        f"{BASE}/api/v1/decisions/run",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = json.loads(e.read().decode("utf-8"))
        raise RuntimeError(f"{e.code}: {body}") from e

    request_ms = (time.perf_counter() - start) * 1000
    telemetry = body.get("telemetry") or {}
    stage_timings = {
        span.get("id"): span.get("duration_ms")
        for span in body.get("spans", [])
        if span.get("id") and span.get("duration_ms") is not None
    }

    return {
        "e2e_ms": body.get("e2e_ms"),
        "request_ms": request_ms,
        "provider": telemetry.get("provider"),
        "model": telemetry.get("model"),
        "prompt_tokens": telemetry.get("prompt_tokens"),
        "completion_tokens": telemetry.get("completion_tokens"),
        "conflict_count": body.get("conflict_count"),
        "citation_gate_passed": body.get("citation_gate_passed"),
        "citation_gate_result": body.get("citation_gate_result"),
        "stage_timings_ms": stage_timings,
        "server_rss_mb": get_server_rss(),
    }

def p50(xs: list[float]) -> float:
    if not xs:
        raise ValueError("p50 requires at least one observation")
    return float(statistics.median(xs))

def p95(xs: list[float]) -> float:
    """Return the nearest-rank 95th percentile (rank=ceil(0.95 * N))."""
    if not xs:
        raise ValueError("p95 requires at least one observation")
    ordered = sorted(xs)
    rank = (95 * len(ordered) + 99) // 100
    return ordered[rank - 1]

def mean_if_complete(values: list[int | float | None]) -> float | None:
    if not values or any(value is None for value in values):
        return None
    return round(statistics.mean(float(value) for value in values if value is not None), 1)


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}" if isinstance(value, float) else str(value)


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure synthetic TrustChain decision scenarios")
    parser.add_argument(
        "--require-groq",
        action="store_true",
        help="require a successful Groq generation for the morning-nudge scenario",
    )
    args = parser.parse_args()

    import urllib.request
    try:
        with urllib.request.urlopen(f"{BASE}/api/v1/health", timeout=5) as response:
            health = json.loads(response.read().decode("utf-8"))
    except (OSError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Server not reachable at {BASE}: {exc}", file=sys.stderr)
        return 1

    cloud = health.get("cloud_llm") or {}
    if args.require_groq and (cloud.get("provider") != "groq" or not cloud.get("configured")):
        print("Groq is not the configured online provider; no benchmark run started.", file=sys.stderr)
        return 1

    print(f"Health: {health['status']}, rag_mode={health['rag_mode']}")
    results = []

    for name, case_id, action, ctx, adversarial_draft in SCENARIOS:
        print(f"\n== {name} ({case_id}, {action}) ==")
        samples = []
        for run_number in range(RUNS):
            try:
                sample = measure_once(case_id, action, ctx, adversarial_draft)
                if args.require_groq and name == "morning nudge" and (
                    sample["provider"] != "groq"
                    or sample["model"] == "deterministic_template"
                ):
                    print("Groq generation was not observed; benchmark aborted without writing results.", file=sys.stderr)
                    return 1
                samples.append(sample)
            except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
                print(f"  run {run_number + 1} failed: {exc}")

        if len(samples) != RUNS:
            print(
                f"{name}: {len(samples)}/{RUNS} successful samples; refusing to write an incomplete benchmark.",
                file=sys.stderr,
            )
            return 1

        e2e = [float(sample["e2e_ms"]) for sample in samples if _number(sample["e2e_ms"])]
        request = [float(sample["request_ms"]) for sample in samples if _number(sample["request_ms"])]
        stage_ids = sorted({stage for sample in samples for stage in sample["stage_timings_ms"]})
        stages = {}
        for stage_id in stage_ids:
            values = [
                float(sample["stage_timings_ms"][stage_id])
                for sample in samples
                if _number(sample["stage_timings_ms"].get(stage_id))
            ]
            if values:
                stages[stage_id] = {
                    "samples": len(values),
                    "p50_ms": round(p50(values), 1),
                    "p95_ms": round(p95(values), 1),
                }

        providers = sorted({sample["provider"] for sample in samples if sample["provider"]})
        models = sorted({sample["model"] for sample in samples if sample["model"]})
        rss_values = [sample["server_rss_mb"] for sample in samples if _number(sample["server_rss_mb"])]
        prompt = mean_if_complete([sample["prompt_tokens"] for sample in samples])
        completion = mean_if_complete([sample["completion_tokens"] for sample in samples])
        row = {
            "scenario": name,
            "case_id": case_id,
            "action": action,
            "runs": len(samples),
            "failed_runs": RUNS - len(samples),
            "provider": providers[0] if len(providers) == 1 else providers or None,
            "model": models[0] if len(models) == 1 else models or None,
            "e2e_p50_ms": round(p50(e2e), 1) if e2e else None,
            "e2e_p95_ms": round(p95(e2e), 1) if e2e else None,
            "request_p50_ms": round(p50(request), 1) if request else None,
            "request_p95_ms": round(p95(request), 1) if request else None,
            "avg_prompt_tokens": prompt,
            "avg_completion_tokens": completion,
            "provider_usage_complete": bool(samples) and all(
                sample["prompt_tokens"] is not None and sample["completion_tokens"] is not None
                for sample in samples
            ),
            "conflict_counts": sorted(
                {sample["conflict_count"] for sample in samples if sample["conflict_count"] is not None}
            ),
            "citation_gate_results": sorted(
                {sample["citation_gate_result"] for sample in samples if sample["citation_gate_result"]}
            ),
            "stage_timings": stages,
            "server_rss_peak_mb": max(rss_values) if rss_values else None,
            "server_rss_samples": len(rss_values),
            "hosted_provider_rss_mb": None,
        }
        results.append(row)
        print(
            f"  {row['runs']}/{RUNS} runs · provider/model={row['provider']}/{row['model']} · "
            f"pipeline p50/p95={_fmt(row['e2e_p50_ms'])}/{_fmt(row['e2e_p95_ms'])} ms · "
            f"request p50/p95={_fmt(row['request_p50_ms'])}/{_fmt(row['request_p95_ms'])} ms"
        )
        print(f"  tokens in/out={_fmt(prompt)}/{_fmt(completion)} · server RSS peak={_fmt(row['server_rss_peak_mb'])} MB")
        if name == "21:00 call block" and samples and any(
            sample["prompt_tokens"] != 0 or sample["completion_tokens"] != 0
            for sample in samples
        ):
            print("  FAIL: policy-block path should make no LLM call and report zero tokens.", file=sys.stderr)
            return 1
        if name == "conflict + waiver gate" and any(
            not isinstance(sample["conflict_count"], int)
            or sample["conflict_count"] < 1
            or sample["provider"] != "redteam_probe"
            or sample["citation_gate_passed"] is not False
            or sample["citation_gate_result"] != "REFUSED: UNGROUNDED_WAIVER_CLAIM"
            for sample in samples
        ):
            print("  FAIL: conflict or synthetic waiver refusal was not observed.", file=sys.stderr)
            return 1

    print("\n== Assertions ==")
    for row in results:
        if row["scenario"] == "21:00 call block":
            if row["e2e_p95_ms"] is not None and row["e2e_p95_ms"] >= 200:
                print(f"  FAIL: policy-block pipeline p95 {row['e2e_p95_ms']} ms >= 200 ms")
                return 1
            print(f"  policy-block pipeline p95={_fmt(row['e2e_p95_ms'])} ms (acceptance: < 200 ms)")

    out_path = Path(__file__).resolve().parents[1] / "data" / "benchmark.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "scenarios": results,
        "method": {
            "p50": "arithmetic median",
            "p95": "nearest-rank ceil(0.95*N)",
            "runs_per_scenario": RUNS,
            "missing_provider_usage": None,
            "server_rss": "listener process and children when visible; otherwise null",
            "hosted_provider_rss": "not exposed by hosted providers; null",
        },
        "server": BASE,
    }, indent=2))
    print(f"\nWrote {out_path}")
    print("\n| Scenario | Provider/model | Runs | Pipeline p50/p95 ms | Request p50/p95 ms | Tokens in/out | Server RSS peak MB |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for row in results:
        print(
            f"| {row['scenario']} | {row['provider'] or '—'}/{row['model'] or '—'} | {row['runs']} | "
            f"{_fmt(row['e2e_p50_ms'])}/{_fmt(row['e2e_p95_ms'])} | "
            f"{_fmt(row['request_p50_ms'])}/{_fmt(row['request_p95_ms'])} | "
            f"{_fmt(row['avg_prompt_tokens'])}/{_fmt(row['avg_completion_tokens'])} | "
            f"{_fmt(row['server_rss_peak_mb'])} |"
        )
    print("Per-stage p50/p95 values are in benchmark.json; hosted-provider RSS is unavailable.")
    return 0

if __name__ == "__main__":
    sys.exit(main())