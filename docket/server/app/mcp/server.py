"""Official MCP Server for TrustChain AI (stdio + Streamable HTTP).

Exposes domain-agnostic, model-agnostic tools and resources so any AI agent
can record observations, run pre-execution policy & conflict gates, commit
HMAC-signed reasoning steps with rejected alternatives, record outcomes, and
verify/explain its own decision lineage.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from app.ai.rag import RetrievalIndex
from app.db import get_conn, init_db
from app.domain.agent_trace import (
    commit_agent_step,
    evaluate_step_action,
    get_run_trace,
    record_run_outcome,
    record_step_evidence,
    start_run,
    verify_agent_chain,
)
from app.domain.graph_store import KUZU_PATH, KuzuGraphStore, explain_run
from app.domain.outcomes import read_calibration
from app.domain.packs import PACK_REGISTRY
from app.mcp import agent_tools

LOGGER = logging.getLogger(__name__)

_extra_hosts = [
    h.strip()
    for h in os.environ.get("TRUSTCHAIN_MCP_ALLOWED_HOSTS", "").split(",")
    if h.strip()
]

_SHARED_INDEX: RetrievalIndex | None = None
_SHARED_GRAPH: KuzuGraphStore | None = None


def set_shared_runtime(index: RetrievalIndex | None, graph: KuzuGraphStore | None) -> None:
    """Attach FastAPI's already-warmed retrieval index and Kuzu graph store."""
    global _SHARED_INDEX, _SHARED_GRAPH
    _SHARED_INDEX = index
    _SHARED_GRAPH = graph


def _get_index() -> RetrievalIndex:
    global _SHARED_INDEX
    if _SHARED_INDEX is None:
        idx = RetrievalIndex()
        try:
            idx.build()
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.warning("MCP retrieval index build fallback: %s", exc)
        _SHARED_INDEX = idx
    return _SHARED_INDEX


def _get_graph() -> KuzuGraphStore | None:
    global _SHARED_GRAPH
    if _SHARED_GRAPH is None:
        store = KuzuGraphStore(db_path=KUZU_PATH)
        if store.init():
            _SHARED_GRAPH = store
        else:
            return None
    return _SHARED_GRAPH


_INITIALIZED_DB_PATHS: set[str] = set()


def _ensure_db():
    import json
    from pathlib import Path

    from app import db as app_db
    from app.cli import ensure_dev_hmac_key

    db_path = str(app_db.DB_PATH.resolve())
    if db_path not in _INITIALIZED_DB_PATHS:
        trust_dir = Path.cwd() / ".trustchain"
        ensure_dev_hmac_key(trust_dir)
        pack_file = trust_dir / "pack.json"
        if pack_file.is_file():
            try:
                raw = json.loads(pack_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and raw.get("pack_id"):
                    PACK_REGISTRY.register(raw, allow_builtin_overwrite=False)
            except Exception as exc:  # pragma: no cover - defensive
                LOGGER.debug("mcp local pack skipped: %s", exc)
        init_db()
        _INITIALIZED_DB_PATHS.add(db_path)
    return get_conn()


def trustchain_list_packs() -> dict[str, Any]:
    """List available domain/policy packs and their rule summaries."""
    packs = [
        {
            "pack_id": p.pack_id,
            "version": p.version,
            "description": p.description,
            "required_fields": list(p.required_fields),
            "rule_count": len(p.rules),
        }
        for p in PACK_REGISTRY.list_packs()
    ]
    return {"packs": packs, "count": len(packs)}


def trustchain_start_run(
    goal: str,
    project_id: str = "default",
    pack_id: str = "generic_agent",
    model: str | None = None,
    provider: str | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Start a tracked multi-step agent run bound to a project and DomainPack."""
    conn = _ensure_db()
    try:
        return start_run(
            conn,
            goal=goal,
            project_id=project_id,
            pack_id=pack_id,
            model=model,
            provider=provider,
            run_id=run_id,
        )
    finally:
        conn.close()


def trustchain_record_evidence(
    run_id: str,
    observations: list[dict[str, Any]],
    step_id: str | None = None,
) -> dict[str, Any]:
    """Attach typed observations with source and trust_tier (1..4) to an active run."""
    conn = _ensure_db()
    try:
        saved = record_step_evidence(conn, run_id, observations, step_id=step_id)
        return {"run_id": run_id, "recorded": len(saved), "evidence": saved}
    finally:
        conn.close()


def trustchain_evaluate_action(
    run_id: str,
    proposed_action: str,
    reasoning: str = "",
    draft_text: str = "",
    cited_rules: list[str] | None = None,
    extra_observations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Pre-execution gate: check conflicts, confidence, policy mask, and rule grounding."""
    conn = _ensure_db()
    try:
        return evaluate_step_action(
            conn,
            run_id,
            proposed_action,
            reasoning=reasoning,
            draft_text=draft_text,
            cited_rules=cited_rules,
            extra_observations=extra_observations,
            index=_get_index(),
        )
    finally:
        conn.close()


def trustchain_commit_step(
    run_id: str,
    action_name: str,
    step_type: str = "tool_call",
    input_data: Any = None,
    output_data: Any = None,
    reasoning: str = "",
    alternatives_considered: list[dict[str, Any]] | None = None,
    cited_rules: list[str] | None = None,
    observations: list[dict[str, Any]] | None = None,
    telemetry: dict[str, Any] | None = None,
    parent_step_id: str | None = None,
) -> dict[str, Any]:
    """Commit one HMAC-signed step with rationale, rejected alternatives, and lineage."""
    conn = _ensure_db()
    try:
        res = commit_agent_step(
            conn,
            run_id=run_id,
            step_type=step_type,
            action_name=action_name,
            input_data=input_data,
            output_data=output_data,
            reasoning=reasoning,
            alternatives_considered=alternatives_considered,
            cited_rules=cited_rules,
            observations=observations,
            telemetry=telemetry,
            parent_step_id=parent_step_id,
            index=_get_index(),
        )
        graph = _get_graph()
        if graph is not None:
            try:
                full = get_run_trace(conn, run_id)
                step_obj = next((s for s in full["steps"] if s["step_id"] == res["step_id"]), None)
                if step_obj is not None:
                    graph.project_agent_step(full["run"], step_obj)
            except Exception as exc:  # pragma: no cover - defensive
                LOGGER.warning("MCP kuzu step projection skipped: %s", exc)
        return res
    finally:
        conn.close()


def trustchain_record_outcome(
    run_id: str,
    actual: str,
    success: bool | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Record ground-truth outcome, update Beta-Binomial calibration, and attribute errors."""
    conn = _ensure_db()
    try:
        out = record_run_outcome(conn, run_id, actual, success=success, notes=notes)
        graph = _get_graph()
        if graph is not None:
            try:
                graph.project_run_outcome(
                    run_id,
                    "completed" if out["success"] else "failed",
                    out.get("attributed_step_id"),
                    out.get("attribution_reason"),
                )
            except Exception as exc:  # pragma: no cover - defensive
                LOGGER.warning("MCP kuzu outcome projection skipped: %s", exc)
        return out
    finally:
        conn.close()


def trustchain_explain_run(run_id: str) -> dict[str, Any]:
    """Explain why an agent run took each step (DAG, alternatives, confidence, blame)."""
    conn = _ensure_db()
    try:
        return explain_run(conn, run_id, _get_graph())
    finally:
        conn.close()


def trustchain_verify_chain(run_id: str | None = None) -> dict[str, Any]:
    """Verify the tamper-evident HMAC-SHA256 step ledger and __agent_head__ anchor."""
    conn = _ensure_db()
    try:
        return verify_agent_chain(conn, run_id=run_id)
    finally:
        conn.close()


def resource_packs() -> str:
    import json

    return json.dumps([p.to_dict() for p in PACK_REGISTRY.list_packs()], indent=2)


def resource_run(run_id: str) -> str:
    import json

    conn = _ensure_db()
    try:
        return json.dumps(get_run_trace(conn, run_id), indent=2)
    finally:
        conn.close()


def resource_calibration() -> str:
    import json

    conn = _ensure_db()
    try:
        return json.dumps(read_calibration(conn), indent=2)
    finally:
        conn.close()


def resource_agent_guide() -> str:
    """Read the canonical, fixed-path developer guide for connected agents."""
    from pathlib import Path

    guide_path = Path(__file__).resolve().with_name("agent-guide.md")
    return guide_path.read_text(encoding="utf-8")


def build_mcp_server() -> FastMCP:
    """Create a fresh FastMCP instance with all TrustChain tools and resources."""
    server = FastMCP(
        "trustchain-ai",
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[
                "127.0.0.1:*",
                "localhost:*",
                "[::1]:*",
                "testserver",
                "testserver:*",
                *_extra_hosts,
            ],
        ),
    )
    # Core decision-tracing tools
    for tool_fn in (
        trustchain_list_packs,
        trustchain_start_run,
        trustchain_record_evidence,
        trustchain_evaluate_action,
        trustchain_commit_step,
        trustchain_record_outcome,
        trustchain_explain_run,
        trustchain_verify_chain,
    ):
        server.tool()(tool_fn)
    
    # Agent Control Plane tools (coding agent self-audit)
    for agent_tool_fn in (
        agent_tools.evaluate_action,
        agent_tools.read_trace,
        agent_tools.explain_decision,
        agent_tools.check_dependencies,
        agent_tools.estimate_risk,
        agent_tools.detect_anti_patterns,
    ):
        server.tool()(agent_tool_fn)
    
    server.resource("trustchain://packs")(resource_packs)
    server.resource("trustchain://runs/{run_id}")(resource_run)
    server.resource("trustchain://calibration")(resource_calibration)
    server.resource("trustchain://docs/agent-guide")(resource_agent_guide)
    return server


mcp = build_mcp_server()
