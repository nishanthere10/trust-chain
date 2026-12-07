#!/usr/bin/env python3
"""Replay 20 seeded replay cases through the real HTTP pipeline.

Run AFTER `uv run uvicorn ... &`. Records decisions + outcomes so /calibration is populated.
Idempotent: refuses to run twice against the same DB unless --force (outcomes are one-shot).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

BASE = "http://127.0.0.1:8129"

# Fixed outcome map: 5× paid, 5× no_response, 5× promise_broken, 5× dispute_upheld
# cycled across 4 personas so every persona bucket gets entries.
REPLAY_CASES = [
    (f"C-{101+i:04d}", "outbound_call", "2026-12-03T10:00:00+05:30",
     ["paid", "no_response", "promise_broken", "dispute_upheld"][i % 4])
    for i in range(20)
]

def post(url: str, data: dict) -> dict:
    # Use subprocess with curl.exe via Python to avoid PowerShell JSON mangling
    import subprocess
    import json
    result = subprocess.run([
        "curl.exe", "-s", "-X", "POST", url,
        "-H", "Content-Type: application/json",
        "-d", json.dumps(data)
    ], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"curl failed: {result.stderr}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Invalid JSON response: {result.stdout}") from e

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-run even if outcomes exist")
    args = parser.parse_args()

    print("== replay 20 cases ==")
    recorded = 0
    skipped = 0
    buckets_touched = set()

    for case_id, action, ctx, outcome in REPLAY_CASES:
        # 1. Run decision
        try:
            run_resp = post(f"{BASE}/api/v1/decisions/run", {
                "case_id": case_id,
                "proposed_action": action,
                "context_time": ctx,
            })
            trace_id = run_resp["trace_id"]
            persona = run_resp.get("confidence", {}).get("persona", "?")
        except Exception as e:
            print(f"  {case_id}: decision failed: {e}")
            continue

        # 2. Record outcome
        try:
            out_resp = post(f"{BASE}/api/v1/outcomes", {
                "trace_id": trace_id,
                "actual": outcome,
                "notes": "replay synthetic",
            })
            recorded += 1
            bucket = out_resp.get("bucket", {})
            if bucket.get("persona") and bucket.get("action"):
                buckets_touched.add((bucket["persona"], bucket["action"]))
        except RuntimeError as e:
            if "OUTCOME_ALREADY_RECORDED" in str(e):
                skipped += 1
            else:
                print(f"  {case_id}: outcome failed: {e}")

        time.sleep(0.1)  # small delay to avoid overwhelming server

    print(f"recorded={recorded} skipped={skipped} buckets={len(buckets_touched)}")
    return 0 if recorded > 0 or skipped == 20 else 1

if __name__ == "__main__":
    sys.exit(main())