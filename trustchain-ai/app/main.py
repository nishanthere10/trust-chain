"""FastAPI entrypoint: health endpoint + static viewer.

The retrieval index is built lazily in Phase 3; until then ``rag_mode`` is
``not_built``. A missing HMAC key is reported by /health but never crashes
startup (D14).
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.db import get_conn, init_db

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
