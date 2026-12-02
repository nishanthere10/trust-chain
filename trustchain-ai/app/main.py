"""FastAPI entrypoint: health, API router, static viewer, error envelopes.

The retrieval index is built once at startup. A missing HMAC key or an absent
Ollama daemon never crashes startup (D14): the chain routes return
``500 HMAC_KEY_MISSING`` and the engine falls back to the template path.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse

from app.ai.ollama_client import MODEL as OLLAMA_MODEL
from app.ai.ollama_client import is_ollama_reachable
from app.ai.rag import RetrievalIndex
from app.api.routes import problem, router
from app.db import get_conn, init_db
from app.domain.trace import HmacKeyMissing

LOGGER = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
STATIC_DIR = Path(__file__).parent / "static"
SCHEMA_VERSION = "trustchain.v1"
MAX_BODY_BYTES = 65_536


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
app.include_router(router)


def _ist_now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


@app.middleware("http")
async def api_guard(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        length = request.headers.get("content-length")
        try:
            too_large = length is not None and int(length) > MAX_BODY_BYTES
        except ValueError:
            too_large = True
        if too_large:
            return problem(
                413,
                "VALIDATION_ERROR",
                "Request body exceeds 64 KB",
                request.url.path,
            )
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(HmacKeyMissing)
async def hmac_missing_handler(request: Request, exc: HmacKeyMissing):
    return problem(
        500, "HMAC_KEY_MISSING", "TRUSTCHAIN_HMAC_KEY is not configured", request.url.path
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    code = "VALIDATION_ERROR"
    if any("actual" in [str(part) for part in error.get("loc", ())] for error in exc.errors()):
        code = "ACTUAL_INVALID"
    return problem(422, code, "Request validation failed", request.url.path)


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    LOGGER.exception("unhandled error on %s", request.url.path)
    return problem(
        500, "INTERNAL_ERROR", "An internal error occurred", request.url.path
    )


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
