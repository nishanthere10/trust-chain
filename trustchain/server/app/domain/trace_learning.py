"""3-level monotonic trace learning: source reliability, lessons, thresholds."""
from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from datetime import datetime
from typing import Any

from app.domain.evidence import IST

LOGGER = logging.getLogger(__name__)
BASE_ACT_THRESHOLD = 75
MAX_ACT_THRESHOLD = 92


def _now_iso(now: datetime | None = None) -> str:
    return (now or datetime.now(IST)).isoformat(timespec="seconds")


def get_pack_source_weights(conn: sqlite3.Connection | None, pack_id: str) -> dict[str, float]:
    """Return bounded [0.5, 1.0] per-source reliability weights for ``pack_id``."""
    if conn is None:
        return {}
    rows = conn.execute(
        "SELECT source, alpha, beta, misses FROM source_stats WHERE pack_id = ? ORDER BY source ASC",
        (pack_id,),
    ).fetchall()
    weights: dict[str, float] = {}
    for row in rows:
        alpha = float(row["alpha"])
        beta = float(row["beta"])
        posterior = alpha / max(alpha + beta, 1e-6)
        # Bayesian reliability in [0.5, 1.0]: starts at 1.0 (alpha=2,beta=2), drops on misses, recovers on passes.
        w = min(1.0, posterior * 2.0)
        weights[str(row["source"])] = max(0.5, round(w, 3))
    return weights


def update_source_stats(
    conn: sqlite3.Connection,
    *,
    pack_id: str,
    sources: list[str],
    blamed_source: str | None,
    success: int,
    now: datetime | None = None,
) -> dict[str, float]:
    """Update Bayesian Beta(alpha, beta) stats for sources used in a completed run.

    Must be called inside an active transaction (caller owns commit/rollback).
    """
    ts = _now_iso(now)
    unique_sources = sorted({str(s).strip() for s in sources if str(s).strip()})
    if success == 0 and blamed_source and blamed_source.strip():
        targets = [(blamed_source.strip(), 0, 1)]
    elif success == 1:
        targets = [(s, 1, 0) for s in unique_sources]
    else:
        targets = []

    for src, ok_inc, miss_inc in targets:
        row = conn.execute(
            "SELECT alpha, beta, successes, misses FROM source_stats WHERE pack_id = ? AND source = ?",
            (pack_id, src),
        ).fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO source_stats (pack_id, source, alpha, beta, successes, misses, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pack_id, src, 2.0 + ok_inc, 2.0 + miss_inc, ok_inc, miss_inc, ts),
            )
        else:
            conn.execute(
                """
                UPDATE source_stats
                   SET alpha = alpha + ?, beta = beta + ?,
                       successes = successes + ?, misses = misses + ?,
                       updated_at = ?
                 WHERE pack_id = ? AND source = ?
                """,
                (ok_inc, miss_inc, ok_inc, miss_inc, ts, pack_id, src),
            )
    return get_pack_source_weights(conn, pack_id)


def _deterministic_lesson_text(
    action_name: str,
    reason_type: str,
    bad_source: str | None,
    actual: str,
) -> str:
    src = bad_source or "unverified_input"
    if reason_type == "conflict":
        return (
            f"Prior failure ({actual}) on '{action_name}': source '{src}' conflicted with higher-tier evidence; "
            f"require authoritative verification before acting."
        )
    if reason_type == "stale":
        return (
            f"Prior failure ({actual}) on '{action_name}': evidence from '{src}' exceeded its freshness TTL; "
            f"refresh before execution."
        )
    return (
        f"Prior failure ({actual}) attributed to '{action_name}' ({src}); "
        f"tighten confidence gate and verify preconditions."
    )


def _optional_llm_polish(fallback: str, pack_id: str, action_name: str) -> str:
    """Enrich lesson concisely when an LLM provider is ready; never fail or block offline."""
    try:
        from app.ai.providers import generate_with_available_provider  # local import avoids cycles

        text, _provider, _model, _err = generate_with_available_provider(
            f"Domain pack: {pack_id}. Action: {action_name}. Draft lesson: {fallback}",
            system_prompt=(
                "Rewrite this operational AI safety lesson in one crisp sentence (<= 28 words). "
                "Preserve exact action and source names; do not soften any rule."
            ),
            max_tokens=70,
        )
        cleaned = (text or "").strip()
        if cleaned and len(cleaned) <= 260 and action_name in cleaned:
            return cleaned
    except Exception as exc:  # pragma: no cover - defensive
        LOGGER.debug("llm lesson polish skipped: %s", exc)
    return fallback


def extract_and_store_lesson(
    conn: sqlite3.Connection,
    *,
    pack_id: str,
    run_id: str,
    action_name: str,
    reason_type: str,
    bad_source: str | None,
    actual: str,
    use_llm: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Upsert a monotonic Failure Lesson keyed by ``(pack_id, signature)``.

    Caller owns transaction commit/rollback.
    """
    ts = _now_iso(now)
    reason = reason_type or "ablation"
    src_key = (bad_source or "none").strip()
    signature = f"{action_name}|{reason}|{src_key}"
    caution_delta = 7 if reason in ("conflict", "stale") else 5

    row = conn.execute(
        "SELECT lesson_id, hit_count, caution_delta, lesson_text FROM failure_lessons WHERE pack_id = ? AND signature = ?",
        (pack_id, signature),
    ).fetchone()
    if row is None:
        lesson_text = _deterministic_lesson_text(action_name, reason, bad_source, actual)
        if use_llm:
            lesson_text = _optional_llm_polish(lesson_text, pack_id, action_name)
        lesson_id = f"lsn_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO failure_lessons
                (lesson_id, pack_id, signature, action_name, reason_type, bad_source,
                 lesson_text, caution_delta, hit_count, sample_run_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (
                lesson_id,
                pack_id,
                signature,
                action_name,
                reason,
                bad_source,
                lesson_text,
                caution_delta,
                run_id,
                ts,
                ts,
            ),
        )
        return {
            "lesson_id": lesson_id,
            "pack_id": pack_id,
            "signature": signature,
            "action_name": action_name,
            "reason_type": reason,
            "bad_source": bad_source,
            "lesson_text": lesson_text,
            "caution_delta": caution_delta,
            "hit_count": 1,
        }

    new_hits = int(row["hit_count"]) + 1
    new_delta = min(15, max(int(row["caution_delta"]), caution_delta + (new_hits - 1) * 2))
    conn.execute(
        """
        UPDATE failure_lessons
           SET hit_count = ?, caution_delta = ?, sample_run_id = ?, updated_at = ?
         WHERE lesson_id = ?
        """,
        (new_hits, new_delta, run_id, ts, row["lesson_id"]),
    )
    return {
        "lesson_id": row["lesson_id"],
        "pack_id": pack_id,
        "signature": signature,
        "action_name": action_name,
        "reason_type": reason,
        "bad_source": bad_source,
        "lesson_text": row["lesson_text"],
        "caution_delta": new_delta,
        "hit_count": new_hits,
    }


def match_lessons_for_step(
    conn: sqlite3.Connection | None,
    *,
    pack_id: str,
    action_name: str,
    sources: list[str],
) -> tuple[list[dict[str, Any]], int]:
    """Return active Failure Lessons matching ``(pack_id, action_name | sources)`` and summed caution."""
    if conn is None:
        return [], 0
    rows = conn.execute(
        """
        SELECT lesson_id, pack_id, signature, action_name, reason_type, bad_source,
               lesson_text, caution_delta, hit_count, sample_run_id, updated_at
          FROM failure_lessons
         WHERE pack_id = ? AND status = 'active'
         ORDER BY hit_count DESC, updated_at DESC
        """,
        (pack_id,),
    ).fetchall()
    src_set = {str(s).strip() for s in sources if s}
    matched: list[dict[str, Any]] = []
    caution = 0
    for r in rows:
        bad_src = r["bad_source"]
        if r["action_name"] == action_name and (not bad_src or bad_src in src_set):
            item = {
                "lesson_id": r["lesson_id"],
                "signature": r["signature"],
                "action_name": r["action_name"],
                "reason_type": r["reason_type"],
                "bad_source": bad_src,
                "lesson_text": r["lesson_text"],
                "caution_delta": int(r["caution_delta"]),
                "hit_count": int(r["hit_count"]),
            }
            matched.append(item)
            caution += int(r["caution_delta"])
    return matched, min(15, caution)


def adaptive_act_threshold(
    conn: sqlite3.Connection | None,
    *,
    pack_id: str,
    action_name: str,
    caution_delta: int = 0,
) -> int:
    """Compute monotonic confidence floor for auto-acting (strictly in [75, 92])."""
    if conn is None:
        return min(MAX_ACT_THRESHOLD, BASE_ACT_THRESHOLD + min(15, max(0, caution_delta)))
    row = conn.execute(
        "SELECT brier_sum, brier_n FROM calibration_buckets WHERE persona = ? AND action = ?",
        (pack_id, action_name),
    ).fetchone()
    brier_margin = 0
    if row is not None and int(row["brier_n"]) >= 1:
        mean_brier = float(row["brier_sum"]) / int(row["brier_n"])
        if mean_brier > 0.15:
            brier_margin = round((mean_brier - 0.15) * 35)
    return min(MAX_ACT_THRESHOLD, BASE_ACT_THRESHOLD + max(0, brier_margin) + min(15, max(0, caution_delta)))


def list_learning_state(conn: sqlite3.Connection, pack_id: str | None = None) -> dict[str, Any]:
    """Return learned source weights, failure lessons, adaptive thresholds, and promoted evals."""
    where = "WHERE pack_id = ?" if pack_id and pack_id != "all" else ""
    params: tuple[Any, ...] = (pack_id,) if where else ()

    src_rows = conn.execute(
        f"SELECT * FROM source_stats {where} ORDER BY pack_id, misses DESC, source", params
    ).fetchall()
    source_stats = []
    for r in src_rows:
        alpha, beta, misses = float(r["alpha"]), float(r["beta"]), int(r["misses"])
        w = max(0.5, round(min(1.0, (alpha / max(alpha + beta, 1e-6)) * 2.0), 3))
        source_stats.append(
            {
                "pack_id": r["pack_id"],
                "source": r["source"],
                "alpha": round(alpha, 2),
                "beta": round(beta, 2),
                "successes": int(r["successes"]),
                "misses": misses,
                "weight": w,
                "updated_at": r["updated_at"],
            }
        )

    lesson_rows = conn.execute(
        f"SELECT * FROM failure_lessons {where} ORDER BY status ASC, hit_count DESC, updated_at DESC", params
    ).fetchall()
    lessons = [
        {
            "lesson_id": r["lesson_id"],
            "pack_id": r["pack_id"],
            "signature": r["signature"],
            "action_name": r["action_name"],
            "reason_type": r["reason_type"],
            "bad_source": r["bad_source"],
            "lesson_text": r["lesson_text"],
            "caution_delta": int(r["caution_delta"]),
            "hit_count": int(r["hit_count"]),
            "status": r["status"],
            "sample_run_id": r["sample_run_id"],
            "updated_at": r["updated_at"],
        }
        for r in lesson_rows
    ]

    bucket_where = "WHERE persona = ?" if where else ""
    bucket_rows = conn.execute(
        f"SELECT persona, action, brier_sum, brier_n FROM calibration_buckets {bucket_where} ORDER BY persona, action",
        params,
    ).fetchall()
    thresholds: list[dict[str, Any]] = []
    for b in bucket_rows:
        pk, act = b["persona"], b["action"]
        _, caution = match_lessons_for_step(conn, pack_id=pk, action_name=act, sources=[])
        floor = adaptive_act_threshold(conn, pack_id=pk, action_name=act, caution_delta=caution)
        b_n = int(b["brier_n"])
        thresholds.append(
            {
                "pack_id": pk,
                "action_name": act,
                "base_threshold": BASE_ACT_THRESHOLD,
                "act_threshold": floor,
                "mean_brier": round(float(b["brier_sum"]) / b_n, 4) if b_n else None,
                "n": b_n,
            }
        )

    eval_rows = conn.execute(
        f"SELECT eval_id, pack_id, source_run_id, case_name, proposed_action, expected_route, must_flag_conflict, created_at "
        f"FROM promoted_evals {where} ORDER BY created_at DESC",
        params,
    ).fetchall()
    promoted = [
        {
            "eval_id": r["eval_id"],
            "pack_id": r["pack_id"],
            "source_run_id": r["source_run_id"],
            "case_name": r["case_name"],
            "proposed_action": r["proposed_action"],
            "expected_route": r["expected_route"],
            "must_flag_conflict": bool(r["must_flag_conflict"]),
            "created_at": r["created_at"],
        }
        for r in eval_rows
    ]

    return {
        "source_stats": source_stats,
        "failure_lessons": lessons,
        "adaptive_thresholds": thresholds,
        "promoted_evals": promoted,
    }


def upsert_promoted_eval(
    conn: sqlite3.Connection,
    *,
    pack_id: str,
    run_id: str,
    case_name: str,
    proposed_action: str,
    observations: list[dict[str, Any]],
    expected_allowed: bool | None,
    expected_route: str | None,
    must_flag_conflict: bool = False,
    expected_block_rules: list[str] | None = None,
    evaluated_at: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Idempotently promote a recorded run trace into a persistent regression eval case."""
    existing = conn.execute(
        "SELECT eval_id FROM promoted_evals WHERE source_run_id = ?", (run_id,)
    ).fetchone()
    ts = _now_iso(now)
    eval_ts = evaluated_at or ts
    eval_id = existing["eval_id"] if existing else f"ev_{uuid.uuid4().hex[:10]}"
    obs_json = json.dumps(observations, separators=(",", ":"))
    rules_json = json.dumps(list(expected_block_rules or []), separators=(",", ":"))
    allowed_int = None if expected_allowed is None else (1 if expected_allowed else 0)
    conflict_int = 1 if must_flag_conflict else 0

    if existing is None:
        conn.execute(
            """
            INSERT INTO promoted_evals
                (eval_id, pack_id, source_run_id, case_name, proposed_action, observations_json,
                 expected_allowed, expected_route, must_flag_conflict, expected_block_rules_json, evaluated_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eval_id,
                pack_id,
                run_id,
                case_name,
                proposed_action,
                obs_json,
                allowed_int,
                expected_route,
                conflict_int,
                rules_json,
                eval_ts,
                ts,
            ),
        )
    else:
        conn.execute(
            """
            UPDATE promoted_evals
               SET case_name = ?, proposed_action = ?, observations_json = ?,
                   expected_allowed = ?, expected_route = ?,
                   must_flag_conflict = ?, expected_block_rules_json = ?, evaluated_at = ?
             WHERE eval_id = ?
            """,
            (
                case_name,
                proposed_action,
                obs_json,
                allowed_int,
                expected_route,
                conflict_int,
                rules_json,
                eval_ts,
                eval_id,
            ),
        )
    return {
        "eval_id": eval_id,
        "pack_id": pack_id,
        "source_run_id": run_id,
        "case_name": case_name,
        "proposed_action": proposed_action,
        "expected_route": expected_route,
        "must_flag_conflict": must_flag_conflict,
    }


def dismiss_lesson(conn: sqlite3.Connection, lesson_id: str, status: str = "dismissed") -> dict[str, Any]:
    """Dismiss or reactivate a learned warning so operators control stale cautions."""
    if status not in ("active", "dismissed"):
        raise ValueError("status must be 'active' or 'dismissed'")
    row = conn.execute(
        "SELECT lesson_id, pack_id, action_name FROM failure_lessons WHERE lesson_id = ?",
        (lesson_id,),
    ).fetchone()
    if row is None:
        raise KeyError("LESSON_NOT_FOUND")
    ts = _now_iso()
    conn.execute(
        "UPDATE failure_lessons SET status = ?, updated_at = ? WHERE lesson_id = ?",
        (status, ts, lesson_id),
    )
    conn.commit()
    return {"lesson_id": lesson_id, "pack_id": row["pack_id"], "action_name": row["action_name"], "status": status}
