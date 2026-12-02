"""Embedded Kuzu Graph DB store for decision lineage, Cypher audit, and causal explainability."""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

from app.domain.confidence import (
    DEFAULT_TTL_HOURS,
    TTL_HOURS,
    agreement,
    calculate_confidence,
    completeness,
    disagreement_penalty,
    final_confidence,
    freshness,
    source_reliability_weights,
)
from app.domain.conflicts import detect_conflicts
from app.domain.evidence import EvidenceGraph, load_evidence_graph, parse_ist
from app.domain.mask import apply_mask
from app.domain.scorer import score_case

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KUZU_PATH = PROJECT_ROOT / "data" / "kuzu_db"

SCORER_WEIGHTS: dict[str, int] = {
    "3_missed_emis": 30,
    "2_missed_emis": 20,
    "1_missed_emis": 10,
    "high_dpd": 25,
    "medium_dpd": 15,
    "high_exposure": 15,
    "prior_partial_pay": -10,
    "contact_fatigue": 10,
    "claim_amount_mismatch": 25,
    "fraud_flag": 30,
    "high_value_claim": 15,
}

MUTATION_RE = re.compile(
    r"\b(CREATE|MERGE|SET|DELETE|DETACH|DROP|ALTER|COPY|CALL|ATTACH|LOAD|INSTALL|EXPORT|IMPORT)\b",
    re.IGNORECASE,
)


def _confidence_route(conf_final: int) -> str:
    if conf_final >= 75:
        return "act"
    if conf_final >= 50:
        return "verify_and_nudge"
    return "escalate_human"


class KuzuGraphStore:
    """Thread-safe embedded Kuzu database holding decision provenance."""

    def __init__(self, db_path: Path | str | None = KUZU_PATH) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._db = None
        self._conn = None

    def init(self) -> bool:
        if self.db_path is None:
            return False
        try:
            import kuzu

            if isinstance(self.db_path, Path):
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
                target = str(self.db_path)
            else:
                target = str(self.db_path)

            self._db = kuzu.Database(target)
            self._conn = kuzu.Connection(self._db)
            if hasattr(self._conn, "set_query_timeout"):
                self._conn.set_query_timeout(5000)
            self._ensure_schema()
            return True
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.warning("kuzu init failed: %s", exc)
            self._db = None
            self._conn = None
            return False

    def close(self) -> None:
        with self._lock:
            self._conn = None
            self._db = None

    def _ensure_schema(self) -> None:
        assert self._conn is not None
        ddl_statements = [
            "CREATE NODE TABLE IF NOT EXISTS CaseNode(id STRING, borrower_id STRING, domain STRING, persona STRING, PRIMARY KEY(id))",
            "CREATE NODE TABLE IF NOT EXISTS EvidenceNode(id STRING, field STRING, source STRING, trust_tier INT64, value_str STRING, PRIMARY KEY(id))",
            "CREATE NODE TABLE IF NOT EXISTS DecisionNode(trace_id STRING, route STRING, final_action STRING, confidence_final DOUBLE, blocked BOOLEAN, created_at STRING, PRIMARY KEY(trace_id))",
            "CREATE NODE TABLE IF NOT EXISTS RuleNode(rule_id STRING, title STRING, PRIMARY KEY(rule_id))",
            "CREATE NODE TABLE IF NOT EXISTS OutcomeNode(trace_id STRING, actual STRING, success BOOLEAN, brier_error DOUBLE, PRIMARY KEY(trace_id))",
            "CREATE NODE TABLE IF NOT EXISTS RunNode(run_id STRING, project_id STRING, pack_id STRING, goal STRING, status STRING, PRIMARY KEY(run_id))",
            "CREATE NODE TABLE IF NOT EXISTS StepNode(step_id STRING, run_id STRING, step_index INT64, step_type STRING, action_name STRING, verdict STRING, confidence_final DOUBLE, PRIMARY KEY(step_id))",
            "CREATE NODE TABLE IF NOT EXISTS AlternativeNode(id STRING, option_name STRING, rejected_reason STRING, PRIMARY KEY(id))",
            "CREATE REL TABLE IF NOT EXISTS HAS_EVIDENCE(FROM CaseNode TO EvidenceNode)",
            "CREATE REL TABLE IF NOT EXISTS CONFLICTS_WITH(FROM EvidenceNode TO EvidenceNode, flag STRING, severity STRING, penalty DOUBLE)",
            "CREATE REL TABLE IF NOT EXISTS EVALUATED(FROM CaseNode TO DecisionNode)",
            "CREATE REL TABLE IF NOT EXISTS TRIGGERED_RULE(FROM DecisionNode TO RuleNode, kind STRING)",
            "CREATE REL TABLE IF NOT EXISTS PRODUCED_OUTCOME(FROM DecisionNode TO OutcomeNode)",
            "CREATE REL TABLE IF NOT EXISTS ATTRIBUTED_TO(FROM OutcomeNode TO DecisionNode, reason STRING)",
            "CREATE REL TABLE IF NOT EXISTS HAS_STEP(FROM RunNode TO StepNode)",
            "CREATE REL TABLE IF NOT EXISTS NEXT_STEP(FROM StepNode TO StepNode)",
            "CREATE REL TABLE IF NOT EXISTS STEP_USED_EVIDENCE(FROM StepNode TO EvidenceNode)",
            "CREATE REL TABLE IF NOT EXISTS REJECTED_ALT(FROM StepNode TO AlternativeNode)",
            "CREATE REL TABLE IF NOT EXISTS BLAMED_STEP(FROM RunNode TO StepNode, reason STRING)",
        ]
        for ddl in ddl_statements:
            self._conn.execute(ddl)

    def project_decision(
        self,
        trace: dict[str, Any],
        graph: EvidenceGraph | None = None,
    ) -> None:
        if self._conn is None:
            return
        case_id = str(trace.get("case_id", ""))
        trace_id = str(trace.get("trace_id", ""))
        if not case_id or not trace_id:
            return

        domain = graph.case.domain if graph else "loan_recovery"
        persona = graph.case.persona if graph else "unknown"
        borrower_id = graph.case.borrower_id if graph else case_id
        conf = trace.get("confidence") or {}
        route = str(conf.get("route") or trace.get("route") or "")
        policy = trace.get("policy_check") or trace.get("mask") or {}
        final_action = str(policy.get("final_action", ""))
        blocked = bool(policy.get("blocked", False))
        conf_final = float(
            final_confidence(
                float(conf.get("prior", 0.5)),
                float(conf.get("posterior", 0.5)),
            )
        )
        created_at = str(trace.get("created_at", ""))

        with self._lock:
            self._conn.execute(
                "MERGE (c:CaseNode {id: $id}) SET c.borrower_id = $b, c.domain = $d, c.persona = $p",
                {"id": case_id, "b": borrower_id, "d": domain, "p": persona},
            )
            self._conn.execute(
                "MERGE (d:DecisionNode {trace_id: $tid}) "
                "SET d.route = $r, d.final_action = $fa, d.confidence_final = $cf, "
                "d.blocked = $bl, d.created_at = $ca",
                {
                    "tid": trace_id,
                    "r": route,
                    "fa": final_action,
                    "cf": conf_final,
                    "bl": blocked,
                    "ca": created_at,
                },
            )
            self._conn.execute(
                "MATCH (c:CaseNode {id: $cid}), (d:DecisionNode {trace_id: $tid}) "
                "MERGE (c)-[:EVALUATED]->(d)",
                {"cid": case_id, "tid": trace_id},
            )

            ev_by_field: dict[str, list[str]] = {}
            if graph is not None:
                for idx, item in enumerate(graph.items):
                    ev_id = f"{case_id}:ev:{item.field}:{item.source}:{idx}"
                    ev_by_field.setdefault(item.field, []).append(ev_id)
                    self._conn.execute(
                        "MERGE (e:EvidenceNode {id: $eid}) "
                        "SET e.field = $f, e.source = $s, e.trust_tier = $t, e.value_str = $v",
                        {
                            "eid": ev_id,
                            "f": item.field,
                            "s": item.source,
                            "t": int(item.trust_tier),
                            "v": str(item.value),
                        },
                    )
                    self._conn.execute(
                        "MATCH (c:CaseNode {id: $cid}), (e:EvidenceNode {id: $eid}) "
                        "MERGE (c)-[:HAS_EVIDENCE]->(e)",
                        {"cid": case_id, "eid": ev_id},
                    )

            for conflict in trace.get("conflicts") or []:
                field = str(conflict.get("field", ""))
                ids = ev_by_field.get(field, [])
                if len(ids) >= 2:
                    self._conn.execute(
                        "MATCH (a:EvidenceNode {id: $a}), (b:EvidenceNode {id: $b}) "
                        "MERGE (a)-[r:CONFLICTS_WITH]->(b) "
                        "SET r.flag = $fl, r.severity = $sv, r.penalty = $pn",
                        {
                            "a": ids[0],
                            "b": ids[1],
                            "fl": str(conflict.get("flag", "")),
                            "sv": str(conflict.get("severity", "")),
                            "pn": float(conflict.get("penalty", 0.0)),
                        },
                    )

            for rule_id in policy.get("rule_ids") or []:
                rid = str(rule_id)
                self._conn.execute(
                    "MERGE (r:RuleNode {rule_id: $rid}) SET r.title = coalesce(r.title, $rid)",
                    {"rid": rid},
                )
                self._conn.execute(
                    "MATCH (d:DecisionNode {trace_id: $tid}), (r:RuleNode {rule_id: $rid}) "
                    "MERGE (d)-[rel:TRIGGERED_RULE]->(r) SET rel.kind = 'mask_rule'",
                    {"tid": trace_id, "rid": rid},
                )

            for cited in (trace.get("reasoning_path") or {}).get("cited_rules") or []:
                rid = str(cited)
                self._conn.execute(
                    "MERGE (r:RuleNode {rule_id: $rid}) SET r.title = coalesce(r.title, $rid)",
                    {"rid": rid},
                )
                self._conn.execute(
                    "MATCH (d:DecisionNode {trace_id: $tid}), (r:RuleNode {rule_id: $rid}) "
                    "MERGE (d)-[rel:TRIGGERED_RULE]->(r) SET rel.kind = 'cited'",
                    {"tid": trace_id, "rid": rid},
                )

    def project_outcome(
        self,
        trace_id: str,
        actual: str,
        success: bool,
        brier_error: float,
        attribution_reason: str,
    ) -> None:
        if self._conn is None or not trace_id:
            return
        with self._lock:
            self._conn.execute(
                "MERGE (o:OutcomeNode {trace_id: $tid}) "
                "SET o.actual = $act, o.success = $suc, o.brier_error = $br",
                {
                    "tid": trace_id,
                    "act": str(actual),
                    "suc": bool(success),
                    "br": float(brier_error),
                },
            )
            self._conn.execute(
                "MATCH (d:DecisionNode {trace_id: $tid}), (o:OutcomeNode {trace_id: $tid}) "
                "MERGE (d)-[:PRODUCED_OUTCOME]->(o) "
                "MERGE (o)-[a:ATTRIBUTED_TO]->(d) SET a.reason = $rs",
                {"tid": trace_id, "rs": str(attribution_reason)},
            )

    def project_agent_step(
        self,
        run: dict[str, Any],
        step: dict[str, Any],
    ) -> None:
        if self._conn is None:
            return
        run_id = str(run.get("run_id", ""))
        step_id = str(step.get("step_id", ""))
        if not run_id or not step_id:
            return
        conf = step.get("confidence") or {}
        reasoning = step.get("reasoning_path") or {}
        with self._lock:
            self._conn.execute(
                "MERGE (r:RunNode {run_id: $rid}) "
                "SET r.project_id = $pid, r.pack_id = $pk, r.goal = $gl, r.status = $st",
                {
                    "rid": run_id,
                    "pid": str(run.get("project_id", "default")),
                    "pk": str(run.get("pack_id", "generic_agent")),
                    "gl": str(run.get("goal", "")),
                    "st": str(run.get("status", "running")),
                },
            )
            self._conn.execute(
                "MERGE (s:StepNode {step_id: $sid}) "
                "SET s.run_id = $rid, s.step_index = $idx, s.step_type = $tp, "
                "s.action_name = $act, s.verdict = $vd, s.confidence_final = $cf",
                {
                    "sid": step_id,
                    "rid": run_id,
                    "idx": int(step.get("step_index", 0)),
                    "tp": str(step.get("step_type", "tool_call")),
                    "act": str(step.get("action_name", "")),
                    "vd": str(step.get("verdict", "ALLOW")),
                    "cf": float(conf.get("final", 50.0)),
                },
            )
            self._conn.execute(
                "MATCH (r:RunNode {run_id: $rid}), (s:StepNode {step_id: $sid}) "
                "MERGE (r)-[:HAS_STEP]->(s)",
                {"rid": run_id, "sid": step_id},
            )
            parent_id = step.get("parent_step_id")
            if parent_id:
                self._conn.execute(
                    "MATCH (p:StepNode {step_id: $pid}), (s:StepNode {step_id: $sid}) "
                    "MERGE (p)-[:NEXT_STEP]->(s)",
                    {"pid": str(parent_id), "sid": step_id},
                )
            for ev in step.get("evidence") or []:
                eid = f"{run_id}:ev:{ev.get('id')}"
                self._conn.execute(
                    "MERGE (e:EvidenceNode {id: $eid}) "
                    "SET e.field = $f, e.source = $s, e.trust_tier = $t, e.value_str = $v",
                    {
                        "eid": eid,
                        "f": str(ev.get("field", "")),
                        "s": str(ev.get("source", "")),
                        "t": int(ev.get("trust_tier", 3)),
                        "v": str(ev.get("value", "")),
                    },
                )
                self._conn.execute(
                    "MATCH (s:StepNode {step_id: $sid}), (e:EvidenceNode {id: $eid}) "
                    "MERGE (s)-[:STEP_USED_EVIDENCE]->(e)",
                    {"sid": step_id, "eid": eid},
                )
            for idx, alt in enumerate(reasoning.get("considered_alternatives") or []):
                alt_id = f"{step_id}:alt:{idx}"
                self._conn.execute(
                    "MERGE (a:AlternativeNode {id: $aid}) "
                    "SET a.option_name = $op, a.rejected_reason = $rs",
                    {
                        "aid": alt_id,
                        "op": str(alt.get("option", "")),
                        "rs": str(alt.get("rejected_reason", alt.get("rejectedReason", ""))),
                    },
                )
                self._conn.execute(
                    "MATCH (s:StepNode {step_id: $sid}), (a:AlternativeNode {id: $aid}) "
                    "MERGE (s)-[:REJECTED_ALT]->(a)",
                    {"sid": step_id, "aid": alt_id},
                )

    def project_run_outcome(
        self,
        run_id: str,
        status: str,
        attributed_step_id: str | None,
        attribution_reason: str | None,
    ) -> None:
        if self._conn is None or not run_id:
            return
        with self._lock:
            self._conn.execute(
                "MATCH (r:RunNode {run_id: $rid}) SET r.status = $st",
                {"rid": run_id, "st": status},
            )
            if attributed_step_id:
                self._conn.execute(
                    "MATCH (r:RunNode {run_id: $rid}), (s:StepNode {step_id: $sid}) "
                    "MERGE (r)-[b:BLAMED_STEP]->(s) SET b.reason = $rs",
                    {
                        "rid": run_id,
                        "sid": attributed_step_id,
                        "rs": str(attribution_reason or ""),
                    },
                )

    def sync_rules(self, rules: list[dict[str, Any]]) -> None:
        if self._conn is None:
            return
        with self._lock:
            for rule in rules:
                self._conn.execute(
                    "MERGE (r:RuleNode {rule_id: $rid}) SET r.title = $ttl",
                    {"rid": str(rule.get("rule_id", "")), "ttl": str(rule.get("title", ""))},
                )

    def run_readonly_cypher(
        self,
        query: str,
        limit: int = 200,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self._conn is None:
            raise RuntimeError("Kuzu graph store is not initialized")
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Cypher query must not be empty")
        if MUTATION_RE.search(cleaned):
            raise ValueError("Only read-only Cypher queries (MATCH / RETURN) are allowed")
        upper = cleaned.upper()
        if "MATCH" not in upper and "RETURN" not in upper:
            raise ValueError("Query must contain MATCH or RETURN")
        if "LIMIT" not in upper:
            cleaned = f"{cleaned.rstrip(';')} LIMIT {int(limit)}"

        with self._lock:
            res = self._conn.execute(cleaned, params or {})
            columns = list(res.get_column_names())
            rows: list[list[Any]] = []
            while res.has_next() and len(rows) < limit:
                row = res.get_next()
                rows.append([_serialize_kuzu_val(v) for v in row])
        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    def stats(self) -> dict[str, int]:
        if self._conn is None:
            return {"cases": 0, "decisions": 0, "evidence": 0, "rules": 0, "outcomes": 0}
        queries = {
            "cases": "MATCH (n:CaseNode) RETURN count(n)",
            "decisions": "MATCH (n:DecisionNode) RETURN count(n)",
            "evidence": "MATCH (n:EvidenceNode) RETURN count(n)",
            "rules": "MATCH (n:RuleNode) RETURN count(n)",
            "outcomes": "MATCH (n:OutcomeNode) RETURN count(n)",
        }
        out: dict[str, int] = {}
        with self._lock:
            for key, cypher in queries.items():
                res = self._conn.execute(cypher)
                out[key] = int(res.get_next()[0]) if res.has_next() else 0
        return out


def _serialize_kuzu_val(val: Any) -> Any:
    if isinstance(val, (str, int, float, bool)) or val is None:
        return val
    if isinstance(val, list):
        return [_serialize_kuzu_val(v) for v in val]
    if isinstance(val, dict):
        return {str(k): _serialize_kuzu_val(v) for k, v in val.items()}
    return str(val)


def explain_trace(
    conn: sqlite3.Connection,
    trace_id: str,
    kuzu_store: KuzuGraphStore | None = None,
) -> dict[str, Any]:
    """Build causal DAG, math waterfall, and deterministic counterfactuals for a trace."""
    row = conn.execute(
        "SELECT trace_id, case_id, created_at, payload_json FROM traces WHERE trace_id = ?",
        (trace_id,),
    ).fetchone()
    if row is None:
        raise KeyError(f"trace not found: {trace_id}")

    trace = json.loads(row["payload_json"])
    case_id = str(row["case_id"])
    context_time = parse_ist(row["created_at"])
    graph = load_evidence_graph(case_id, conn, context_time)
    scorer_res = score_case(graph)
    conflicts = trace.get("conflicts") or []
    conf = trace.get("confidence") or {}
    prior_val = int(conf.get("prior", 50))
    post_val = int(conf.get("posterior", 50))
    conf_final_val = int(final_confidence(prior_val, post_val))
    route_val = str(conf.get("route") or "")
    policy = trace.get("policy_check") or {}
    reasoning = trace.get("reasoning_path") or {}
    cited_rules = reasoning.get("cited_rules") or []
    gate_passed = bool(policy.get("citation_gate_passed", True))
    rules_fired = policy.get("rule_ids") or []

    # Recompute exact D19 terms deterministically from graph + conflicts
    live_conflicts = detect_conflicts(graph, context_time)
    comp_score, _ = completeness(graph)
    agr_score = agreement(graph, source_reliability_weights(conn))
    fresh_score = freshness(graph, graph.context_time)
    penalty_pts, _ = disagreement_penalty(live_conflicts, graph)
    proposed = str(policy.get("proposed_action", "outbound_call"))
    live_mask = apply_mask(graph.case, proposed, context_time, graph)

    outcome_row = conn.execute(
        "SELECT actual, brier_error, attributed_node, attribution_reason, recorded_at "
        "FROM outcomes WHERE trace_id = ? ORDER BY recorded_at DESC, id DESC LIMIT 1",
        (trace_id,),
    ).fetchone()

    # 1. Causal DAG nodes & edges
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for idx, item in enumerate(graph.items[:8]):
        nid = f"ev_{idx}"
        ttl = TTL_HOURS.get(item.field, DEFAULT_TTL_HOURS)
        is_stale = (context_time - item.ts).total_seconds() / 3600.0 > ttl
        nodes.append(
            {
                "id": nid,
                "layer": 0,
                "kind": "evidence",
                "label": f"{item.field}: {item.value}",
                "meta": f"T{item.trust_tier} · {item.source}" + (" · STALE" if is_stale else ""),
                "tone": "warn" if is_stale else "neutral",
            }
        )
        edges.append({"source": nid, "target": "scorer", "label": f"T{item.trust_tier}"})

    for idx, c in enumerate(conflicts):
        cid = f"conf_{idx}"
        pen = float(c.get("penalty", 0.0))
        nodes.append(
            {
                "id": cid,
                "layer": 1,
                "kind": "conflict",
                "label": str(c.get("flag", "conflict")),
                "meta": f"{c.get('severity', '')} · {pen:+.2f}",
                "tone": "danger",
            }
        )
        edges.append({"source": cid, "target": "confidence", "label": f"{pen:+.2f}"})

    nodes.append(
        {
            "id": "scorer",
            "layer": 2,
            "kind": "math",
            "label": f"Risk Scorer: {scorer_res.raw_score}/100 ({scorer_res.risk_band})",
            "meta": ", ".join(scorer_res.reason_codes) or "baseline",
            "tone": "accent",
        }
    )
    nodes.append(
        {
            "id": "confidence",
            "layer": 2,
            "kind": "math",
            "label": f"Confidence: {conf_final_val}/100",
            "meta": f"prior={prior_val} -> post={post_val}",
            "tone": "warn" if conf_final_val < 75 else "ok",
        }
    )
    nodes.append(
        {
            "id": "mask",
            "layer": 3,
            "kind": "gate",
            "label": "Policy Mask: " + ("BLOCKED" if policy.get("blocked") else "ALLOWED"),
            "meta": ", ".join(rules_fired) or str(policy.get("final_action", "")),
            "tone": "danger" if policy.get("blocked") else "ok",
        }
    )
    nodes.append(
        {
            "id": "gate",
            "layer": 3,
            "kind": "gate",
            "label": "Citation Gate: " + ("PASS" if gate_passed else "FAIL"),
            "meta": f"{len(cited_rules)} cited rules",
            "tone": "ok" if gate_passed else "danger",
        }
    )
    nodes.append(
        {
            "id": "decision",
            "layer": 4,
            "kind": "decision",
            "label": f"Route: {route_val}",
            "meta": f"Action: {policy.get('final_action')}",
            "tone": "danger" if route_val == "escalate_human" else ("warn" if route_val == "verify_and_nudge" else "ok"),
        }
    )

    edges.extend(
        [
            {"source": "scorer", "target": "mask", "label": scorer_res.risk_band},
            {"source": "confidence", "target": "decision", "label": f"c={conf_final_val}/100"},
            {"source": "mask", "target": "decision", "label": "blocked" if policy.get("blocked") else "permits"},
            {"source": "gate", "target": "decision", "label": "grounded" if gate_passed else "ungrounded"},
        ]
    )

    if outcome_row is not None:
        ok = outcome_row["actual"] == "paid"
        nodes.append(
            {
                "id": "outcome",
                "layer": 4,
                "kind": "outcome",
                "label": f"Outcome: {outcome_row['actual']}",
                "meta": f"F8={outcome_row['attributed_node']} ({outcome_row['attribution_reason']})",
                "tone": "ok" if ok else "danger",
            }
        )
        edges.append({"source": "decision", "target": "outcome", "label": "F8"})

    # 2. Math Waterfall
    scorer_factors = [
        {"factor": code, "delta": SCORER_WEIGHTS.get(code, 0)}
        for code in scorer_res.reason_codes
    ]
    confidence_terms = [
        {"term": "Completeness (0–1)", "value": round(float(comp_score), 4)},
        {"term": "Agreement (0–1)", "value": round(float(agr_score), 4)},
        {"term": "Freshness (0–1)", "value": round(float(fresh_score), 4)},
        {"term": "Disagreement Penalty", "value": -int(penalty_pts)},
        {"term": "Beta Prior (0–100)", "value": prior_val},
        {"term": "Beta Posterior (0–100)", "value": post_val},
        {"term": "Final Confidence (0–100)", "value": conf_final_val},
    ]

    # 3. Deterministic Counterfactuals
    counterfactuals: list[dict[str, Any]] = []
    if conflicts:
        no_conflict_conf = calculate_confidence(graph, [], conn, live_mask)
        new_route = "escalate_human" if policy.get("blocked") else no_conflict_conf.route
        counterfactuals.append(
            {
                "id": "resolve_conflicts",
                "title": "If evidence conflicts were resolved",
                "delta": int(no_conflict_conf.final - conf_final_val),
                "projected_confidence": int(no_conflict_conf.final),
                "projected_route": new_route,
                "would_flip": new_route != route_val,
                "detail": f"Removes -{penalty_pts} conflict penalty across {len(conflicts)} flag(s).",
            }
        )

    if policy.get("blocked"):
        morning_ist = context_time.replace(hour=10, minute=0, second=0, microsecond=0)
        morning_mask = apply_mask(graph.case, proposed, morning_ist, graph)
        if not morning_mask.blocked:
            morning_route = _confidence_route(conf_final_val)
            counterfactuals.append(
                {
                    "id": "business_hours_10_ist",
                    "title": "If executed at 10:00 IST (within RBI 08:00–19:00 window)",
                    "delta": 0,
                    "projected_confidence": conf_final_val,
                    "projected_route": morning_route,
                    "would_flip": morning_route != route_val or morning_mask.final_action != policy.get("final_action"),
                    "detail": f"Lifts 454Y(4) time-window block; action changes from {policy.get('final_action')} to {morning_mask.final_action}.",
                }
            )

    if any("454Z(8)" in str(r) for r in rules_fired):
        counterfactuals.append(
            {
                "id": "tier1_waiver_token",
                "title": "If Tier-1 waiver_approval evidence token is attached",
                "delta": 0,
                "projected_confidence": conf_final_val,
                "projected_route": _confidence_route(conf_final_val),
                "would_flip": True,
                "detail": "Satisfies RBI/2026-27/223:454Z(8) authority gate so settlement offer can proceed without human_review block.",
            }
        )

    kuzu_info: dict[str, Any] = {"persisted": False}
    if kuzu_store is not None and kuzu_store._conn is not None:
        try:
            q = kuzu_store.run_readonly_cypher(
                "MATCH (c:CaseNode)-[:EVALUATED]->(d:DecisionNode {trace_id: $tid}) "
                "OPTIONAL MATCH (d)-[t:TRIGGERED_RULE]->(r:RuleNode) "
                "RETURN c.id AS case_id, d.route AS route, count(r) AS linked_rules",
                params={"tid": trace_id},
            )
            kuzu_info = {"persisted": bool(q["rows"]), "rows": q["rows"]}
        except Exception:
            kuzu_info = {"persisted": False}

    return {
        "trace_id": trace_id,
        "case_id": case_id,
        "route": route_val,
        "final_action": policy.get("final_action"),
        "blocked": bool(policy.get("blocked", False)),
        "dag": {"nodes": nodes, "edges": edges},
        "waterfall": {
            "scorer_raw": scorer_res.raw_score,
            "risk_band": scorer_res.risk_band,
            "scorer_factors": scorer_factors,
            "confidence_terms": confidence_terms,
        },
        "counterfactuals": counterfactuals,
        "kuzu_lineage": kuzu_info,
    }


def explain_run(
    conn: sqlite3.Connection,
    run_id: str,
    kuzu_store: KuzuGraphStore | None = None,
) -> dict[str, Any]:
    """Build step-by-step causal DAG and rationale explanation for an agent run."""
    from app.domain.agent_trace import get_run_trace

    trace = get_run_trace(conn, run_id)
    run = trace["run"]
    steps = trace["steps"]
    outcome = trace["outcome"]

    nodes: list[dict[str, Any]] = [
        {
            "id": run_id,
            "kind": "run",
            "label": f"{run['pack_id']}: {run['goal'][:48]}",
            "status": run["status"],
        }
    ]
    edges: list[dict[str, Any]] = []

    seen_ev: set[str] = set()
    for step in steps:
        sid = step["step_id"]
        conf = step.get("confidence") or {}
        rp = step.get("reasoning_path") or {}
        nodes.append(
            {
                "id": sid,
                "kind": "step",
                "label": f"#{step['step_index']} {step['action_name']}",
                "status": "blocked" if not step.get("allowed", True) else "ok",
                "meta": f"{step['verdict']} · {conf.get('final', 50)}%",
            }
        )
        parent = step.get("parent_step_id") or run_id
        edges.append({"from": parent, "to": sid, "label": step["step_type"]})

        for ev in step.get("evidence") or []:
            eid = f"ev:{ev['id']}"
            if eid not in seen_ev:
                seen_ev.add(eid)
                nodes.append(
                    {
                        "id": eid,
                        "kind": "evidence",
                        "label": f"{ev['field']}={ev['value']}",
                        "status": "ok",
                        "meta": f"T{ev['trust_tier']} · {ev['source']}",
                    }
                )
            edges.append({"from": eid, "to": sid, "label": "observed"})

        for idx, alt in enumerate(rp.get("considered_alternatives") or []):
            aid = f"{sid}:alt:{idx}"
            nodes.append(
                {
                    "id": aid,
                    "kind": "alternative",
                    "label": str(alt.get("option", "alternative")),
                    "status": "warn",
                    "meta": str(alt.get("rejected_reason", alt.get("rejectedReason", ""))),
                }
            )
            edges.append({"from": sid, "to": aid, "label": "rejected"})

    if outcome:
        oid = f"outcome:{run_id}"
        nodes.append(
            {
                "id": oid,
                "kind": "outcome",
                "label": f"actual={outcome['actual']}",
                "status": "ok" if outcome["success"] else "blocked",
                "meta": f"brier={outcome['brier_error']}",
            }
        )
        if outcome.get("attributed_step_id"):
            edges.append(
                {
                    "from": oid,
                    "to": outcome["attributed_step_id"],
                    "label": f"blame:{outcome.get('attribution_reason')}",
                }
            )
        elif steps:
            edges.append({"from": steps[-1]["step_id"], "to": oid, "label": "result"})

    kuzu_info: dict[str, Any] = {"persisted": False}
    if kuzu_store is not None and kuzu_store._conn is not None:
        try:
            q = kuzu_store.run_readonly_cypher(
                "MATCH (r:RunNode {run_id: $rid})-[:HAS_STEP]->(s:StepNode) "
                "RETURN r.run_id AS run_id, count(s) AS step_count",
                params={"rid": run_id},
            )
            kuzu_info = {"persisted": bool(q["rows"]), "rows": q["rows"]}
        except Exception:
            kuzu_info = {"persisted": False}

    return {
        "run_id": run_id,
        "pack_id": run["pack_id"],
        "goal": run["goal"],
        "integrity": trace["integrity"],
        "dag": {"nodes": nodes, "edges": edges},
        "steps_summary": [
            {
                "step_id": s["step_id"],
                "step_index": s["step_index"],
                "action_name": s["action_name"],
                "verdict": s["verdict"],
                "rationale": (s.get("reasoning_path") or {}).get("rationale", ""),
                "considered_alternatives": (s.get("reasoning_path") or {}).get("considered_alternatives", []),
                "confidence": (s.get("confidence") or {}).get("final", 50),
                "conflicts": [c.get("flag") for c in (s.get("conflicts") or [])],
            }
            for s in steps
        ],
        "outcome": outcome,
        "kuzu_lineage": kuzu_info,
    }
