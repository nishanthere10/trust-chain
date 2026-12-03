"""Passive generic traces, isolated from decision and agent-run chains."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import wraps
from typing import Any

from app.db import begin_immediate
from app.domain.trace import get_hmac_key, sign_block

SCHEMA_VERSION = "trustchain.debug.v1"
MAX_BATCH_EVENTS = 10
MAX_EVENT_BYTES = 4096
MAX_TRACE_EVENTS = 10_000
MAX_TRACE_PAGE = 100
_SECRET_KEY = re.compile(
    r"(?:^|[^a-z0-9])(?:authorization|api[_-]?key|apikey|access[_-]?token|"
    r"refresh[_-]?token|token|password|secret|client[_-]?secret|clientsecret|"
    r"cookie|set[_-]?cookie|session(?:[_-]?(?:id|key|token))?|csrf|xsrf)(?=$|[^a-z0-9])",
    re.IGNORECASE,
)
_BEARER = re.compile(r"(?i)\bBearer\s+[^\s,;]+")
_API_KEY = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,})\b")


class DebugTraceError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


class TraceNotFound(DebugTraceError):
    def __init__(self, trace_id: str):
        super().__init__("TRACE_NOT_FOUND", f"No debug trace with id {trace_id}")


class TraceConflict(DebugTraceError):
    def __init__(self, code: str, detail: str):
        super().__init__(code, detail)


class TraceLimitExceeded(DebugTraceError):
    def __init__(self, code: str, detail: str):
        super().__init__(code, detail)


class TraceValidationError(DebugTraceError):
    def __init__(self, detail: str):
        super().__init__("VALIDATION_ERROR", detail)


def canonical_debug(value: Any) -> bytes:
    try:
        text = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise TraceValidationError("Trace fields must contain finite JSON values") from exc
    return text.encode("utf-8")


def _tagged_hmac(key: bytes, tag: bytes, payload: bytes) -> str:
    return hmac.new(key, tag + b"\n" + payload, hashlib.sha256).hexdigest()


def _manifest_hmac(key: bytes, payload: bytes) -> str:
    return _tagged_hmac(key, b"TRUSTCHAIN_DEBUG_MANIFEST_V1", payload)


def _state_hmac(key: bytes, manifest_hmac: str, payload: bytes) -> str:
    return hmac.new(
        key,
        b"TRUSTCHAIN_DEBUG_STATE_V1\n"
        + manifest_hmac.encode("ascii")
        + b"\n"
        + payload,
        hashlib.sha256,
    ).hexdigest()


def _head_hmac(key: bytes, head_hash: str, state_hmac: str) -> str:
    return hmac.new(
        key,
        b"TRUSTCHAIN_DEBUG_HEAD_V1:"
        + head_hash.encode("ascii")
        + b":"
        + state_hmac.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _require_timestamp(value: str, field: str) -> None:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise TraceValidationError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.utcoffset() is None:
        raise TraceValidationError(f"{field} must include a timezone")


def _redact(value: Any, key_name: str = "") -> Any:
    if _SECRET_KEY.search(key_name):
        return "[REDACTED:SECRET]"
    if isinstance(value, dict):
        return {str(key): _redact(item, str(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, str):
        return _API_KEY.sub("[REDACTED:SECRET]", _BEARER.sub("Bearer [REDACTED:SECRET]", value))
    return value


def _state_for(status: str, completed_at: str | None = None) -> dict[str, Any]:
    return {"capture_status": status, "completed_at": completed_at}


def create_trace(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    idempotency_key: str,
) -> tuple[dict[str, Any], bool]:
    key = get_hmac_key()
    content_mode = payload.get("content_mode", "metadata_only")
    if content_mode not in ("metadata_only", "opt_in"):
        raise TraceValidationError("content_mode must be metadata_only or opt_in")
    metadata = payload.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise TraceValidationError("metadata must be a JSON object")
    started_at = payload["started_at"]
    _require_timestamp(started_at, "started_at")
    base_manifest = {
        "schema_version": SCHEMA_VERSION,
        "project_id": payload["project_id"],
        "app_name": payload["app_name"],
        "started_at": started_at,
        "content_mode": content_mode,
        "metadata": _redact(metadata),
    }
    manifest_request = canonical_debug(base_manifest)
    trace_id = "dt_" + secrets.token_hex(16)
    manifest = {"trace_id": trace_id, **base_manifest}
    manifest_json = canonical_debug(manifest)
    manifest_signature = _manifest_hmac(key, manifest_json)
    state = _state_for("recording")
    state_json = canonical_debug(state)
    state_signature = _state_hmac(key, manifest_signature, state_json)
    head_signature = _head_hmac(key, manifest_signature, state_signature)
    created_at = _now()

    begin_immediate(conn)
    try:
        existing = conn.execute(
            "SELECT trace_id, manifest_json FROM debug_traces WHERE project_id = ? AND idempotency_key = ?",
            (base_manifest["project_id"], idempotency_key),
        ).fetchone()
        if existing is not None:
            old_manifest = json.loads(existing["manifest_json"])
            old_manifest.pop("trace_id", None)
            if not hmac.compare_digest(canonical_debug(old_manifest), manifest_request):
                raise TraceConflict(
                    "IDEMPOTENCY_KEY_CONFLICT",
                    "Idempotency-Key was already used with a different trace manifest",
                )
            conn.commit()
            return {"trace_id": existing["trace_id"], "schema_version": SCHEMA_VERSION}, False

        conn.execute(
            """INSERT INTO debug_traces
               (trace_id, project_id, idempotency_key, manifest_json, manifest_hmac,
                state_json, state_hmac, event_count, head_hash, head_hmac, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)""",
            (
                trace_id,
                base_manifest["project_id"],
                idempotency_key,
                manifest_json.decode("utf-8"),
                manifest_signature,
                state_json.decode("utf-8"),
                state_signature,
                manifest_signature,
                head_signature,
                created_at,
                created_at,
            ),
        )
        conn.commit()
        return {"trace_id": trace_id, "schema_version": SCHEMA_VERSION}, True
    except Exception:
        conn.rollback()
        raise


def _transition_state(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    key: bytes,
    status: str,
) -> None:
    manifest_signature = row["manifest_hmac"]
    updated_at = _now()
    state = _state_for(status, updated_at)
    state_json = canonical_debug(state)
    state_signature = _state_hmac(key, manifest_signature, state_json)
    anchor = _head_hmac(key, row["head_hash"], state_signature)
    conn.execute(
        "UPDATE debug_traces SET state_json = ?, state_hmac = ?, head_hmac = ?, updated_at = ? WHERE trace_id = ?",
        (state_json.decode("utf-8"), state_signature, anchor, updated_at, row["trace_id"]),
    )


def complete_trace(conn: sqlite3.Connection, trace_id: str, status: str) -> dict[str, Any]:
    if status not in ("complete", "partial", "failed"):
        raise TraceValidationError("capture_status must be complete, partial, or failed")
    key = get_hmac_key()
    begin_immediate(conn)
    try:
        row = conn.execute("SELECT * FROM debug_traces WHERE trace_id = ?", (trace_id,)).fetchone()
        if row is None:
            raise TraceNotFound(trace_id)
        current = json.loads(row["state_json"])["capture_status"]
        if current == status:
            conn.commit()
            return {"trace_id": trace_id, "capture_status": current}
        if current != "recording":
            raise TraceConflict("TRACE_CLOSED", "Capture state is already final")
        _transition_state(conn, row, key, status)
        conn.commit()
        return {"trace_id": trace_id, "capture_status": status}
    except Exception:
        conn.rollback()
        raise


def _mark_partial_in_transaction(conn: sqlite3.Connection, row: sqlite3.Row, key: bytes) -> None:
    if json.loads(row["state_json"])["capture_status"] == "recording":
        _transition_state(conn, row, key, "partial")


def mark_trace_partial(conn: sqlite3.Connection, trace_id: str) -> None:
    key = get_hmac_key()
    begin_immediate(conn)
    try:
        row = conn.execute("SELECT * FROM debug_traces WHERE trace_id = ?", (trace_id,)).fetchone()
        if row is not None:
            _mark_partial_in_transaction(conn, row, key)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def append_events(
    conn: sqlite3.Connection,
    trace_id: str,
    incoming: list[dict[str, Any]],
) -> dict[str, Any]:
    if not incoming or len(incoming) > MAX_BATCH_EVENTS:
        raise TraceValidationError(f"events must contain 1 to {MAX_BATCH_EVENTS} items")
    event_ids = [event["event_id"] for event in incoming]
    if len(set(event_ids)) != len(event_ids):
        raise TraceValidationError("event_id values must be unique within a batch")
    key = get_hmac_key()
    begin_immediate(conn)
    try:
        trace = conn.execute("SELECT * FROM debug_traces WHERE trace_id = ?", (trace_id,)).fetchone()
        if trace is None:
            raise TraceNotFound(trace_id)
        state = json.loads(trace["state_json"])
        manifest = json.loads(trace["manifest_json"])
        content_mode = manifest["content_mode"]
        normalized = []
        for raw_event in incoming:
            event = dict(raw_event)
            if content_mode != "opt_in":
                event.pop("input", None)
                event.pop("output", None)
            event = _redact(event)
            for field in ("started_at", "ended_at"):
                if event.get(field) is not None:
                    _require_timestamp(event[field], field)
            event_bytes = canonical_debug(event)
            if len(event_bytes) > MAX_EVENT_BYTES:
                _mark_partial_in_transaction(conn, trace, key)
                conn.commit()
                raise TraceLimitExceeded("EVENT_TOO_LARGE", "Canonical event exceeds 4 KiB; capture marked partial")
            normalized.append(event)

        existing_rows = conn.execute(
            f"SELECT event_id, payload_json FROM debug_events WHERE trace_id = ? AND event_id IN ({','.join('?' for _ in event_ids)})",
            (trace_id, *event_ids),
        ).fetchall()
        existing = {row["event_id"]: json.loads(row["payload_json"])["event"] for row in existing_rows}
        if existing:
            if len(existing) == len(normalized) and all(
                canonical_debug(existing[event["event_id"]]) == canonical_debug(event)
                for event in normalized
            ):
                conn.commit()
                return {"trace_id": trace_id, "appended": 0, "idempotent": True, "event_count": int(trace["event_count"])}
            raise TraceConflict("EVENT_ID_CONFLICT", "Event IDs conflict with previously stored events")

        if state["capture_status"] != "recording":
            raise TraceConflict("TRACE_CLOSED", "Cannot append events after capture is closed")
        if int(trace["event_count"]) + len(normalized) > MAX_TRACE_EVENTS:
            _mark_partial_in_transaction(conn, trace, key)
            conn.commit()
            raise TraceLimitExceeded("TRACE_EVENT_LIMIT", "Trace event limit exceeded; capture marked partial")

        known_parents = {
            row["event_id"]
            for row in conn.execute("SELECT event_id FROM debug_events WHERE trace_id = ?", (trace_id,))
        }
        next_seq = int(trace["event_count"])
        head_hash = trace["head_hash"]
        created_at = _now()
        prepared = []
        for event in normalized:
            parent_id = event.get("parent_event_id")
            if parent_id is not None and parent_id not in known_parents:
                raise TraceValidationError("parent_event_id must refer to an earlier event in this trace")
            next_seq += 1
            envelope = {
                "schema_version": SCHEMA_VERSION,
                "trace_id": trace_id,
                "seq": next_seq,
                "event": event,
            }
            payload_bytes = canonical_debug(envelope)
            if len(payload_bytes) > MAX_EVENT_BYTES:
                _mark_partial_in_transaction(conn, trace, key)
                conn.commit()
                raise TraceLimitExceeded("EVENT_TOO_LARGE", "Canonical event envelope exceeds 4 KiB; capture marked partial")
            signature = sign_block(key, head_hash, payload_bytes)
            prepared.append((event, parent_id, next_seq, payload_bytes, head_hash, signature))
            head_hash = signature
            known_parents.add(event["event_id"])

        for event, parent_id, seq, payload_bytes, prev_hash, signature in prepared:
            conn.execute(
                """INSERT INTO debug_events
                   (trace_id, event_id, seq, parent_event_id, payload_json, prev_hash, hmac_sha256, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (trace_id, event["event_id"], seq, parent_id, payload_bytes.decode("utf-8"), prev_hash, signature, created_at),
            )

        state_signature = trace["state_hmac"]
        anchor = _head_hmac(key, head_hash, state_signature)
        conn.execute(
            "UPDATE debug_traces SET event_count = ?, head_hash = ?, head_hmac = ?, updated_at = ? WHERE trace_id = ?",
            (next_seq, head_hash, anchor, created_at, trace_id),
        )
        conn.commit()
        return {"trace_id": trace_id, "appended": len(normalized), "idempotent": False, "event_count": next_seq}
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise


def _cursor_encode(created_at: str, trace_id: str) -> str:
    raw = canonical_debug({"created_at": created_at, "trace_id": trace_id})
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _cursor_decode(cursor: str | None) -> tuple[str, str] | None:
    if cursor is None:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        parsed = json.loads(raw)
        created_at, trace_id = parsed["created_at"], parsed["trace_id"]
        if not isinstance(created_at, str) or not isinstance(trace_id, str):
            raise TypeError
        return created_at, trace_id
    except (ValueError, KeyError, TypeError, binascii.Error, json.JSONDecodeError) as exc:
        raise TraceValidationError("Invalid trace page cursor") from exc


@contextmanager
def _read_snapshot(conn: sqlite3.Connection):
    started = not conn.in_transaction
    if started:
        conn.execute("BEGIN")
    try:
        yield
    except Exception:
        if started:
            conn.rollback()
        raise
    else:
        if started:
            conn.commit()


def _snapshot_read(function):
    @wraps(function)
    def wrapped(conn, *args, **kwargs):
        with _read_snapshot(conn):
            return function(conn, *args, **kwargs)

    return wrapped


def list_traces(
    conn: sqlite3.Connection,
    project_id: str | None,
    limit: int,
    cursor: str | None,
) -> dict[str, Any]:
    if not 1 <= limit <= MAX_TRACE_PAGE:
        raise TraceValidationError(f"limit must be between 1 and {MAX_TRACE_PAGE}")
    cursor_values = _cursor_decode(cursor)
    clauses, params = [], []
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    if cursor_values:
        clauses.append("(created_at < ? OR (created_at = ? AND trace_id < ?))")
        params.extend((cursor_values[0], cursor_values[0], cursor_values[1]))
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = conn.execute(
        f"SELECT trace_id, project_id, manifest_json, state_json, event_count, created_at FROM debug_traces{where} ORDER BY created_at DESC, trace_id DESC LIMIT ?",
        (*params, limit + 1),
    ).fetchall()
    has_more = len(rows) > limit
    page = rows[:limit]
    items = [
        {
            "trace_id": row["trace_id"],
            "project_id": row["project_id"],
            "manifest": json.loads(row["manifest_json"]),
            "state": json.loads(row["state_json"]),
            "event_count": int(row["event_count"]),
            "created_at": row["created_at"],
        }
        for row in page
    ]
    next_cursor = _cursor_encode(page[-1]["created_at"], page[-1]["trace_id"]) if has_more and page else None
    return {"traces": items, "count": len(items), "next_cursor": next_cursor}


@_snapshot_read
def get_trace_page(
    conn: sqlite3.Connection,
    trace_id: str,
    after_seq: int,
    limit: int,
) -> dict[str, Any]:
    if after_seq < 0 or not 1 <= limit <= MAX_TRACE_PAGE:
        raise TraceValidationError("after_seq must be non-negative and limit must be between 1 and 100")
    trace = conn.execute("SELECT * FROM debug_traces WHERE trace_id = ?", (trace_id,)).fetchone()
    if trace is None:
        raise TraceNotFound(trace_id)
    rows = conn.execute(
        "SELECT seq, event_id, parent_event_id, payload_json, prev_hash, hmac_sha256 FROM debug_events WHERE trace_id = ? AND seq > ? ORDER BY seq LIMIT ?",
        (trace_id, after_seq, limit + 1),
    ).fetchall()
    has_more = len(rows) > limit
    page = rows[:limit]
    next_after_seq = int(page[-1]["seq"]) if has_more and page else None
    return {
        "schema_version": SCHEMA_VERSION,
        "trace_id": trace_id,
        "manifest": json.loads(trace["manifest_json"]),
        "state": json.loads(trace["state_json"]),
        "event_count": int(trace["event_count"]),
        "events": [
            {
                "seq": int(row["seq"]),
                "event_id": row["event_id"],
                "parent_event_id": row["parent_event_id"],
                "event": json.loads(row["payload_json"])["event"],
                "prev_hash": row["prev_hash"],
                "hmac_sha256": row["hmac_sha256"],
            }
            for row in page
        ],
        "next_after_seq": next_after_seq,
    }


def _verification_failure(trace_id: str, reason: str, checked: int = 0) -> dict[str, Any]:
    return {
        "trace_id": trace_id,
        "integrity_verified": False,
        "complete": False,
        "capture_status": "unverified",
        "events_checked": checked,
        "reason": reason,
    }


def _safe_compare(left: Any, right: Any) -> bool:
    if not isinstance(left, str) or not isinstance(right, str):
        return False
    try:
        return hmac.compare_digest(left, right)
    except (TypeError, ValueError):
        return False


@_snapshot_read
def verify_trace(conn: sqlite3.Connection, trace_id: str) -> dict[str, Any]:
    key = get_hmac_key()
    trace = conn.execute("SELECT * FROM debug_traces WHERE trace_id = ?", (trace_id,)).fetchone()
    if trace is None:
        raise TraceNotFound(trace_id)
    try:
        manifest_bytes = trace["manifest_json"].encode("utf-8")
        state_bytes = trace["state_json"].encode("utf-8")
        manifest = json.loads(manifest_bytes)
        state = json.loads(state_bytes)
    except (AttributeError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
        return _verification_failure(trace_id, "invalid_manifest_or_state")
    if not isinstance(manifest, dict) or not isinstance(state, dict):
        return _verification_failure(trace_id, "invalid_manifest_or_state")
    if not isinstance(trace["manifest_hmac"], str) or not isinstance(trace["state_hmac"], str):
        return _verification_failure(trace_id, "invalid_signature_format")

    try:
        checks = [
            _safe_compare(_manifest_hmac(key, manifest_bytes), trace["manifest_hmac"]),
            _safe_compare(
                _state_hmac(key, trace["manifest_hmac"], state_bytes),
                trace["state_hmac"],
            ),
            manifest.get("schema_version") == SCHEMA_VERSION
            and manifest.get("trace_id") == trace_id
            and manifest.get("project_id") == trace["project_id"],
        ]
    except (UnicodeError, TypeError, ValueError):
        return _verification_failure(trace_id, "invalid_signature_format")

    rows = conn.execute(
        "SELECT seq, event_id, parent_event_id, payload_json, prev_hash, hmac_sha256 FROM debug_events WHERE trace_id = ? ORDER BY seq",
        (trace_id,),
    ).fetchall()
    known: dict[str, int] = {}
    previous = trace["manifest_hmac"]
    reason = "ok"
    checked = 0
    for expected_seq, row in enumerate(rows, start=1):
        checked += 1
        try:
            payload_json = row["payload_json"]
            envelope = json.loads(payload_json)
            event = envelope.get("event") if isinstance(envelope, dict) else None
            seq = int(row["seq"])
            if not isinstance(payload_json, str) or not isinstance(event, dict):
                raise ValueError("invalid event shape")
            event_id = row["event_id"]
            parent_id = row["parent_event_id"]
            checks.extend(
                (
                    seq == expected_seq,
                    envelope.get("schema_version") == SCHEMA_VERSION,
                    envelope.get("trace_id") == trace_id,
                    envelope.get("seq") == expected_seq,
                    event.get("event_id") == event_id,
                    event.get("parent_event_id") == parent_id,
                    row["prev_hash"] == previous,
                    _safe_compare(
                        sign_block(key, row["prev_hash"], payload_json.encode("utf-8")),
                        row["hmac_sha256"],
                    ),
                )
            )
        except (AttributeError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
            checks.append(False)
            reason = "invalid_event_record"
            break
        if parent_id is not None:
            checks.append(parent_id in known and known[parent_id] < expected_seq)
        if isinstance(event_id, str):
            known[event_id] = expected_seq
        previous = row["hmac_sha256"]
        if not all(checks):
            reason = "chain_or_parent_mismatch"
            break

    try:
        event_count = int(trace["event_count"])
        expected_head = previous if rows else trace["manifest_hmac"]
        checks.extend(
            (
                len(rows) == event_count,
                _safe_compare(trace["head_hash"], expected_head),
                _safe_compare(
                    _head_hmac(key, expected_head, trace["state_hmac"]),
                    trace["head_hmac"],
                ),
            )
        )
    except (AttributeError, UnicodeError, ValueError, TypeError):
        return _verification_failure(trace_id, "invalid_head_anchor", checked)

    verified = all(checks)
    capture_status = state.get("capture_status")
    if verified and capture_status not in ("recording", "complete", "partial", "failed"):
        verified = False
        reason = "invalid_capture_state"
    if verified and capture_status in ("partial", "failed"):
        reason = "capture_partial" if capture_status == "partial" else "capture_failed"
    if not verified and reason == "ok":
        reason = "signature_or_anchor_mismatch"
    return {
        "trace_id": trace_id,
        "integrity_verified": verified,
        "complete": verified and capture_status == "complete",
        "capture_status": capture_status if verified else "unverified",
        "events_checked": checked,
        "event_count": event_count,
        "reason": reason,
    }


def delete_trace(conn: sqlite3.Connection, trace_id: str) -> bool:
    begin_immediate(conn)
    try:
        cursor = conn.execute("DELETE FROM debug_traces WHERE trace_id = ?", (trace_id,))
        conn.commit()
        return cursor.rowcount > 0
    except Exception:
        conn.rollback()
        raise
