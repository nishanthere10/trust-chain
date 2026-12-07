"""Append-only HMAC chain for post-decision outcome events."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass


class OutcomeLedgerInvalid(RuntimeError):
    """The outcome chain cannot be trusted for calibration or decision input."""


@dataclass(frozen=True)
class OutcomeChainStatus:
    verified: bool
    reason: str
    events_checked: int
    broken_at: int | None = None


def _trace_primitives():
    # Lazy import avoids a module cycle: confidence -> outcome ledger -> trace
    # -> confidence.
    from app.domain.trace import GENESIS, anchor_value, get_hmac_key, sign_block

    return GENESIS, anchor_value, get_hmac_key, sign_block


def _rows(conn: sqlite3.Connection):
    events = conn.execute(
        "SELECT event_id, trace_id, seq, payload_json, prev_hash, hmac_sha256, recorded_at "
        "FROM outcome_events WHERE event_id != ? ORDER BY seq ASC",
        ("__outcome_head__",),
    ).fetchall()
    head = conn.execute(
        "SELECT event_id, trace_id, seq, payload_json, prev_hash, hmac_sha256 "
        "FROM outcome_events WHERE event_id = ?",
        ("__outcome_head__",),
    ).fetchone()
    return events, head


def verify_outcome_chain(
    conn: sqlite3.Connection, key: bytes | None = None
) -> OutcomeChainStatus:
    """Verify every stored event, sequence link, and keyed head anchor."""
    genesis, anchor_value, get_hmac_key, sign_block = _trace_primitives()
    key = key or get_hmac_key()
    events, head = _rows(conn)

    if not events:
        if head is None:
            return OutcomeChainStatus(True, "empty_chain", 0)
        valid_empty_head = (
            int(head["seq"]) == 0
            and head["trace_id"] is None
            and head["payload_json"] == "{}"
            and head["prev_hash"] == genesis
            and head["hmac_sha256"] == anchor_value(key, genesis)
        )
        return OutcomeChainStatus(
            valid_empty_head,
            "empty_chain" if valid_empty_head else "head_mismatch",
            0,
            None if valid_empty_head else 0,
        )

    previous = genesis
    for expected_seq, row in enumerate(events, start=1):
        seq = int(row["seq"])
        if seq != expected_seq:
            return OutcomeChainStatus(False, "seq_gap", expected_seq, seq)
        signature = sign_block(
            key, row["prev_hash"], row["payload_json"].encode("utf-8")
        )
        if signature != row["hmac_sha256"]:
            return OutcomeChainStatus(False, "hash_mismatch", expected_seq, seq)
        if row["prev_hash"] != previous:
            return OutcomeChainStatus(False, "prev_hash_mismatch", expected_seq, seq)
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            return OutcomeChainStatus(False, "payload_invalid", expected_seq, seq)
        if (
            row["event_id"] != f"out_{payload.get('trace_id', '')}"
            or row["trace_id"] != payload.get("trace_id")
            or row["recorded_at"] != payload.get("recorded_at")
        ):
            return OutcomeChainStatus(False, "row_binding_mismatch", expected_seq, seq)
        previous = row["hmac_sha256"]

    if head is None:
        return OutcomeChainStatus(False, "head_missing", len(events), len(events) + 1)
    if (
        int(head["seq"]) != 0
        or head["trace_id"] is not None
        or head["payload_json"] != "{}"
        or head["prev_hash"] != genesis
        or head["hmac_sha256"] != anchor_value(key, previous)
    ):
        return OutcomeChainStatus(False, "head_mismatch", len(events), len(events) + 1)

    from app.domain.trace import verify_chain

    decision_status = verify_chain(conn, key=key)
    if not decision_status["verified"]:
        return OutcomeChainStatus(
            False,
            f"decision_chain_{decision_status['reason']}",
            len(events),
            decision_status.get("broken_at"),
        )
    for index, row in enumerate(events, start=1):
        payload = json.loads(row["payload_json"])
        decision = conn.execute(
            "SELECT hmac_sha256 FROM traces WHERE trace_id = ?",
            (payload["trace_id"],),
        ).fetchone()
        if (
            decision is None
            or decision["hmac_sha256"] != payload.get("decision_hmac")
        ):
            return OutcomeChainStatus(False, "decision_binding_mismatch", index, int(row["seq"]))
    return OutcomeChainStatus(True, "ok", len(events))


def verified_outcome_payloads(
    conn: sqlite3.Connection, key: bytes | None = None
) -> tuple[OutcomeChainStatus, list[dict]]:
    status = verify_outcome_chain(conn, key)
    if not status.verified:
        return status, []
    events, _ = _rows(conn)
    payloads = [json.loads(row["payload_json"]) for row in events]
    return status, payloads


def append_outcome_event(
    conn: sqlite3.Connection,
    payload: dict,
    key: bytes,
    recorded_at: str,
) -> None:
    """Append a signed event and refresh its head inside the caller's transaction."""
    genesis, anchor_value, _, sign_block = _trace_primitives()
    status = verify_outcome_chain(conn, key)
    if not status.verified:
        raise OutcomeLedgerInvalid(status.reason)

    events, _ = _rows(conn)
    seq = len(events) + 1
    prev_hash = events[-1]["hmac_sha256"] if events else genesis
    event_id = f"out_{payload['trace_id']}"
    payload_bytes = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    signature = sign_block(key, prev_hash, payload_bytes)
    conn.execute(
        "INSERT INTO outcome_events "
        "(event_id, trace_id, seq, payload_json, prev_hash, hmac_sha256, recorded_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            event_id,
            payload["trace_id"],
            seq,
            payload_bytes.decode("utf-8"),
            prev_hash,
            signature,
            recorded_at,
        ),
    )
    conn.execute(
        "INSERT INTO outcome_events "
        "(event_id, trace_id, seq, payload_json, prev_hash, hmac_sha256, recorded_at) "
        "VALUES (?, NULL, 0, '{}', ?, ?, ?) "
        "ON CONFLICT(event_id) DO UPDATE SET "
        "payload_json = excluded.payload_json, prev_hash = excluded.prev_hash, "
        "hmac_sha256 = excluded.hmac_sha256, recorded_at = excluded.recorded_at",
        (
            "__outcome_head__",
            genesis,
            anchor_value(key, signature),
            recorded_at,
        ),
    )


def outcome_event_for_trace(
    conn: sqlite3.Connection, trace_id: str, key: bytes | None = None
) -> tuple[dict | None, OutcomeChainStatus]:
    """Return the stored event payload and global verification status."""
    _, _, get_hmac_key, _ = _trace_primitives()
    key = key or get_hmac_key()
    row = conn.execute(
        "SELECT payload_json FROM outcome_events WHERE trace_id = ?",
        (trace_id,),
    ).fetchone()
    status = verify_outcome_chain(conn, key)
    if row is None:
        return None, status
    try:
        payload = json.loads(row["payload_json"])
    except (TypeError, json.JSONDecodeError):
        payload = None
    return payload, status
