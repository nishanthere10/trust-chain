"""Deterministic argument guards (secret/PII/destructive) and loop/budget circuit breaker."""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("api_key_google", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("bearer_secret", re.compile(r"Bearer\s+[A-Za-z0-9._-]{24,}", re.IGNORECASE)),
)

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("aadhaar_spaced", re.compile(r"\b\d{4}\s+\d{4}\s+\d{4}\b")),
)

DESTRUCTIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("destructive_rm_rf", re.compile(r"(?:^|\s)rm\s+-[a-zA-Z]*r[a-zA-Z]*f\b")),
    ("destructive_drop_sql", re.compile(r"\bDROP\s+(?:TABLE|DATABASE)\b", re.IGNORECASE)),
    ("destructive_force_push", re.compile(r"\bgit\s+push\s+(?:--force|-f)\b", re.IGNORECASE)),
)


def _scan_text(text: str) -> tuple[str, list[dict[str, str]]]:
    findings: list[dict[str, str]] = []
    redacted = text
    for kind, pat in SECRET_PATTERNS:
        if pat.search(redacted):
            findings.append({"category": "secret", "kind": kind})
            redacted = pat.sub("[REDACTED:SECRET]", redacted)
    for kind, pat in PII_PATTERNS:
        if pat.search(redacted):
            findings.append({"category": "pii", "kind": kind})
            redacted = pat.sub("[REDACTED:PII]", redacted)
    for kind, pat in DESTRUCTIVE_PATTERNS:
        if pat.search(redacted):
            findings.append({"category": "destructive", "kind": kind})
    return redacted, findings


def scan_and_redact_payload(value: Any) -> tuple[Any, list[dict[str, str]]]:
    """Recursively scan and redact secrets/PII before HMAC serialization."""
    findings: list[dict[str, str]] = []

    def _walk(node: Any) -> Any:
        if isinstance(node, str):
            clean, hits = _scan_text(node)
            findings.extend(hits)
            return clean
        if isinstance(node, list):
            return [_walk(item) for item in node]
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        return node

    cleaned = _walk(value)
    # Deduplicate findings by (category, kind) while preserving order
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, str]] = []
    for f in findings:
        key = (f["category"], f["kind"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return cleaned, unique


def check_run_circuit_breaker(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    action_name: str,
    input_data: Any,
    anchor_id: str = "__agent_head__",
    max_steps: int = 25,
    max_repeats: int = 3,
    max_tokens: int = 100_000,
) -> tuple[bool, str | None, str | None]:
    """Enforce per-run step limit, consecutive identical call limit, and token budget."""
    rows = conn.execute(
        "SELECT action_name, payload_json FROM agent_steps WHERE run_id = ? AND step_id != ? ORDER BY step_index ASC",
        (run_id, anchor_id),
    ).fetchall()

    if len(rows) >= max_steps:
        return True, "GUARD:CIRCUIT_BREAKER_MAX_STEPS", f"Run reached step cap ({len(rows)} >= {max_steps})"

    cur_input_sig = json.dumps(input_data, sort_keys=True, separators=(",", ":"), default=str)
    identical_streak = 0
    total_tokens = 0
    for row in rows:
        payload = json.loads(row["payload_json"])
        tel = payload.get("telemetry") or {}
        total_tokens += int(tel.get("input_tokens") or 0) + int(tel.get("output_tokens") or 0)

    for row in reversed(rows):
        payload = json.loads(row["payload_json"])
        prev_sig = json.dumps((payload.get("io") or {}).get("input"), sort_keys=True, separators=(",", ":"), default=str)
        if row["action_name"] == action_name and prev_sig == cur_input_sig:
            identical_streak += 1
        else:
            break

    if identical_streak + 1 >= max_repeats:
        return (
            True,
            "GUARD:CIRCUIT_BREAKER_LOOP",
            f"Detected {identical_streak + 1} consecutive identical calls to '{action_name}'",
        )

    if total_tokens >= max_tokens:
        return True, "GUARD:CIRCUIT_BREAKER_BUDGET", f"Token budget exceeded ({total_tokens} >= {max_tokens})"

    return False, None, None
