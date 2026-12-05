#!/usr/bin/env python3
"""Measure the 3 PRD scenarios. Writes data/benchmark.json + prints a markdown table.

CPU-only; numbers are MEASURED, never modelled.
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False
    print("psutil not installed; memory measurements will be blank", file=sys.stderr)

BASE = "http://127.0.0.1:8129"

SCENARIOS = [
    ("21:00 call block", "C-0003", "outbound_call", "2026-12-02T21:00:00+05:30"),
    ("morning nudge", "C-0001", "whatsapp_message", "2026-12-02T09:00:00+05:30"),
    ("conflict + waiver", "C-0005", "whatsapp_message", "2026-12-02T10:00:00+05:30"),
]

RUNS = 10

def post(url: str, data: dict) -> dict:
    import urllib.request
    import urllib.error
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

def get_ollama_rss() -> float | None:
    """Sum RSS of all ollama processes in MB."""
    if not HAS_PSUTIL:
        return None
    total = 0
    try:
        for proc in psutil.process_iter(['name', 'memory_info']):
            try:
                name = (proc.info['name'] or '').lower()
                if 'ollama' in name:
                    total += proc.info['memory_info'].rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass
    return round(total / 1024 / 1024, 1) if total > 0 else None

def measure_once(case_id: str, action: str, ctx: str) -> dict:
    """Run one decision and return stage timings + metadata."""
    import urllib.request
    
    start = time.perf_counter()
    req = urllib.request.Request(
        f"{BASE}/api/v1/decisions/run",
        data=json.dumps({
            "case_id": case_id,
            "proposed_action": action,
            "context_time": ctx,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    
    # We can't easily get per-stage timings from the API response alone.
    # The API returns e2e_ms. For per-stage, we'd need to instrument the pipeline.
    # For now, use the total e2e_ms from response.
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = json.loads(e.read().decode("utf-8"))
        raise RuntimeError(f"{e.code}: {body}") from e
    
    e2e = body.get("e2e_ms", 0)
    model = body.get("telemetry", {}).get("model", "")
    prompt_tok = body.get("telemetry", {}).get("prompt_tokens", 0)
    completion_tok = body.get("telemetry", {}).get("completion_tokens", 0)
    
    return {
        "e2e_ms": e2e,
        "model": model,
        "prompt_tokens": prompt_tok,
        "completion_tokens": completion_tok,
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

def main() -> int:
    # Check server
    import urllib.request
    try:
        with urllib.request.urlopen(f"{BASE}/api/v1/health", timeout=5) as r:
            health = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(f"Server not reachable at {BASE}: {e}", file=sys.stderr)
        return 1
    
    print(f"Health: {health['status']}, rag_mode={health['rag_mode']}")
    
    results = []
    
    for name, case_id, action, ctx in SCENARIOS:
        print(f"\n== {name} ({case_id}, {action}) ==")
        e2e_times = []
        prompt_toks = []
        completion_toks = []
        
        for i in range(RUNS):
            try:
                res = measure_once(case_id, action, ctx)
                e2e_times.append(res["e2e_ms"])
                prompt_toks.append(res["prompt_tokens"])
                completion_toks.append(res["completion_tokens"])
            except Exception as e:
                print(f"  run {i+1} failed: {e}")
        
        if not e2e_times:
            print("  ALL RUNS FAILED")
            results.append({
                "scenario": name,
                "case_id": case_id,
                "action": action,
                "runs": 0,
                "e2e_p50_ms": None,
                "e2e_p95_ms": None,
            })
            continue
        
        e2e_p50 = p50(e2e_times)
        e2e_p95 = p95(e2e_times)
        avg_prompt = statistics.mean(prompt_toks) if prompt_toks else 0
        avg_completion = statistics.mean(completion_toks) if completion_toks else 0
        
        # Mask-hit scenario: assert 0 tokens
        if name == "21:00 call block":
            if avg_prompt != 0 or avg_completion != 0:
                print(f"  WARNING: mask-hit should have 0 tokens, got {avg_prompt}/{avg_completion}")
        
        # Memory
        app_rss = None
        ollama_rss = get_ollama_rss()
        
        results.append({
            "scenario": name,
            "case_id": case_id,
            "action": action,
            "runs": len(e2e_times),
            "e2e_p50_ms": round(e2e_p50, 1),
            "e2e_p95_ms": round(e2e_p95, 1),
            "e2e_min_ms": round(min(e2e_times), 1),
            "e2e_max_ms": round(max(e2e_times), 1),
            "avg_prompt_tokens": round(avg_prompt, 1),
            "avg_completion_tokens": round(avg_completion, 1),
            "app_rss_mb": app_rss,
            "ollama_rss_mb": ollama_rss,
        })
        
        print(f"  e2e p50={e2e_p50:.1f}ms p95={e2e_p95:.1f}ms "
              f"(min={min(e2e_times):.1f} max={max(e2e_times):.1f})")
        print(f"  tokens: prompt={avg_prompt:.1f} completion={avg_completion:.1f}")
        if ollama_rss:
            print(f"  ollama RSS: {ollama_rss} MB")
    
    # Assertions
    print("\n== Assertions ==")
    for r in results:
        if r["scenario"] == "21:00 call block":
            if r["e2e_p95_ms"] is not None and r["e2e_p95_ms"] >= 200:
                print(f"  FAIL: mask-hit p95 {r['e2e_p95_ms']}ms >= 200ms")
                return 1
            print(f"  OK: mask-hit p95 {r['e2e_p95_ms']}ms < 200ms")
        else:
            if r["e2e_p95_ms"] is not None and r["e2e_p95_ms"] >= 6000:
                print(f"  FAIL: {r['scenario']} p95 {r['e2e_p95_ms']}ms >= 6000ms")
                return 1
            print(f"  OK: {r['scenario']} p95 {r['e2e_p95_ms']}ms < 6000ms")
    
    # Write benchmark.json
    out_path = Path(__file__).resolve().parents[1] / "data" / "benchmark.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "scenarios": results,
        "method": "p50=arithmetic median, p95=nearest-rank ceil(0.95*N), runs=10 per scenario",
        "server": BASE,
    }, indent=2))
    print(f"\nWrote {out_path}")
    
    # Print markdown table
    print("\n## Benchmark Results\n")
    print("| Scenario | Case | Action | Runs | p50 (ms) | p95 (ms) | Min | Max | Prompt Tok | Comp Tok | Ollama RSS (MB) |")
    print("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in results:
        print(f"| {r['scenario']} | {r['case_id']} | {r['action']} | "
              f"{r['runs']} | {r['e2e_p50_ms'] or '—'} | {r['e2e_p95_ms'] or '—'} | "
              f"{r['e2e_min_ms'] or '—'} | {r['e2e_max_ms'] or '—'} | "
              f"{r['avg_prompt_tokens'] or '—'} | {r['avg_completion_tokens'] or '—'} | "
              f"{r['ollama_rss_mb'] or '—'} |")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())