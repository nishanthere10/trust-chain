"""FastAPI entrypoint: health, decision run, and the static viewer.

The retrieval index is built once at startup. A missing HMAC key or an absent
Ollama daemon never crashes startup (D14): the engine falls back to the
deterministic template path.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.ai.full_pipeline import run_full_pipeline
from app.ai.ollama_client import MODEL as OLLAMA_MODEL
from app.ai.ollama_client import is_ollama_reachable
from app.ai.rag import RetrievalIndex
from app.db import get_conn, init_db

LOGGER = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
STATIC_DIR = Path(__file__).parent / "static"
SCHEMA_VERSION = "trustchain.v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    index = RetrievalIndex()
    try:
        index.build()
    except Exception as exc:  # corpus missing or unreadable; keep serving health
        LOGGER.warning("retrieval index build failed: %s", exc)
    app.state.index = index
    yield


app = FastAPI(title="TrustChain AI", version="0.1.0", lifespan=lifespan)


def _ist_now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


@app.get("/api/v1/health")
def health() -> dict:
    db_status = "ok"
    try:
        conn = get_conn()
        try:
            conn.execute("SELECT 1 FROM cases LIMIT 1").fetchone()
        finally:
            conn.close()
    except Exception:
        db_status = "error"

    index = getattr(app.state, "index", None)
    rag_mode = getattr(index, "mode", "not_built")

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "schema_version": SCHEMA_VERSION,
        "hmac_key_loaded": bool(os.environ.get("TRUSTCHAIN_HMAC_KEY")),
        "ollama": {"reachable": is_ollama_reachable(), "model": OLLAMA_MODEL},
        "rag_mode": rag_mode,
        "time": _ist_now_iso(),
    }


@app.get("/", response_class=FileResponse, include_in_schema=False)
def viewer() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "viewer.html",
        media_type="text/html; charset=utf-8",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


class DecisionRunRequest(BaseModel):
    case_id: str = Field(min_length=1)
    proposed_action: str = Field(min_length=1)
    context_time: str = Field(min_length=1)


@app.post("/api/v1/decisions/run")
async def run_decision(body: DecisionRunRequest) -> dict:
    """Run stages 1–6. Trace writing lands in Phase 4."""
    # PHASE 4: persist the trace and return trace_id/hash
    index = getattr(app.state, "index", None)
    if index is None:
        raise HTTPException(status_code=503, detail="retrieval index not ready")

    conn = get_conn()
    try:
        result = await run_full_pipeline(
            body.case_id, body.proposed_action, body.context_time, conn, index
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except KeyError as exc:
        detail = exc.args[0] if exc.args else "CASE_NOT_FOUND"
        raise HTTPException(status_code=404, detail=detail) from exc
    finally:
        conn.close()

    det = result.det
    return {
        "case_id": body.case_id,
        "proposed_action": body.proposed_action,
        "context_time": body.context_time,
        "route": result.route,
        "final_action": result.final_action,
        "conflict_count": len(det.conflicts),
        "conflicts": [asdict(conflict) for conflict in det.conflicts],
        "scorer": asdict(det.scorer),
        "confidence": asdict(det.confidence),
        "mask": asdict(det.mask),
        "policy": {
            "proposed_action": body.proposed_action,
            "blocked": det.mask.blocked,
            "final_action": det.mask.final_action,
            "rule_ids": det.mask.rule_ids,
            "scheduled_for": det.mask.scheduled_for,
            "citation_gate_passed": result.gate.passed,
        },
        "citation_gate_passed": result.gate.passed,
        "citation_gate_result": result.gate.result,
        "reasoning": {
            "retrieval": asdict(result.retrieval),
            "cited_rules": result.draft.cited_rule_ids,
            "gate_result": result.gate.result,
            "refusal_rule_ids": result.gate.refusal_rule_ids,
            "message_text": result.draft.message_text,
            "llm_summary": result.draft.reasoning_summary,
        },
        "telemetry": {
            "model": result.model,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "e2e_ms": round(result.e2e_ms, 3),
        },
        "e2e_ms": round(result.e2e_ms, 3),
    }
