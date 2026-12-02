"""Post-decision outcomes: one-shot scoring, bucket updates, reliability table."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from app.db import begin_immediate
from app.domain.attribution import attribute_miss
from app.domain.confidence import final_confidence, source_reliability_weights
from app.domain.evidence import IST, parse_ist
from app.domain.trace import _predicted_label

BIN_RANGES = (
    ("low", "[0,50)"),
    ("medium", "[50,75)"),
    ("high", "[75,100]"),
)


class NoPrediction(RuntimeError):
    """The trace was routed to a human, so there is no forecast to score."""


class AlreadyRecorded(RuntimeError):
    """An outcome already exists for this trace."""


def _now_iso(now: datetime | None = None) -> str:
    return (now or datetime.now(IST)).isoformat(timespec="seconds")


def _bucket_dict(row) -> dict:
    alpha = float(row["alpha"])
    beta = float(row["beta"])
    return {
        "persona": row["persona"],
        "action": row["action"],
        "alpha": alpha,
        "beta": beta,
        "posterior": round(alpha / (alpha + beta), 4),
        "n": int(row["successes"]) + int(row["failures"]),
        "successes": int(row["successes"]),
        "failures": int(row["failures"]),
    }


def record_outcome(
    conn: sqlite3.Connection,
    trace_id: str,
    actual: str,
    notes: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Score one outcome, update its calibration bucket, and persist it once."""
    row = conn.execute(
        "SELECT case_id, payload_json, created_at FROM traces "
        "WHERE trace_id = ? AND trace_id != '__head__'",
        (trace_id,),
    ).fetchone()
    if row is None:
        raise KeyError("TRACE_NOT_FOUND")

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
        if conn.execute(
            "SELECT 1 FROM outcomes WHERE trace_id = ?", (trace_id,)
        ).fetchone():
            raise AlreadyRecorded("outcome already recorded")

        bucket = conn.execute(
            "SELECT * FROM calibration_buckets WHERE persona = ? AND action = ?",
            (persona, action),
        ).fetchone()
        if bucket is None:
            conn.execute(
                """
                INSERT INTO calibration_buckets
                    (persona, action, alpha, beta, successes, failures,
                     brier_sum, brier_n, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    persona,
                    action,
                    2.0 + success,
                    2.0 + (1 - success),
                    success,
                    1 - success,
                    brier,
                    recorded_at,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE calibration_buckets
                   SET alpha = alpha + ?, beta = beta + ?,
                       successes = successes + ?, failures = failures + ?,
                       brier_sum = brier_sum + ?, brier_n = brier_n + 1,
                       updated_at = ?
                 WHERE id = ?
                """,
                (
                    success,
                    1 - success,
                    success,
                    1 - success,
                    brier,
                    recorded_at,
                    bucket["id"],
                ),
            )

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
        conn.commit()
    except AlreadyRecorded:
        conn.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise AlreadyRecorded("outcome already recorded") from exc
    except Exception:
        conn.rollback()
        raise

    updated = conn.execute(
        "SELECT * FROM calibration_buckets WHERE persona = ? AND action = ?",
        (persona, action),
    ).fetchone()
    return {
        "trace_id": trace_id,
        "recorded": True,
        "actual": actual,
        "success": bool(success),
        "brier_error": round(brier, 4),
        "bucket": _bucket_dict(updated),
        "attribution": {"attributed_node": attr_node, "reason": attr_reason},
        "recorded_at": recorded_at,
    }


def read_calibration(
    conn: sqlite3.Connection, now: datetime | None = None
) -> dict:
    """3-bin reliability table plus every persona/action bucket."""
    rows = conn.execute(
        """
        SELECT o.predicted_p, o.success, o.brier_error, t.payload_json
          FROM outcomes o
          JOIN traces t ON t.trace_id = o.trace_id
        """
    ).fetchall()

    buckets: dict[str, list[dict]] = {name: [] for name, _ in BIN_RANGES}
    all_brier: list[float] = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        band = payload.get("confidence", {}).get("band", "low")
        if band not in buckets:
            band = "low"
        buckets[band].append(
            {
                "predicted_p": float(row["predicted_p"]),
                "success": int(row["success"]),
                "brier": float(row["brier_error"]),
            }
        )
        all_brier.append(float(row["brier_error"]))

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

    bucket_rows = conn.execute(
        "SELECT * FROM calibration_buckets ORDER BY persona, action"
    ).fetchall()

    return {
        "table": {
            "bins": table_bins,
            "brier_score": (
                round(sum(all_brier) / len(all_brier), 4) if all_brier else 0.0
            ),
            "n": len(all_brier),
        },
        "buckets": [_bucket_dict(row) for row in bucket_rows],
        "source_reliability": source_reliability_weights(conn),
        "updated_at": _now_iso(now),
    }
