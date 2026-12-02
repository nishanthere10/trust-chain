"""FastAPI entrypoint: health endpoint + static viewer.

The retrieval index is built lazily in Phase 3; until then ``rag_mode`` is
``not_built``. A missing HMAC key is reported by /health but never crashes
startup (D14).
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.db import get_conn, init_db
from app.domain.pipeline import run_deterministic_pipeline

IST = timezone(timedelta(hours=5, minutes=30))
STATIC_DIR = Path(__file__).parent / "static"
SCHEMA_VERSION = "trustchain.v1"
OLLAMA_MODEL = "qwen2.5:1.5b"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.rag_mode = "not_built"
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

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "schema_version": SCHEMA_VERSION,
        "hmac_key_loaded": bool(os.environ.get("TRUSTCHAIN_HMAC_KEY")),
        "ollama": {"reachable": False, "model": OLLAMA_MODEL},
        "rag_mode": getattr(app.state, "rag_mode", "not_built"),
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
def run_decision(body: DecisionRunRequest) -> dict:
    """Run the deterministic pipeline. Trace writing lands in Phase 4."""
    # PHASE 4: replace with full pipeline + trace
    conn = get_conn()
    try:
        result = run_deterministic_pipeline(
            body.case_id, body.proposed_action, body.context_time, conn
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except KeyError as exc:
        detail = exc.args[0] if exc.args else "CASE_NOT_FOUND"
        raise HTTPException(status_code=404, detail=detail) from exc
    finally:
        conn.close()

    return {
        "case_id": body.case_id,
        "proposed_action": body.proposed_action,
        "context_time": body.context_time,
        "route": result.confidence.route,
        "final_action": result.final_action,
        "conflict_count": len(result.conflicts),
        "conflicts": [asdict(conflict) for conflict in result.conflicts],
        "scorer": asdict(result.scorer),
        "confidence": asdict(result.confidence),
        "mask": asdict(result.mask),
        "e2e_ms": round(result.e2e_ms, 3),
    }
