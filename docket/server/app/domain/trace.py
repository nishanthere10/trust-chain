"""HMAC-SHA256 audit chain: canonical payload, append, export, verify.

Contract: docs/schema.md §5–§6. The signed bytes are exactly the stored
``payload_json`` text; verification never re-serialises a payload.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
from dataclasses import asdict
from datetime import datetime

from app.db import begin_immediate
from app.domain.confidence import final_confidence
from app.domain.evidence import IST

GENESIS = "0" * 64
ANCHOR_ID = "__head__"
SCHEMA_VERSION = "trustchain.v1"

AUTOMATED_ACTIONS = {"whatsapp_message", "sms", "outbound_call"}
HUMAN_ACTIONS = {"human_review", "no_action", "in_person_visit", "demand_notice"}


class HmacKeyMissing(RuntimeError):
    """Raised when ``TRUSTCHAIN_HMAC_KEY`` is absent or malformed."""


def canonical(payload: dict) -> bytes:
    """Exact schema §5 canonicalisation; the bytes stored are the bytes hashed."""
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def get_hmac_key() -> bytes:
    raw = os.environ.get("TRUSTCHAIN_HMAC_KEY", "").strip()
    if not raw:
        raise HmacKeyMissing("TRUSTCHAIN_HMAC_KEY is not set")
    try:
        key = bytes.fromhex(raw)
    except ValueError as exc:
        raise HmacKeyMissing("TRUSTCHAIN_HMAC_KEY must be hexadecimal") from exc
    if len(key) < 16:
        raise HmacKeyMissing("TRUSTCHAIN_HMAC_KEY must be at least 16 bytes")
    return key


def sign_block(key: bytes, prev_hash: str, payload_bytes: bytes) -> str:
    message = prev_hash.encode("ascii") + b"\n" + payload_bytes
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def anchor_value(key: bytes, head_hash: str) -> str:
    """Keyed anchor over ``HEAD:<head_hash>`` — no payload bytes (schema §5)."""
    return hmac.new(
        key, b"HEAD:" + head_hash.encode("ascii"), hashlib.sha256
    ).hexdigest()


def next_trace_id(case_id: str, now: datetime, seq: int) -> str:
    return f"tr_{now:%Y%m%d}_{case_id.lower()}_{seq:03d}"


def _evidence_snapshot(graph) -> list[dict]:
    return [
        {
            "id": item.id,
            "field": item.field,
            "value": item.value,
            "source": item.source,
            "trust_tier": item.trust_tier,
            "ts": item.ts.isoformat(timespec="seconds"),
            "is_verified": item.is_verified,
        }
        for item in graph.items
    ]


def _predicted_label(final_action: str) -> str:
    return "pay_within_48h" if final_action in AUTOMATED_ACTIONS else "no_prediction"


def build_payload(
    case,
    det,
    retrieval,
    draft,
    gate,
    trace_id: str,
    now: datetime,
    timing: dict,
) -> dict:
    """The 11-key trace (schema §6); ``integrity``/``outcome`` are placeholders."""
    return {
        "trace_id": trace_id,
        "borrower_id": case.borrower_id,
        "schema_version": SCHEMA_VERSION,
        "evidence": _evidence_snapshot(det.graph),
        "conflicts": [asdict(conflict) for conflict in det.conflicts],
        "confidence": {
            "prior": det.confidence.prior,
            "posterior": det.confidence.posterior,
            "band": det.confidence.band,
            "missing_fields": det.confidence.missing_fields,
            "route": det.confidence.route,
        },
        "policy_check": {
            "proposed_action": det.proposed_action,
            "blocked": det.mask.blocked,
            "final_action": det.final_action,
            "rule_ids": det.mask.rule_ids,
            "citation_gate_passed": gate.passed,
        },
        "reasoning_path": {
            "scorer_reason_codes": det.scorer.reason_codes,
            "llm_summary": draft.reasoning_summary,
            "cited_rules": draft.cited_rule_ids,
            "gate_result": gate.result,
            "refusal_rule_ids": gate.refusal_rule_ids,
            "claim_audit": det.claim_audit,
            "retrieval": {
                "mode": retrieval.mode,
                "sparse_top": retrieval.sparse_top,
                "dense_top": retrieval.dense_top,
                "fused_top": retrieval.fused_top,
                "reranked_top": retrieval.reranked_top,
                "scores": retrieval.scores,
            },
        },
        "outcome": {
            "predicted": _predicted_label(det.final_action),
            "actual": None,
            "brier_error": None,
            "attributed_node": None,
        },
        "telemetry": {
            "provider": timing.get("provider", "deterministic_template"),
            "model": timing.get("model", "deterministic_template"),
            "prompt_tokens": timing.get("prompt_tokens"),
            "completion_tokens": timing.get("completion_tokens"),
            "e2e_ms": round(float(timing.get("e2e_ms", 0.0)), 3),
        },
        "integrity": {"prev_hash": "", "hmac_sha256": "", "verified": True},
    }


def _head_seq(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM traces WHERE trace_id != ?",
        (ANCHOR_ID,),
    ).fetchone()
    return int(row["max_seq"])


def _prev_hash(conn: sqlite3.Connection, seq: int) -> str:
    if seq <= 1:
        return GENESIS
    row = conn.execute(
        "SELECT hmac_sha256 FROM traces WHERE seq = ?", (seq - 1,)
    ).fetchone()
    if row is None:
        raise RuntimeError(f"chain gap before seq {seq}")
    return row["hmac_sha256"]


def _upsert_anchor(conn: sqlite3.Connection, key: bytes, head_hash: str, now: datetime) -> None:
    conn.execute(
        """
        INSERT INTO traces (trace_id, seq, case_id, borrower_id, schema_version,
                            payload_json, prev_hash, hmac_sha256, created_at, e2e_ms)
        VALUES (?, 0, NULL, NULL, ?, '{}', ?, ?, ?, 0)
        ON CONFLICT(trace_id) DO UPDATE SET
            payload_json = excluded.payload_json,
            prev_hash   = excluded.prev_hash,
            hmac_sha256 = excluded.hmac_sha256,
            created_at  = excluded.created_at
        """,
        (ANCHOR_ID, SCHEMA_VERSION, GENESIS, anchor_value(key, head_hash),
         now.isoformat(timespec="seconds")),
    )


def append_trace(conn, case, det, retrieval, draft, gate, timing) -> str:
    """Append one signed decision block and refresh the anchor, atomically.

    Retries once on a ``seq`` uniqueness race (concurrent appends). Every other
    failure rolls back, so a trace is never half-written.
    """
    now = datetime.now(IST)
    key = get_hmac_key()

    for attempt in range(2):
        try:
            begin_immediate(conn)
            seq = _head_seq(conn) + 1
            trace_id = next_trace_id(case.id, now, seq)
            payload = build_payload(
                case, det, retrieval, draft, gate, trace_id, now, timing
            )
            signed = {
                name: value
                for name, value in payload.items()
                if name not in ("integrity", "outcome")
            }
            payload_bytes = canonical(signed)
            prev_hash = _prev_hash(conn, seq)
            block_hash = sign_block(key, prev_hash, payload_bytes)

            conn.execute(
                """
                INSERT INTO traces (trace_id, seq, case_id, borrower_id,
                                    schema_version, payload_json, prev_hash,
                                    hmac_sha256, created_at, e2e_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    seq,
                    case.id,
                    case.borrower_id,
                    SCHEMA_VERSION,
                    payload_bytes.decode("utf-8"),
                    prev_hash,
                    block_hash,
                    now.isoformat(timespec="seconds"),
                    round(float(timing.get("e2e_ms", 0.0)), 3),
                ),
            )
            _upsert_anchor(conn, key, block_hash, now)
            conn.commit()
            return trace_id
        except sqlite3.IntegrityError:
            conn.rollback()
            if attempt == 1:
                raise
        except Exception:
            conn.rollback()
            raise

    raise RuntimeError("unreachable")


def get_trace(conn: sqlite3.Connection, trace_id: str) -> dict:
    """Export a trace with integrity, current outcome and read-time ``final``."""
    row = conn.execute(
        "SELECT * FROM traces WHERE trace_id = ? AND trace_id != ?",
        (trace_id, ANCHOR_ID),
    ).fetchone()
    if row is None:
        raise KeyError("TRACE_NOT_FOUND")

    payload = json.loads(row["payload_json"])
    key = get_hmac_key()
    recomputed = sign_block(key, row["prev_hash"], row["payload_json"].encode("utf-8"))
    payload["integrity"] = {
        "prev_hash": row["prev_hash"],
        "hmac_sha256": row["hmac_sha256"],
        "verified": recomputed == row["hmac_sha256"],
    }

    # The stored payload excludes 'outcome' (schema S5). Reconstruct predicted
    # from the effective final_action in policy_check.
    predicted = _predicted_label(payload["policy_check"]["final_action"])

    outcome_row = conn.execute(
        "SELECT actual, brier_error, attributed_node, attribution_reason FROM outcomes WHERE trace_id = ?",
        (trace_id,),
    ).fetchone()
    from app.domain.outcome_ledger import outcome_event_for_trace

    outcome_event, outcome_chain = outcome_event_for_trace(conn, trace_id, key)
    signed_event_exists = conn.execute(
        "SELECT 1 FROM outcome_events WHERE trace_id = ?", (trace_id,)
    ).fetchone() is not None
    if outcome_event is not None:
        outcome = outcome_event
        integrity_status = "verified" if outcome_chain.verified else "invalid"
        outcome_integrity = {
            "verified": outcome_chain.verified,
            "status": integrity_status,
            "reason": outcome_chain.reason,
            "actor_authenticated": bool(outcome.get("actor_authenticated", False)),
            "actor_assertion": outcome.get("actor_assertion"),
        }
    else:
        outcome = None
        if signed_event_exists:
            integrity_status = "invalid"
            integrity_reason = outcome_chain.reason
        elif outcome_row is not None:
            integrity_status = "legacy_unverified"
            integrity_reason = "no_signed_event"
        else:
            integrity_status = "not_recorded"
            integrity_reason = None
        outcome_integrity = {
            "verified": False if signed_event_exists or outcome_row is not None else None,
            "status": integrity_status,
            "reason": integrity_reason,
            "actor_authenticated": False,
        }
    payload["outcome"] = {
        "predicted": predicted,
        "actual": (
            outcome.get("actual") if outcome is not None
            else outcome_row["actual"] if outcome_row else None
        ),
        "brier_error": (
            outcome.get("brier_error") if outcome is not None
            else outcome_row["brier_error"] if outcome_row else None
        ),
        "attributed_node": (
            outcome.get("attributed_node") if outcome is not None
            else outcome_row["attributed_node"] if outcome_row else None
        ),
        "attribution_reason": (
            outcome.get("attribution_reason") if outcome is not None
            else outcome_row["attribution_reason"] if outcome_row else None
        ),
        "recorded_at": outcome.get("recorded_at") if outcome is not None else None,
        "source": outcome.get("source") if outcome is not None else None,
        "integrity": outcome_integrity,
    }

    confidence = payload["confidence"]
    confidence["final"] = final_confidence(
        int(confidence["prior"]), int(confidence["posterior"])
    )
    return payload


def verify_chain(
    conn: sqlite3.Connection,
    trace_id: str | None = None,
    key: bytes | None = None,
) -> dict:
    """Walk the chain and compare the keyed anchor; never mutates state."""
    key = key or get_hmac_key()
    checked_at = datetime.now(IST).isoformat(timespec="seconds")

    rows = conn.execute(
        "SELECT trace_id, seq, payload_json, prev_hash, hmac_sha256 FROM traces "
        "WHERE trace_id != ? ORDER BY seq ASC",
        (ANCHOR_ID,),
    ).fetchall()
    anchor = conn.execute(
        "SELECT seq, hmac_sha256 FROM traces WHERE trace_id = ?", (ANCHOR_ID,)
    ).fetchone()

    if not rows:
        return {
            "trace_id": trace_id,
            "verified": False,
            "blocks_checked": 0,
            "broken_at": None,
            "reason": "empty_chain",
            "head_hash_match": False,
            "expected_head_hash": anchor["hmac_sha256"] if anchor else None,
            "actual_head_hash": None,
            "checked_at": checked_at,
        }

    previous = GENESIS
    walk_ok = True
    broken_at: int | None = None
    reason = "ok"
    checked = 0

    for row in rows:
        checked += 1
        if int(row["seq"]) != checked:
            walk_ok = False
            broken_at = checked
            reason = "seq_gap"
            break
        recomputed = sign_block(
            key, row["prev_hash"], row["payload_json"].encode("utf-8")
        )
        if recomputed != row["hmac_sha256"]:
            walk_ok = False
            broken_at = int(row["seq"])
            reason = "hash_mismatch"
            break
        if row["prev_hash"] != previous:
            walk_ok = False
            broken_at = int(row["seq"])
            reason = "prev_hash_mismatch"
            break
        previous = row["hmac_sha256"]

    last_hash = rows[-1]["hmac_sha256"]
    expected_head = anchor["hmac_sha256"] if anchor else None
    actual_head = anchor_value(key, last_hash)
    head_match = expected_head == actual_head

    if anchor is None:
        walk_ok = False
        reason = "anchor_missing"
    elif int(anchor["seq"]) != 0:
        walk_ok = False
        reason = "anchor_mismatch"
    elif walk_ok and not head_match:
        walk_ok = False
        reason = "head_truncated"
        broken_at = int(rows[-1]["seq"]) + 1

    return {
        "trace_id": trace_id,
        "verified": bool(walk_ok and head_match),
        "blocks_checked": checked,
        "broken_at": broken_at,
        "reason": reason,
        "head_hash_match": bool(head_match),
        "expected_head_hash": expected_head,
        "actual_head_hash": actual_head,
        "chain_blocks": [
            {
                "seq": int(row["seq"]),
                "trace_id": row["trace_id"],
                "prev_hash": row["prev_hash"][:10],
                "hmac": row["hmac_sha256"][:10],
                "broken": broken_at == int(row["seq"]),
            }
            for row in rows[-12:]
        ],
        "checked_at": checked_at,
    }
