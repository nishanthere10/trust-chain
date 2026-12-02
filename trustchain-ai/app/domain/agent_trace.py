"""Multi-step agentic run lifecycle, HMAC-chained steps, outcomes, and F8 blame."""
from __future__ import annotations

import hmac
import json
import sqlite3
import time
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any

from app.db import begin_immediate
from app.domain.confidence import final_confidence
from app.domain.evidence import IST, parse_ist
from app.domain.generic_eval import (
    GenericEvaluation,
    check_pack_citation_guards,
    evaluate_observations,
)
from app.domain.packs import get_pack
from app.domain.trace import (
    GENESIS,
    anchor_value,
    canonical,
    get_hmac_key,
    sign_block,
)

AGENT_ANCHOR_ID = "__agent_head__"
AGENT_SCHEMA_VERSION = "trustchain.agent.v2"


def _now_iso(now: datetime | None = None) -> str:
    return (now or datetime.now(IST)).isoformat(timespec="seconds")


def start_run(
    conn: sqlite3.Connection,
    *,
    goal: str,
    project_id: str = "default",
    pack_id: str = "generic_agent",
    model: str | None = None,
    provider: str | None = None,
    run_id: str | None = None,
    meta: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Create a new multi-step agent run bound to a DomainPack."""
    pack = get_pack(pack_id)  # validates pack exists
    rid = run_id or f"run_{(now or datetime.now(IST)):%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}"
    created_at = _now_iso(now)

    conn.execute(
        """
        INSERT INTO agent_runs (run_id, project_id, pack_id, goal, status, model, provider, created_at, meta_json)
        VALUES (?, ?, ?, ?, 'running', ?, ?, ?, ?)
        """,
        (
            rid,
            project_id,
            pack.pack_id,
            goal,
            model,
            provider,
            created_at,
            json.dumps(meta or {}),
        ),
    )
    conn.commit()
    return {
        "run_id": rid,
        "project_id": project_id,
        "pack_id": pack.pack_id,
        "goal": goal,
        "status": "running",
        "model": model,
        "provider": provider,
        "created_at": created_at,
    }


def _load_run_row(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM agent_runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        raise KeyError("RUN_NOT_FOUND")
    return row


def record_step_evidence(
    conn: sqlite3.Connection,
    run_id: str,
    observations: list[dict[str, Any]],
    *,
    step_id: str | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Persist typed observations onto a run (optionally scoped to a step)."""
    run = _load_run_row(conn, run_id)
    pack = get_pack(run["pack_id"])
    default_ts = now or datetime.now(IST)
    saved: list[dict[str, Any]] = []

    for raw in observations:
        source = str(raw.get("source", "agent_note")).strip()
        tier_raw = raw.get("trust_tier", raw.get("trustTier"))
        tier = int(tier_raw) if tier_raw is not None else (pack.tier_for(source, 3) or 3)
        if not (1 <= tier <= 4):
            raise ValueError(f"trust_tier must be 1..4, got {tier}")

        ts_raw = raw.get("ts")
        ts = parse_ist(ts_raw) if isinstance(ts_raw, str) and ts_raw.strip() else default_ts
        ts_iso = ts.isoformat(timespec="seconds")
        ttl_raw = raw.get("ttl_hours", raw.get("ttlHours"))
        ttl_val = float(ttl_raw) if ttl_raw is not None else None
        ev_id = str(raw.get("id") or f"ev_{uuid.uuid4().hex[:10]}")
        is_verified = 1 if bool(raw.get("is_verified", tier <= 2)) else 0
        meta = dict(raw.get("meta") or {})

        conn.execute(
            """
            INSERT INTO step_evidence
                (id, run_id, step_id, field, value_json, source, trust_tier, ts, ttl_hours, is_verified, meta_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ev_id,
                run_id,
                step_id,
                str(raw["field"]),
                json.dumps(raw.get("value")),
                source,
                tier,
                ts_iso,
                ttl_val,
                is_verified,
                json.dumps(meta),
            ),
        )
        saved.append(
            {
                "id": ev_id,
                "field": str(raw["field"]),
                "value": raw.get("value"),
                "source": source,
                "trust_tier": tier,
                "ts": ts_iso,
                "ttl_hours": ttl_val,
                "is_verified": bool(is_verified),
            }
        )
    conn.commit()
    return saved


def _load_run_observations(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM step_evidence WHERE run_id = ? ORDER BY ts ASC, id ASC",
        (run_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "field": r["field"],
            "value": json.loads(r["value_json"]),
            "source": r["source"],
            "trust_tier": int(r["trust_tier"]),
            "ts": r["ts"],
            "ttl_hours": r["ttl_hours"],
            "is_verified": bool(r["is_verified"]),
            "meta": json.loads(r["meta_json"] or "{}"),
        }
        for r in rows
    ]


def evaluate_step_action(
    conn: sqlite3.Connection,
    run_id: str,
    proposed_action: str,
    *,
    reasoning: str = "",
    draft_text: str = "",
    cited_rules: list[str] | None = None,
    extra_observations: list[dict[str, Any]] | None = None,
    index=None,
    context_time: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate conflicts, confidence, policy mask, and RAG grounding before acting."""
    run = _load_run_row(conn, run_id)
    now = context_time or datetime.now(IST)
    obs = _load_run_observations(conn, run_id)
    if extra_observations:
        obs = obs + list(extra_observations)

    ev: GenericEvaluation = evaluate_observations(
        run["pack_id"],
        proposed_action,
        obs,
        context_time=now,
        conn=conn,
    )

    retrieved_ids: list[str] = []
    retrieval_mode = "not_run"
    retrieval_scores: dict[str, float] = {}
    if index is not None and not ev.mask.blocked:
        query = f"{proposed_action.replace('_', ' ')} {reasoning}".strip()
        if query:
            ret = index.retrieve(query, pack_id=ev.pack.pack_id)
            retrieved_ids = list(ret.reranked_top)
            retrieval_mode = ret.mode
            retrieval_scores = dict(ret.scores)

    gate_passed, gate_result, refusal_ids = check_pack_citation_guards(
        ev.pack,
        f"{draft_text}\n{reasoning}".strip(),
        list(cited_rules or []),
        retrieved_ids,
        ev.observations,
    )

    allowed = ev.allowed and gate_passed
    final_action = ev.final_action if gate_passed else "human_review"
    verdict = (
        "BLOCK"
        if ev.mask.blocked or not gate_passed
        else "ESCALATE"
        if ev.confidence.route == "escalate_human"
        else "VERIFY"
        if ev.confidence.route == "verify_and_nudge"
        else "ALLOW"
    )
    return {
        "run_id": run_id,
        "pack_id": ev.pack.pack_id,
        "verdict": verdict,
        "allowed": allowed,
        "proposed_action": proposed_action,
        "final_action": final_action,
        "confidence": {
            "prior": ev.confidence.prior,
            "posterior": ev.confidence.posterior,
            "final": ev.confidence.final,
            "band": ev.confidence.band,
            "route": ev.confidence.route,
            "missing_fields": ev.confidence.missing_fields,
            "completeness": ev.completeness_score,
            "agreement": ev.agreement_score,
            "freshness": ev.freshness_score,
        },
        "conflicts": [asdict(c) for c in ev.conflicts],
        "policy_check": {
            "blocked": ev.mask.blocked,
            "rule_ids": ev.mask.rule_ids,
            "gate_passed": gate_passed,
            "gate_result": gate_result,
            "refusal_rule_ids": refusal_ids,
        },
        "retrieval": {
            "mode": retrieval_mode,
            "rule_ids": retrieved_ids,
            "scores": retrieval_scores,
        },
    }


def _agent_head_seq(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM agent_steps WHERE step_id != ?",
        (AGENT_ANCHOR_ID,),
    ).fetchone()
    return int(row["max_seq"])


def _agent_prev_hash(conn: sqlite3.Connection, seq: int) -> str:
    if seq <= 1:
        return GENESIS
    row = conn.execute(
        "SELECT hmac_sha256 FROM agent_steps WHERE seq = ?", (seq - 1,)
    ).fetchone()
    if row is None:
        raise RuntimeError(f"agent chain gap before seq {seq}")
    return row["hmac_sha256"]


def _upsert_agent_anchor(
    conn: sqlite3.Connection, key: bytes, head_hash: str, now: datetime
) -> None:
    conn.execute(
        """
        INSERT INTO agent_steps
            (step_id, run_id, seq, step_index, parent_step_id, step_type, action_name,
             schema_version, payload_json, prev_hash, hmac_sha256, created_at, e2e_ms)
        VALUES (?, NULL, 0, 0, NULL, 'anchor', '__anchor__', ?, '{}', ?, ?, ?, 0)
        ON CONFLICT(step_id) DO UPDATE SET
            payload_json = excluded.payload_json,
            prev_hash    = excluded.prev_hash,
            hmac_sha256  = excluded.hmac_sha256,
            created_at   = excluded.created_at
        """,
        (
            AGENT_ANCHOR_ID,
            AGENT_SCHEMA_VERSION,
            GENESIS,
            anchor_value(key, head_hash),
            _now_iso(now),
        ),
    )


def commit_agent_step(
    conn: sqlite3.Connection,
    *,
    run_id: str,
    step_type: str,
    action_name: str,
    input_data: Any = None,
    output_data: Any = None,
    reasoning: str = "",
    alternatives_considered: list[dict[str, Any]] | None = None,
    cited_rules: list[str] | None = None,
    telemetry: dict[str, Any] | None = None,
    parent_step_id: str | None = None,
    observations: list[dict[str, Any]] | None = None,
    index=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate, chain-sign, and persist one step of a multi-step agent run."""
    started = time.perf_counter()
    key = get_hmac_key()
    run = _load_run_row(conn, run_id)
    ts_now = now or datetime.now(IST)

    if observations:
        record_step_evidence(conn, run_id, observations, now=ts_now)

    draft_text = output_data if isinstance(output_data, str) else json.dumps(output_data or "")
    evaluation = evaluate_step_action(
        conn,
        run_id,
        action_name,
        reasoning=reasoning,
        draft_text=draft_text,
        cited_rules=cited_rules,
        index=index,
        context_time=ts_now,
    )

    step_count_row = conn.execute(
        "SELECT COALESCE(MAX(step_index), 0) FROM agent_steps WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    step_index = int(step_count_row[0]) + 1
    if parent_step_id is None and step_index > 1:
        prev_row = conn.execute(
            "SELECT step_id FROM agent_steps WHERE run_id = ? AND step_index = ?",
            (run_id, step_index - 1),
        ).fetchone()
        parent_step_id = prev_row["step_id"] if prev_row else None

    step_id = f"st_{run_id}_{step_index:03d}_{uuid.uuid4().hex[:6]}"
    all_obs = _load_run_observations(conn, run_id)
    e2e_ms = round(float((telemetry or {}).get("e2e_ms") or (time.perf_counter() - started) * 1000), 3)

    payload = {
        "schema_version": AGENT_SCHEMA_VERSION,
        "run_id": run_id,
        "project_id": run["project_id"],
        "pack_id": run["pack_id"],
        "step_id": step_id,
        "step_index": step_index,
        "parent_step_id": parent_step_id,
        "step_type": step_type,
        "action_name": action_name,
        "verdict": evaluation["verdict"],
        "allowed": evaluation["allowed"],
        "evidence": all_obs,
        "conflicts": evaluation["conflicts"],
        "confidence": evaluation["confidence"],
        "policy_check": {
            "proposed_action": action_name,
            "final_action": evaluation["final_action"],
            **evaluation["policy_check"],
        },
        "reasoning_path": {
            "rationale": reasoning,
            "considered_alternatives": list(alternatives_considered or []),
            "cited_rules": list(cited_rules or []),
            "retrieval": evaluation["retrieval"],
        },
        "io": {
            "input": input_data,
            "output": output_data,
        },
        "telemetry": {
            "provider": (telemetry or {}).get("provider") or run["provider"] or "unknown",
            "model": (telemetry or {}).get("model") or run["model"] or "unknown",
            "input_tokens": int((telemetry or {}).get("input_tokens", (telemetry or {}).get("prompt_tokens", 0))),
            "output_tokens": int((telemetry or {}).get("output_tokens", (telemetry or {}).get("completion_tokens", 0))),
            "e2e_ms": e2e_ms,
        },
        "created_at": _now_iso(ts_now),
    }

    payload_bytes = canonical(payload)
    payload_text = payload_bytes.decode("utf-8")

    for attempt in range(4):
        try:
            begin_immediate(conn)
            seq = _agent_head_seq(conn) + 1
            prev_hash = _agent_prev_hash(conn, seq)
            block_hmac = sign_block(key, prev_hash, payload_bytes)
            conn.execute(
                """
                INSERT INTO agent_steps
                    (step_id, run_id, seq, step_index, parent_step_id, step_type, action_name,
                     schema_version, payload_json, prev_hash, hmac_sha256, created_at, e2e_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    step_id,
                    run_id,
                    seq,
                    step_index,
                    parent_step_id,
                    step_type,
                    action_name,
                    AGENT_SCHEMA_VERSION,
                    payload_text,
                    prev_hash,
                    block_hmac,
                    _now_iso(ts_now),
                    e2e_ms,
                ),
            )
            _upsert_agent_anchor(conn, key, block_hmac, ts_now)
            conn.commit()
            return {
                "step_id": step_id,
                "run_id": run_id,
                "seq": seq,
                "step_index": step_index,
                "parent_step_id": parent_step_id,
                "verdict": evaluation["verdict"],
                "allowed": evaluation["allowed"],
                "confidence": evaluation["confidence"],
                "conflicts": evaluation["conflicts"],
                "policy_check": payload["policy_check"],
                "integrity": {
                    "prev_hash": prev_hash,
                    "hmac_sha256": block_hmac,
                    "verified": True,
                },
            }
        except sqlite3.OperationalError:
            conn.rollback()
            if attempt == 3:
                raise
            time.sleep(0.01 * (attempt + 1))
        except Exception:
            conn.rollback()
            raise
    raise RuntimeError("unreachable")


def verify_agent_chain(
    conn: sqlite3.Connection, run_id: str | None = None
) -> dict[str, Any]:
    """Walk the agent_steps HMAC chain and verify the keyed __agent_head__ anchor."""
    key = get_hmac_key()
    rows = conn.execute(
        "SELECT step_id, run_id, seq, payload_json, prev_hash, hmac_sha256 "
        "FROM agent_steps WHERE step_id != ? ORDER BY seq ASC",
        (AGENT_ANCHOR_ID,),
    ).fetchall()
    anchor = conn.execute(
        "SELECT hmac_sha256 FROM agent_steps WHERE step_id = ?",
        (AGENT_ANCHOR_ID,),
    ).fetchone()

    expected_prev = GENESIS
    expected_seq = 1
    head_hash = GENESIS
    target_found = run_id is None

    for row in rows:
        if row["run_id"] == run_id:
            target_found = True
        seq = int(row["seq"])
        if seq != expected_seq:
            return {
                "verified": False,
                "blocks_checked": expected_seq - 1,
                "broken_at": row["step_id"],
                "reason": "seq_gap",
            }
        if row["prev_hash"] != expected_prev:
            return {
                "verified": False,
                "blocks_checked": seq - 1,
                "broken_at": row["step_id"],
                "reason": "prev_hash_mismatch",
            }
        expected_hmac = sign_block(key, row["prev_hash"], row["payload_json"].encode("utf-8"))
        if not hmac.compare_digest(row["hmac_sha256"], expected_hmac):
            return {
                "verified": False,
                "blocks_checked": seq - 1,
                "broken_at": row["step_id"],
                "reason": "hmac_mismatch",
            }
        expected_prev = row["hmac_sha256"]
        head_hash = row["hmac_sha256"]
        expected_seq += 1

    if rows and (
        anchor is None
        or not hmac.compare_digest(anchor["hmac_sha256"], anchor_value(key, head_hash))
    ):
        return {
            "verified": False,
            "blocks_checked": len(rows),
            "broken_at": AGENT_ANCHOR_ID,
            "reason": "head_truncated",
        }

    return {
        "verified": True,
        "blocks_checked": len(rows),
        "broken_at": None,
        "reason": "ok" if target_found else "run_has_no_steps",
    }


def get_run_trace(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    """Return full multi-step run trace with steps, evidence, outcome, and verification."""
    run = _load_run_row(conn, run_id)
    steps_rows = conn.execute(
        "SELECT * FROM agent_steps WHERE run_id = ? AND step_id != ? ORDER BY step_index ASC",
        (run_id, AGENT_ANCHOR_ID),
    ).fetchall()
    steps = []
    for r in steps_rows:
        payload = json.loads(r["payload_json"])
        payload["integrity"] = {
            "seq": int(r["seq"]),
            "prev_hash": r["prev_hash"],
            "hmac_sha256": r["hmac_sha256"],
        }
        steps.append(payload)

    outcome_row = conn.execute(
        "SELECT * FROM run_outcomes WHERE run_id = ?", (run_id,)
    ).fetchone()
    outcome = (
        {
            "actual": outcome_row["actual"],
            "success": bool(outcome_row["success"]),
            "brier_error": outcome_row["brier_error"],
            "attributed_step_id": outcome_row["attributed_step_id"],
            "attributed_node": outcome_row["attributed_node"],
            "attribution_reason": outcome_row["attribution_reason"],
            "recorded_at": outcome_row["recorded_at"],
            "notes": outcome_row["notes"],
        }
        if outcome_row
        else None
    )

    try:
        integrity = verify_agent_chain(conn, run_id=run_id)
    except Exception:
        integrity = {"verified": False, "reason": "hmac_key_missing"}

    return {
        "run": {
            "run_id": run["run_id"],
            "project_id": run["project_id"],
            "pack_id": run["pack_id"],
            "goal": run["goal"],
            "status": run["status"],
            "model": run["model"],
            "provider": run["provider"],
            "created_at": run["created_at"],
            "meta": json.loads(run["meta_json"] or "{}"),
        },
        "steps": steps,
        "evidence": _load_run_observations(conn, run_id),
        "outcome": outcome,
        "integrity": integrity,
    }


def list_runs(conn: sqlite3.Connection, limit: int = 30) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT r.*, COUNT(s.step_id) AS step_count, o.actual, o.success, o.attributed_step_id
          FROM agent_runs r
          LEFT JOIN agent_steps s ON s.run_id = r.run_id AND s.step_id != ?
          LEFT JOIN run_outcomes o ON o.run_id = r.run_id
         GROUP BY r.run_id
         ORDER BY r.created_at DESC
         LIMIT ?
        """,
        (AGENT_ANCHOR_ID, limit),
    ).fetchall()
    return [
        {
            "run_id": r["run_id"],
            "project_id": r["project_id"],
            "pack_id": r["pack_id"],
            "goal": r["goal"],
            "status": r["status"],
            "model": r["model"],
            "provider": r["provider"],
            "step_count": int(r["step_count"]),
            "created_at": r["created_at"],
            "outcome": (
                {
                    "actual": r["actual"],
                    "success": bool(r["success"]),
                    "attributed_step_id": r["attributed_step_id"],
                }
                if r["actual"] is not None
                else None
            ),
        }
        for r in rows
    ]


def attribute_run_miss(
    steps: list[dict[str, Any]],
    ref_time: datetime,
    pack_id: str,
) -> tuple[str | None, str | None, str | None]:
    """F8 multi-step blame: conflict -> stale evidence -> lowest-confidence/overridden step."""
    pack = get_pack(pack_id)

    # 1. Any step carrying a conflict involving Tier 3/4 evidence.
    for step in reversed(steps):
        ev_by_id = {ev["id"]: ev for ev in step.get("evidence", [])}
        for conf in step.get("conflicts", []):
            for nid in conf.get("nodes", []):
                ev = ev_by_id.get(nid)
                if ev and int(ev.get("trust_tier", 1)) >= 3:
                    return step["step_id"], nid, "conflict"

    # 2. Any observation past its freshness TTL.
    stalest: tuple[float, str, str] | None = None
    for step in steps:
        for ev in step.get("evidence", []):
            ts_raw = ev.get("ts")
            if not ts_raw:
                continue
            age_h = (ref_time - parse_ist(ts_raw)).total_seconds() / 3600.0
            ttl = float(ev.get("ttl_hours") or pack.ttl_for(ev.get("field", "")))
            if age_h > ttl:
                ratio = age_h / max(ttl, 1e-6)
                if stalest is None or ratio > stalest[0]:
                    stalest = (ratio, step["step_id"], ev["id"])
    if stalest is not None:
        return stalest[1], stalest[2], "stale"

    # 3. Step that proceeded despite block/verify warning or had lowest confidence.
    if steps:
        risky = min(
            steps,
            key=lambda s: (
                0 if not s.get("allowed", True) else 1,
                int((s.get("confidence") or {}).get("final", 100)),
            ),
        )
        return risky["step_id"], f"step:{risky['action_name']}", "ablation"

    return None, None, None


def record_run_outcome(
    conn: sqlite3.Connection,
    run_id: str,
    actual: str,
    *,
    success: bool | None = None,
    notes: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Record post-run outcome, update Beta-Binomial calibration, and attribute errors."""
    run_trace = get_run_trace(conn, run_id)
    run = run_trace["run"]
    steps = run_trace["steps"]
    pack = get_pack(run["pack_id"])

    if success is None:
        positives = {s.lower() for s in (pack.outcome_taxonomy.get("positive_labels") or ["success", "passed", "paid"])}
        success_int = 1 if actual.strip().lower() in positives else 0
    else:
        success_int = 1 if success else 0

    last_step = steps[-1] if steps else None
    action_key = last_step["action_name"] if last_step else "run"
    prior = int((last_step.get("confidence") or {}).get("prior", 50)) if last_step else 50
    posterior = int((last_step.get("confidence") or {}).get("posterior", 50)) if last_step else 50
    final = final_confidence(prior, posterior)
    predicted_p = final / 100.0
    brier = round((predicted_p - success_int) ** 2, 6)

    if success_int == 0:
        attr_step, attr_node, attr_reason = attribute_run_miss(
            steps, now or datetime.now(IST), run["pack_id"]
        )
    else:
        attr_step, attr_node, attr_reason = None, None, None

    recorded_at = _now_iso(now)
    begin_immediate(conn)
    try:
        if conn.execute("SELECT 1 FROM run_outcomes WHERE run_id = ?", (run_id,)).fetchone():
            raise RuntimeError("OUTCOME_ALREADY_RECORDED")

        bucket = conn.execute(
            "SELECT * FROM calibration_buckets WHERE persona = ? AND action = ?",
            (run["pack_id"], action_key),
        ).fetchone()
        if bucket is None:
            conn.execute(
                """
                INSERT INTO calibration_buckets
                    (persona, action, alpha, beta, successes, failures, brier_sum, brier_n, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    run["pack_id"],
                    action_key,
                    2.0 + success_int,
                    2.0 + (1 - success_int),
                    success_int,
                    1 - success_int,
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
                    success_int,
                    1 - success_int,
                    success_int,
                    1 - success_int,
                    brier,
                    recorded_at,
                    bucket["id"],
                ),
            )

        conn.execute(
            """
            INSERT INTO run_outcomes
                (run_id, actual, success, brier_error, attributed_step_id, attributed_node, attribution_reason, recorded_at, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                actual,
                success_int,
                brier,
                attr_step,
                attr_node,
                attr_reason,
                recorded_at,
                notes,
            ),
        )
        conn.execute(
            "UPDATE agent_runs SET status = ? WHERE run_id = ?",
            ("completed" if success_int else "failed", run_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    updated = conn.execute(
        "SELECT alpha, beta FROM calibration_buckets WHERE persona = ? AND action = ?",
        (run["pack_id"], action_key),
    ).fetchone()
    alpha, beta = float(updated["alpha"]), float(updated["beta"])
    return {
        "run_id": run_id,
        "actual": actual,
        "success": bool(success_int),
        "brier_error": brier,
        "attributed_step_id": attr_step,
        "attributed_node": attr_node,
        "attribution_reason": attr_reason,
        "bucket": {
            "pack_id": run["pack_id"],
            "action": action_key,
            "alpha": alpha,
            "beta": beta,
            "posterior": round(alpha / (alpha + beta), 4),
        },
    }
