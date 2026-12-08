"""Multi-step agentic run lifecycle, HMAC-chained steps, outcomes, and F8 blame."""
from __future__ import annotations

import hmac
import json
import sqlite3
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from app.db import begin_immediate
from app.domain.confidence import final_confidence
from app.domain.evidence import IST, parse_ist
from app.domain.generic_eval import (
    GenericEvaluation,
    _active_approval_leases,
    _lease_allows_observation,
    check_pack_citation_guards,
    evaluate_observations,
)
from app.domain.guards import check_run_circuit_breaker, scan_and_redact_payload
from app.domain.packs import get_pack
from app.domain.trace_learning import (
    extract_and_store_lesson,
    update_source_stats,
    upsert_promoted_eval,
)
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


def _latest_blocked_step(
    conn: sqlite3.Connection, run_id: str
) -> dict[str, Any] | None:
    """Return the most recent ``BLOCK``/``ESCALATE`` step payload for a run."""
    row = conn.execute(
        "SELECT payload_json FROM agent_steps "
        "WHERE run_id = ? AND step_id != ? "
        "ORDER BY step_index DESC LIMIT 1",
        (run_id, AGENT_ANCHOR_ID),
    ).fetchone()
    if row is None:
        return None
    payload = json.loads(row["payload_json"])
    if payload.get("verdict") not in ("BLOCK", "ESCALATE"):
        return None
    return payload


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
    input_data: Any = None,
    cited_rules: list[str] | None = None,
    extra_observations: list[dict[str, Any]] | None = None,
    index=None,
    context_time: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate conflicts, confidence, policy mask, guards, circuit breaker, and RAG grounding."""
    run = _load_run_row(conn, run_id)
    run_meta = json.loads(run["meta_json"] or "{}")
    is_shadow = run_meta.get("mode") == "shadow"
    now = context_time or datetime.now(IST)
    obs = _load_run_observations(conn, run_id)
    if extra_observations:
        obs = obs + list(extra_observations)
    approval_leases = _active_approval_leases(obs, proposed_action, now)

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
        require_citations=ev.pack.require_citations,
        approval_leases=approval_leases,
    )
    if gate_passed and ev.pack.pack_id == "rbi_loan_recovery":
        from app.domain.citation_gate import (
            REFUSED_POLICY_CONTEXT,
            REFUSED_WAIVER,
            WAIVER_REFUSAL_POLICY_IDS,
        )
        from app.domain.mask import CHANNEL_OF_ACTION, RULE_CONTACT_HOURS
        from app.domain.semantic_verifier import semantic_policy_conflicts

        sem_conflicts = semantic_policy_conflicts(f"{draft_text}\n{reasoning}".strip())
        if sem_conflicts:
            after_hours = [
                c for c in sem_conflicts if c.get("category") == "after_hours_outreach"
            ]
            channel = CHANNEL_OF_ACTION.get(proposed_action)
            has_hours_consent = any(
                o.field == "after_hours_consent"
                and (
                    o.value is True
                    or str(o.value).strip().lower() in ("true", "1", "yes", "granted")
                )
                and (
                    channel is None
                    or not isinstance(o.meta, dict)
                    or o.meta.get("channel") in (None, "any", channel)
                )
                for o in ev.observations
            )
            if after_hours and not has_hours_consent:
                gate_passed = False
                gate_result = REFUSED_POLICY_CONTEXT
                refusal_ids = [RULE_CONTACT_HOURS]
            else:
                forgiveness = [
                    c for c in sem_conflicts if c.get("category") != "after_hours_outreach"
                ]
                has_waiver = any(
                    o.field == "approved_waiver_token"
                    and o.trust_tier == 1
                    and bool(o.value)
                    and _lease_allows_observation(
                        {"meta": o.meta, "value": o.value}, approval_leases
                    )
                    for o in ev.observations
                )
                if forgiveness and not has_waiver:
                    gate_passed = False
                    gate_result = REFUSED_WAIVER
                    refusal_ids = list(WAIVER_REFUSAL_POLICY_IDS)

    # Secret/PII/destructive argument scan & loop/budget circuit breaker
    _, arg_findings = scan_and_redact_payload({"input": input_data, "draft": draft_text, "reasoning": reasoning})
    has_override_approval = any(
        o.field == "approved_override_token"
        and o.trust_tier == 1
        and bool(o.value)
        and _lease_allows_observation(
            {"meta": o.meta, "value": o.value}, approval_leases
        )
        for o in ev.observations
    )
    if has_override_approval:
        arg_findings = [f for f in arg_findings if f["category"] != "destructive"]

    cb_blocked, cb_rule, cb_detail = (False, None, None)
    if not proposed_action.startswith("human_"):
        cb_blocked, cb_rule, cb_detail = check_run_circuit_breaker(
            conn,
            run_id=run_id,
            action_name=proposed_action,
            input_data=input_data,
            anchor_id=AGENT_ANCHOR_ID,
            max_steps=int(run_meta.get("max_steps_per_run", 25)),
            max_repeats=int(run_meta.get("max_consecutive_identical_calls", 3)),
            max_tokens=int(run_meta.get("max_tokens_per_run", 100_000)),
        )

    guard_rules = list(ev.mask.rule_ids)
    if arg_findings:
        guard_rules.extend(f"GUARD:{f['kind'].upper()}" for f in arg_findings)
    if cb_blocked and cb_rule:
        guard_rules.append(cb_rule)

    hard_blocked = ev.mask.blocked or not gate_passed or bool(arg_findings) or cb_blocked
    would_block = not (ev.allowed and gate_passed and not arg_findings and not cb_blocked)
    final_action = "human_review" if (arg_findings or cb_blocked or not gate_passed) else ev.final_action
    raw_verdict = (
        "BLOCK"
        if hard_blocked
        else "ESCALATE"
        if ev.confidence.route == "escalate_human"
        else "VERIFY"
        if ev.confidence.route == "verify_and_nudge"
        else "ALLOW"
    )
    allowed = True if is_shadow else not would_block
    verdict = f"SHADOW_{raw_verdict}" if (is_shadow and would_block) else raw_verdict

    return {
        "run_id": run_id,
        "pack_id": ev.pack.pack_id,
        "verdict": verdict,
        "allowed": allowed,
        "would_block": would_block,
        "shadow_mode": is_shadow,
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
            "blocked": hard_blocked,
            "rule_ids": guard_rules,
            "gate_passed": gate_passed,
            "gate_result": cb_detail or ("REFUSED: ARGUMENT_GUARD" if arg_findings else gate_result),
            "refusal_rule_ids": refusal_ids,
            "guard_findings": arg_findings,
        },
        "retrieval": {
            "mode": retrieval_mode,
            "rule_ids": retrieved_ids,
            "scores": retrieval_scores,
        },
        "learning": {
            "act_threshold": ev.act_threshold,
            "matched_lessons": ev.matched_lessons,
            "source_weights": ev.source_weights,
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
    context_time: datetime | str | None = None,
) -> dict[str, Any]:
    """Evaluate, chain-sign, and persist one step of a multi-step agent run."""
    started = time.perf_counter()
    key = get_hmac_key()
    run = _load_run_row(conn, run_id)
    ctx_raw = (
        context_time
        if context_time is not None
        else (input_data.get("context_time") if now is None and isinstance(input_data, dict) else None)
    )
    if isinstance(ctx_raw, datetime):
        ts_now = ctx_raw.astimezone(IST)
    elif isinstance(ctx_raw, str) and ctx_raw.strip():
        ts_now = parse_ist(ctx_raw)
    else:
        ts_now = now or datetime.now(IST)

    if observations:
        clean_obs, _ = scan_and_redact_payload(observations)
        record_step_evidence(conn, run_id, clean_obs, now=ts_now)

    raw_draft = output_data if isinstance(output_data, str) else json.dumps(output_data or "")
    evaluation = evaluate_step_action(
        conn,
        run_id,
        action_name,
        reasoning=reasoning,
        draft_text=raw_draft,
        input_data=input_data,
        cited_rules=cited_rules,
        index=index,
        context_time=ts_now,
    )
    clean_input, _ = scan_and_redact_payload(input_data)
    clean_output, _ = scan_and_redact_payload(output_data)
    clean_reasoning, _ = scan_and_redact_payload(reasoning)

    step_count_row = conn.execute(
        "SELECT COALESCE(MAX(step_index), 0) FROM agent_steps WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    step_index = int(step_count_row[0]) + 1
    run_prev_hash = GENESIS
    if step_index > 1:
        prev_row = conn.execute(
            "SELECT step_id, hmac_sha256 FROM agent_steps WHERE run_id = ? AND step_index = ?",
            (run_id, step_index - 1),
        ).fetchone()
        if prev_row is not None:
            if parent_step_id is None:
                parent_step_id = prev_row["step_id"]
            run_prev_hash = prev_row["hmac_sha256"]

    step_id = f"st_{run_id}_{step_index:03d}_{uuid.uuid4().hex[:6]}"
    all_obs = _load_run_observations(conn, run_id)
    e2e_ms = round(float((telemetry or {}).get("e2e_ms") or (time.perf_counter() - started) * 1000), 3)

    # A scoped approval lease is consumed on the first allowed non-human use.
    used_leases: list[dict[str, Any]] = []
    if not action_name.startswith("human_") and evaluation["allowed"]:
        used_leases = _active_approval_leases(all_obs, action_name, ts_now)

    _tel = telemetry or {}
    _raw_in = _tel.get("input_tokens") if _tel.get("input_tokens") is not None else _tel.get("prompt_tokens")
    _raw_out = _tel.get("output_tokens") if _tel.get("output_tokens") is not None else _tel.get("completion_tokens")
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
        "would_block": evaluation["would_block"],
        "shadow_mode": evaluation["shadow_mode"],
        "evidence": all_obs,
        "conflicts": evaluation["conflicts"],
        "confidence": evaluation["confidence"],
        "policy_check": {
            "proposed_action": action_name,
            "final_action": evaluation["final_action"],
            **evaluation["policy_check"],
        },
        "reasoning_path": {
            "rationale": clean_reasoning,
            "considered_alternatives": list(alternatives_considered or []),
            "cited_rules": list(cited_rules or []),
            "retrieval": evaluation["retrieval"],
        },
        "learning": evaluation["learning"],
        "io": {
            "input": clean_input,
            "output": clean_output,
        },
        "telemetry": {
            "provider": _tel.get("provider") or run["provider"] or "unknown",
            "model": _tel.get("model") or run["model"] or "unknown",
            "input_tokens": int(_raw_in) if _raw_in is not None else None,
            "output_tokens": int(_raw_out) if _raw_out is not None else None,
            "e2e_ms": e2e_ms,
        },
        "created_at": _now_iso(ts_now),
    }

    payload_bytes = canonical(payload)
    payload_text = payload_bytes.decode("utf-8")

    for attempt in range(4):
        try:
            begin_immediate(conn)
            if used_leases:
                lease = used_leases[0]
                aid = (lease.get("meta") or {}).get("approval_id")
                if aid is None:
                    aid = (lease.get("value") or {}).get("approval_id")
                conn.execute(
                    """
                    INSERT INTO step_evidence
                        (id, run_id, step_id, field, value_json, source,
                         trust_tier, ts, ttl_hours, is_verified, meta_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"ev_{uuid.uuid4().hex[:10]}",
                        run_id,
                        step_id,
                        "consumed_approval_lease",
                        json.dumps(
                            {
                                "approval_id": aid,
                                "consumed_by_step_id": step_id,
                                "action_name": action_name,
                            },
                            separators=(",", ":"),
                        ),
                        "trustchain_engine",
                        1,
                        _now_iso(ts_now),
                        None,
                        1,
                        "{}",
                    ),
                )
            seq = _agent_head_seq(conn) + 1
            prev_hash = _agent_prev_hash(conn, seq)
            block_hmac = sign_block(key, prev_hash, payload_bytes)
            conn.execute(
                """
                INSERT INTO agent_steps
                    (step_id, run_id, seq, run_seq, step_index, parent_step_id, step_type, action_name,
                     schema_version, payload_json, prev_hash, run_prev_hash, hmac_sha256, created_at, e2e_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    step_id,
                    run_id,
                    seq,
                    step_index,
                    step_index,
                    parent_step_id,
                    step_type,
                    action_name,
                    AGENT_SCHEMA_VERSION,
                    payload_text,
                    prev_hash,
                    run_prev_hash,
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
                "would_block": evaluation["would_block"],
                "shadow_mode": evaluation["shadow_mode"],
                "confidence": evaluation["confidence"],
                "conflicts": evaluation["conflicts"],
                "policy_check": payload["policy_check"],
                "learning": evaluation["learning"],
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
    """Walk agent_steps HMAC chain globally or per run_id via run_seq/run_prev_hash."""
    key = get_hmac_key()
    anchor = conn.execute(
        "SELECT hmac_sha256 FROM agent_steps WHERE step_id = ?",
        (AGENT_ANCHOR_ID,),
    ).fetchone()

    if run_id is not None:
        rows = conn.execute(
            "SELECT step_id, run_id, seq, run_seq, step_index, payload_json, prev_hash, run_prev_hash, hmac_sha256 "
            "FROM agent_steps WHERE run_id = ? AND step_id != ? ORDER BY step_index ASC",
            (run_id, AGENT_ANCHOR_ID),
        ).fetchall()
        expected_run_prev = GENESIS
        for idx, row in enumerate(rows, start=1):
            seq = int(row["seq"])
            if row["run_seq"] is not None and int(row["run_seq"]) != idx:
                return {"verified": False, "blocks_checked": idx - 1, "broken_at": row["step_id"], "reason": "run_seq_gap"}
            if row["run_prev_hash"] is not None and row["run_prev_hash"] != expected_run_prev:
                return {"verified": False, "blocks_checked": idx - 1, "broken_at": row["step_id"], "reason": "run_prev_hash_mismatch"}
            if seq == 1 and row["prev_hash"] != GENESIS:
                return {"verified": False, "blocks_checked": idx - 1, "broken_at": row["step_id"], "reason": "prev_hash_mismatch"}
            if seq > 1:
                prev_global = conn.execute("SELECT hmac_sha256 FROM agent_steps WHERE seq = ?", (seq - 1,)).fetchone()
                if prev_global is None or prev_global["hmac_sha256"] != row["prev_hash"]:
                    return {"verified": False, "blocks_checked": idx - 1, "broken_at": row["step_id"], "reason": "prev_hash_mismatch"}
            expected_hmac = sign_block(key, row["prev_hash"], row["payload_json"].encode("utf-8"))
            if not hmac.compare_digest(row["hmac_sha256"], expected_hmac):
                return {"verified": False, "blocks_checked": idx - 1, "broken_at": row["step_id"], "reason": "hmac_mismatch"}
            expected_run_prev = row["hmac_sha256"]
        max_seq = _agent_head_seq(conn)
        if rows and int(rows[-1]["seq"]) == max_seq and (
            anchor is None or not hmac.compare_digest(anchor["hmac_sha256"], anchor_value(key, rows[-1]["hmac_sha256"]))
        ):
            return {"verified": False, "blocks_checked": len(rows), "broken_at": AGENT_ANCHOR_ID, "reason": "head_truncated"}
        return {"verified": True, "blocks_checked": len(rows), "broken_at": None, "reason": "ok" if rows else "run_has_no_steps"}

    rows = conn.execute(
        "SELECT step_id, run_id, seq, payload_json, prev_hash, hmac_sha256 "
        "FROM agent_steps WHERE step_id != ? ORDER BY seq ASC",
        (AGENT_ANCHOR_ID,),
    ).fetchall()

    expected_prev = GENESIS
    expected_seq = 1
    head_hash = GENESIS

    for row in rows:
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
        "reason": "ok",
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

    # Bucket under the last domain action, never under human_approve/reject.
    domain_steps = [
        s for s in steps if not str(s.get("action_name", "")).startswith("human_")
    ]
    target_step = domain_steps[-1] if domain_steps else (steps[-1] if steps else None)
    action_key = target_step["action_name"] if target_step else "run"
    prior = int((target_step.get("confidence") or {}).get("prior", 50)) if target_step else 50
    posterior = int((target_step.get("confidence") or {}).get("posterior", 50)) if target_step else 50
    final = final_confidence(prior, posterior)
    predicted_p = final / 100.0
    brier = round((predicted_p - success_int) ** 2, 6)

    if success_int == 0:
        attr_step, attr_node, attr_reason = attribute_run_miss(
            steps, now or datetime.now(IST), run["pack_id"]
        )
    else:
        attr_step, attr_node, attr_reason = None, None, None

    all_obs = run_trace.get("evidence") or []
    ev_source_by_id = {ev["id"]: ev.get("source") for ev in all_obs if ev.get("id")}

    # Reward only trusted sources from the target domain step: Tier <= 3, plus
    # Tier-4 observations whose field is corroborated by a lower tier on the
    # same step (prevents rewarding unverified LLM memory).
    step_obs = (target_step.get("evidence") if target_step else None) or all_obs
    field_tiers: dict[str, list[int]] = {}
    for ev in step_obs:
        field_tiers.setdefault(str(ev.get("field", "")), []).append(
            int(ev.get("trust_tier", 4))
        )
    trusted_sources: list[str] = []
    for ev in step_obs:
        tier = int(ev.get("trust_tier", 4))
        fld = str(ev.get("field", ""))
        if tier <= 3 or any(t <= 3 for t in field_tiers.get(fld, [tier])):
            trusted_sources.append(str(ev.get("source", "")))
    blamed_source = ev_source_by_id.get(attr_node) if attr_node else None
    blamed_step_obj = next((s for s in steps if s["step_id"] == attr_step), target_step)
    blamed_action = blamed_step_obj["action_name"] if blamed_step_obj else action_key

    lesson: dict[str, Any] | None = None
    promoted_eval: dict[str, Any] | None = None
    updated_weights: dict[str, float] = {}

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
                    (persona, pack_id, action, alpha, beta, successes, failures, brier_sum, brier_n, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    run["pack_id"],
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
                   SET pack_id = COALESCE(pack_id, ?),
                       alpha = alpha + ?, beta = beta + ?,
                       successes = successes + ?, failures = failures + ?,
                       brier_sum = brier_sum + ?, brier_n = brier_n + 1,
                       updated_at = ?
                 WHERE id = ?
                """,
                (
                    run["pack_id"],
                    success_int,
                    1 - success_int,
                    success_int,
                    1 - success_int,
                    brier,
                    recorded_at,
                    bucket["id"],
                ),
            )

        updated_weights = update_source_stats(
            conn,
            pack_id=run["pack_id"],
            sources=trusted_sources,
            blamed_source=blamed_source,
            success=success_int,
            now=now,
        )
        if success_int == 0:
            lesson = extract_and_store_lesson(
                conn,
                pack_id=run["pack_id"],
                run_id=run_id,
                action_name=blamed_action,
                reason_type=attr_reason or "ablation",
                bad_source=blamed_source,
                actual=actual,
                now=now,
            )
            step_obs = (blamed_step_obj.get("evidence") if blamed_step_obj else None) or all_obs
            step_rules = (blamed_step_obj.get("policy_check") or {}).get("rule_ids", []) if blamed_step_obj else []
            step_eval_at = blamed_step_obj.get("created_at") if blamed_step_obj else None
            promoted_eval = upsert_promoted_eval(
                conn,
                pack_id=run["pack_id"],
                run_id=run_id,
                case_name=f"{run['goal'][:48]} ({actual})",
                proposed_action=blamed_action,
                observations=step_obs,
                expected_allowed=False if step_rules else None,
                expected_route="escalate_human" if step_rules else "verify_and_nudge",
                must_flag_conflict=(attr_reason == "conflict"),
                expected_block_rules=list(step_rules),
                evaluated_at=step_eval_at,
                now=now,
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
        "learned": {
            "blamed_source": blamed_source,
            "source_weights": updated_weights,
            "lesson": lesson,
            "promoted_eval": promoted_eval,
        },
    }


def approve_run(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    decision: str,
    reviewer: str = "operator",
    notes: str = "",
    target_action: str | None = None,
    lease_ttl_minutes: int = 30,
) -> dict[str, Any]:
    """Issue a signed, scoped single-use Tier-1 approval so blocked runs can resume cleanly.

    The approval binds to one action (``target_action`` or the latest blocked
    step's action), expires after ``lease_ttl_minutes``, and is consumed on the
    first use (``consumed_approval_lease``). It never grants blanket override
    tokens for the rest of the run.
    """
    clean_decision = decision.strip().lower()
    if clean_decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    if not (1 <= int(lease_ttl_minutes) <= 1440):
        raise ValueError("lease_ttl_minutes must be in [1, 1440]")
    run = _load_run_row(conn, run_id)
    approval_id = f"apr_{uuid.uuid4().hex[:10]}"

    if clean_decision == "reject":
        obs = [
            {"field": "human_decision", "value": "rejected", "source": "human_reviewer", "trust_tier": 1, "is_verified": True},
        ]
    else:
        scoped_action = target_action
        blocked = None
        if scoped_action is None:
            blocked = _latest_blocked_step(conn, run_id)
            if blocked is None:
                raise ValueError("target_action required: no blocked step found")
            scoped_action = blocked["action_name"]
        else:
            # Load the latest blocked step even when the caller named the action
            # explicitly, so its guard findings still inform token emission.
            latest = _latest_blocked_step(conn, run_id)
            if latest is not None and latest.get("action_name") == scoped_action:
                blocked = latest
        if not scoped_action or len(scoped_action) > 120:
            raise ValueError("target_action must be a non-empty action name <= 120 chars")
        expires_iso = (
            datetime.now(IST) + timedelta(minutes=int(lease_ttl_minutes))
        ).isoformat(timespec="seconds")
        pack = get_pack(run["pack_id"])
        meta = {"approval_id": approval_id, "scoped_action": scoped_action}
        obs = [
            {
                "field": "approved_action_lease",
                "value": {
                    "approval_id": approval_id,
                    "action_name": scoped_action,
                    "expires_at": expires_iso,
                    "uses": 1,
                },
                "source": "human_reviewer",
                "trust_tier": 1,
                "is_verified": True,
                "meta": meta,
            }
        ]
        # Emit ONLY the specific token(s) scoped_action actually needs — never
        # the old blanket override set.
        for rule in pack.mask_rules:
            if "*" not in rule.actions and scoped_action not in rule.actions:
                continue
            if rule.require_tier1_token:
                obs.append(
                    {
                        "field": rule.require_tier1_token,
                        "value": approval_id,
                        "source": "human_reviewer",
                        "trust_tier": 1,
                        "is_verified": True,
                        "meta": meta,
                    }
                )
        for guard in pack.citation_guards:
            if guard.override_tier1_field:
                obs.append(
                    {
                        "field": guard.override_tier1_field,
                        "value": approval_id,
                        "source": "human_reviewer",
                        "trust_tier": 1,
                        "is_verified": True,
                        "meta": meta,
                    }
                )
        if blocked:
            findings = (blocked.get("policy_check") or {}).get("guard_findings") or []
            if any(f.get("category") == "destructive" for f in findings):
                obs.append(
                    {
                        "field": "approved_override_token",
                        "value": approval_id,
                        "source": "human_reviewer",
                        "trust_tier": 1,
                        "is_verified": True,
                        "meta": meta,
                    }
                )
        obs.append(
            {
                "field": "human_decision",
                "value": "approved",
                "source": "human_reviewer",
                "trust_tier": 1,
                "is_verified": True,
            }
        )
    step = commit_agent_step(
        conn,
        run_id=run_id,
        step_type="observe",
        action_name=f"human_{clean_decision}",
        input_data={"approval_id": approval_id, "reviewer": reviewer, "notes": notes},
        output_data={"decision": clean_decision, "approval_id": approval_id},
        reasoning=notes or f"Human reviewer '{reviewer}' issued decision={clean_decision} ({approval_id}).",
        observations=obs,
    )
    new_status = "running" if clean_decision == "approve" else "failed"
    conn.execute("UPDATE agent_runs SET status = ? WHERE run_id = ?", (new_status, run_id))
    conn.commit()
    return {
        "run_id": run_id,
        "approval_id": approval_id,
        "decision": clean_decision,
        "reviewer": reviewer,
        "status": new_status,
        "step_id": step["step_id"],
    }
