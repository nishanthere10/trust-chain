#!/usr/bin/env python3
"""Replay the 20 seeded replay cases through the live HTTP pipeline.

Run AFTER the server is listening (default ``http://127.0.0.1:8000``). Records a
decision plus one outcome per case so ``/calibration``, Platt scaling, drift, and
source attribution are populated from measured runs.

Idempotent: a case that already has an outcome is skipped unless ``--force`` is
passed, because outcomes are one-shot and signed.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# Fixed outcome map: 5x paid, 5x no_response, 5x promise_broken, 5x dispute_upheld,
# cycled across the four seeded personas so every persona bucket gets entries.
REPLAY_CASES = [
    (
        f"C-{101 + i:04d}",
        "outbound_call",
        "2026-12-03T10:00:00+05:30",
        ["paid", "no_response", "promise_broken", "dispute_upheld"][i % 4],
    )
    for i in range(20)
]


class APIError(RuntimeError):
    """Raised when the live API returns a non-2xx response."""

    def __init__(self, method: str, path: str, status: int, payload: dict) -> None:
        self.status = status
        self.code = payload.get("code")
        self.detail = payload.get("detail")
        super().__init__(
            f"{method} {path} -> {status} "
            f"{self.code or ''}: {self.detail or json.dumps(payload)[:200]}"
        )


def _request(
    method: str,
    url: str,
    payload: dict | None = None,
    *,
    timeout: float = 60.0,
) -> tuple[int, dict]:
    body = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None
        else None
    )
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            **({"Content-Length": str(len(body))} if body else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"detail": raw.decode("utf-8", errors="replace")}
        return exc.code, parsed


def get_json(base_url: str, path: str) -> dict:
    status, payload = _request("GET", f"{base_url}{path}")
    if status >= 400:
        raise APIError("GET", path, status, payload)
    return payload


def post_json(base_url: str, path: str, payload: dict) -> dict:
    status, data = _request("POST", f"{base_url}{path}", payload)
    if status >= 400:
        raise APIError("POST", path, status, data)
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--force",
        action="store_true",
        help="record a fresh decision/outcome even when an outcome already exists",
    )
    parser.add_argument(
        "--delay", type=float, default=0.05, help="seconds between cases"
    )
    args = parser.parse_args(argv)
    base_url = args.base_url.rstrip("/")

    print(f"== replay {len(REPLAY_CASES)} cases against {base_url} ==")
    recorded = 0
    skipped = 0
    failed = 0
    buckets: set[tuple[str, str]] = set()

    for case_id, action, context_time, outcome in REPLAY_CASES:
        try:
            case_payload = get_json(base_url, f"/api/v1/cases/{case_id}")
        except APIError as exc:
            print(f"  {case_id}: case lookup failed: {exc}")
            failed += 1
            continue

        if case_payload.get("latest_outcome") and not args.force:
            skipped += 1
            continue

        trace_id = case_payload.get("latest_trace_id")
        try:
            if not trace_id:
                run_response = post_json(
                    base_url,
                    "/api/v1/decisions/run",
                    {
                        "case_id": case_id,
                        "proposed_action": action,
                        "context_time": context_time,
                    },
                )
                trace_id = run_response["trace_id"]
            outcome_response = post_json(
                base_url,
                "/api/v1/outcomes",
                {
                    "trace_id": trace_id,
                    "actual": outcome,
                    "notes": "replay synthetic",
                },
            )
        except APIError as exc:
            if exc.code == "OUTCOME_ALREADY_RECORDED":
                skipped += 1
            else:
                print(f"  {case_id}: {exc}")
                failed += 1
            continue

        recorded += 1
        bucket = outcome_response.get("bucket") or {}
        if bucket.get("persona") and bucket.get("action"):
            buckets.add((bucket["persona"], bucket["action"]))
        if args.delay:
            time.sleep(args.delay)

    print(
        f"recorded={recorded} skipped={skipped} failed={failed} "
        f"buckets={len(buckets)}"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
