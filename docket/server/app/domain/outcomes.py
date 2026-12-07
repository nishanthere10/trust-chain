"""Post-decision outcomes: signed event append and verified calibration views."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from app.db import begin_immediate
from app.domain.attribution import attribute_miss
from app.domain.calibration_ml import detect_drift, fit_platt_calibrator
from app.domain.confidence import final_confidence
from app.domain.evidence import IST, parse_ist
from app.domain.outcome_ledger import (
    OutcomeLedgerInvalid,
    append_outcome_event,
    verified_outcome_payloads,
)
from app.domain.trace import _predicted_label, get_hmac_key, verify_chain

BIN_RANGES = (
    ("low", "[0,50)"),
    ("medium", "[50,75)"),
    ("high", "[75,100]"),
)


class NoPrediction(RuntimeError):
    """The trace was routed to a human, so there is no forecast to score."""


class AlreadyRecorded(RuntimeError):
    """An outcome already exists for this trace."""


class DecisionIntegrityInvalid(RuntimeError):
    """The decision trace is not valid enough to accept a scored outcome."""


def _now_iso(now: datetime | None = None) -> str:
    return (now or datetime.now(IST)).isoformat(timespec="seconds")



def record_outcome(
    conn: sqlite3.Connection,
    trace_id: str,
    actual: str,
    notes: str | None = None,
    now: datetime | None = None,
    *,
    key: bytes | None = None,
    actor_assertion: str | None = None,
    source: str = "api:/api/v1/outcomes",
) -> dict:
    """Score and append a separately signed event bound to its decision trace."""
    key = key or get_hmac_key()
    row = conn.execute(
        "SELECT case_id, payload_json, created_at, hmac_sha256 FROM traces "
        "WHERE trace_id = ? AND trace_id != '__head__'",
        (trace_id,),
    ).fetchone()
    if row is None:
        raise KeyError("TRACE_NOT_FOUND")
    decision_status = verify_chain(conn, trace_id=trace_id, key=key)
    if not decision_status["verified"]:
        raise DecisionIntegrityInvalid(decision_status["reason"])

    payload = json.loads(row["payload_json"])
    predicted = _predicted_label(payload["policy_check"]["final_action"])
    if predicted == "no_prediction":
        raise NoPrediction("trace has no prediction to score")

    if conn.execute(
        "SELECT 1 FROM outcomes WHERE trace_id = ?", (trace_id,)
    ).fetchone():
        raise AlreadyRecorded("outcome already recorded")

    persona_row = conn.execute(
        "SELECT persona FROM cases WHERE id = ?", (row["case_id"],)
    ).fetchone()
    persona = persona_row["persona"] if persona_row else "unknown"
    action = payload["policy_check"]["final_action"]

    prior = int(payload["confidence"]["prior"])
    posterior = int(payload["confidence"]["posterior"])
    final = final_confidence(prior, posterior)
    predicted_p = final / 100
    success = 1 if actual == "paid" else 0
    brier = (predicted_p - success) ** 2
    recorded_at = _now_iso(now)
    attr_node, attr_reason = attribute_miss(
        conn, row["case_id"], payload, success, parse_ist(row["created_at"])
    )

    try:
        begin_immediate(conn)
        decision_status = verify_chain(conn, trace_id=trace_id, key=key)
        if not decision_status["verified"]:
            raise DecisionIntegrityInvalid(decision_status["reason"])
        if conn.execute(
            "SELECT 1 FROM outcomes WHERE trace_id = ?", (trace_id,)
        ).fetchone():
            raise AlreadyRecorded("outcome already recorded")


        conn.execute(
            """
            INSERT INTO outcomes
                (trace_id, case_id, predicted_label, predicted_p, actual, success,
                 brier_error, attributed_node, attribution_reason, recorded_at, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trace_id,
                row["case_id"],
                predicted,
                predicted_p,
                actual,
                success,
                brier,
                attr_node,
                attr_reason,
                recorded_at,
                notes,
            ),
        )
        evidence_source_row = (
            conn.execute(
                "SELECT source FROM evidence_items WHERE id = ?", (attr_node,)
            ).fetchone()
            if attr_node
            else None
        )
        event = {
            "schema_version": "trustchain.outcome.v1",
            "trace_id": trace_id,
            "decision_hmac": row["hmac_sha256"],
            "persona": persona,
            "action": action,
            "confidence_band": payload.get("confidence", {}).get("band", "low"),
            "predicted_label": predicted,
            "predicted_p": predicted_p,
            "actual": actual,
            "success": success,
            "brier_error": brier,
            "attributed_node": attr_node,
            "attribution_reason": attr_reason,
            "attributed_source": evidence_source_row["source"] if evidence_source_row else None,
            "actor_assertion": actor_assertion,
            "actor_authenticated": False,
            "source": source,
            "recorded_at": recorded_at,
            "notes": notes,
        }
        append_outcome_event(conn, event, key, recorded_at)
        conn.commit()
    except (AlreadyRecorded, DecisionIntegrityInvalid, OutcomeLedgerInvalid):
        conn.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise AlreadyRecorded("outcome already recorded") from exc
    except Exception:
        conn.rollback()
        raise

    calibration = read_calibration(conn)
    updated = next(
        bucket
        for bucket in calibration["buckets"]
        if bucket["persona"] == persona and bucket["action"] == action
    )
    return {
        "trace_id": trace_id,
        "recorded": True,
        "integrity": {"verified": True, "status": "verified", "actor_authenticated": False},
        "actual": actual,
        "success": bool(success),
        "brier_error": round(brier, 4),
        "bucket": updated,
        "attribution": {"attributed_node": attr_node, "reason": attr_reason},
        "recorded_at": recorded_at,
    }


def read_calibration(
    conn: sqlite3.Connection, now: datetime | None = None
) -> dict:
    """Compute calibration only from a fully verified outcome event chain."""
    status, events = verified_outcome_payloads(conn)
    if not status.verified:
        raise OutcomeLedgerInvalid(status.reason)

    legacy_count = int(
        conn.execute(
            "SELECT COUNT(*) FROM outcomes o "
            "LEFT JOIN outcome_events e ON e.trace_id = o.trace_id "
            "WHERE e.trace_id IS NULL"
        ).fetchone()[0]
    )
    buckets: dict[str, list[dict]] = {name: [] for name, _ in BIN_RANGES}
    all_brier: list[float] = []
    grouped: dict[tuple[str, str], list[dict]] = {}
    source_misses: dict[str, int] = {}
    updated_at = None
    for event in events:
        band = event.get("confidence_band", "low")
        if band not in buckets:
            band = "low"
        success = int(event["success"])
        predicted_p = float(event["predicted_p"])
        brier = float(event["brier_error"])
        buckets[band].append(
            {"predicted_p": predicted_p, "success": success, "brier": brier}
        )
        all_brier.append(brier)
        grouped.setdefault((event["persona"], event["action"]), []).append(event)
        source = event.get("attributed_source")
        if not success and source:
            source_misses[source] = source_misses.get(source, 0) + 1
        updated_at = event["recorded_at"]

    table_bins = []
    for band, interval in BIN_RANGES:
        entries = buckets[band]
        n = len(entries)
        table_bins.append(
            {
                "band": band,
                "range": interval,
                "n": n,
                "mean_predicted": (
                    round(sum(e["predicted_p"] for e in entries) / n, 4)
                    if n
                    else None
                ),
                "observed_rate": (
                    round(sum(e["success"] for e in entries) / n, 4) if n else None
                ),
                "brier": (
                    round(sum(e["brier"] for e in entries) / n, 4) if n else None
                ),
            }
        )

    signed_buckets = []
    for (persona, action), entries in sorted(grouped.items()):
        successes = sum(int(entry["success"]) for entry in entries)
        failures = len(entries) - successes
        alpha = 2.0 + successes
        beta = 2.0 + failures
        signed_buckets.append(
            {
                "persona": persona,
                "action": action,
                "alpha": alpha,
                "beta": beta,
                "posterior": round(alpha / (alpha + beta), 4),
                "n": len(entries),
                "successes": successes,
                "failures": failures,
            }
        )

    predicted = [float(event["predicted_p"]) for event in events]
    observed = [int(event["success"]) for event in events]
    platt = fit_platt_calibrator(predicted, observed)
    drift = detect_drift(
        [
            {"predicted_p": float(event["predicted_p"]), "success": int(event["success"])}
            for event in events
        ]
    )

    return {
        "table": {
            "bins": table_bins,
            "brier_score": (
                round(sum(all_brier) / len(all_brier), 4) if all_brier else None
            ),
            "n": len(all_brier),
        },
        "buckets": signed_buckets,
        "ml_calibration": platt.to_dict(),
        "drift_guard": drift.to_dict(),
        "source_reliability": {
            source: max(0.5, round(1.0 - 0.1 * count, 2))
            for source, count in source_misses.items()
        },
        "integrity": {
            "verified": True,
            "signed_outcomes": status.events_checked,
            "legacy_unverified_outcomes": legacy_count,
            "reason": status.reason,
        },
        "updated_at": updated_at or _now_iso(now),
    }
