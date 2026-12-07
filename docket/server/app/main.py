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
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.ai.ollama_client import MODEL as OLLAMA_MODEL
from app.ai.ollama_client import cloud_model_name, cloud_provider_name, is_cloud_configured, is_ollama_reachable
from app.ai.providers import available_providers
from app.ai.rag import RetrievalIndex
from app.api.debug_routes import router as debug_router
from app.api.routes import _check_admin_token, problem, router
from app.db import get_conn, init_db
from app.domain import debug_trace
from app.domain.graph_store import KUZU_PATH, KuzuGraphStore
from app.domain.trace import HmacKeyMissing
from app.mcp.server import build_mcp_server, set_shared_runtime

LOGGER = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
SERVER_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_ROOT.parent.parent
DOCS_DIR = REPO_ROOT / "docs"
SITE_DIR = REPO_ROOT / "apps" / "trustchain-site"
LEGACY_ENV_PATH = SERVER_ROOT.parent.parent / "trustchain-ai" / ".env"
STATIC_DIR = Path(__file__).parent / "static"
SCHEMA_VERSION = "trustchain.v1"
MAX_BODY_BYTES = 65_536


class ApiBodyLimitMiddleware:
    """Bound API request bodies by received bytes, including chunked requests."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not scope.get("path", "").startswith("/api/"):
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        length = request.headers.get("content-length")
        try:
            declared_too_large = length is not None and int(length) > self.max_bytes
        except ValueError:
            declared_too_large = True
        if declared_too_large:
            await self._reject(scope, receive, send, request)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                await self._reject(scope, receive, send, request)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        sent = False

        async def replay_receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)

    async def _reject(self, scope, receive, send, request: Request) -> None:
        path = scope.get("path", "")
        prefix = "/api/v1/debug/traces/"
        suffix = "/events"
        if path.startswith(prefix) and path.endswith(suffix):
            trace_id = path[len(prefix) : -len(suffix)].strip("/")
            if trace_id and "/" not in trace_id and _check_admin_token(request) is None:
                conn = get_conn()
                try:
                    debug_trace.mark_trace_partial(conn, trace_id)
                except Exception:
                    LOGGER.warning("Unable to mark oversized debug trace partial")
                finally:
                    conn.close()
        response = problem(413, "VALIDATION_ERROR", "Request body exceeds 64 KB", path)
        response.headers["Cache-Control"] = "no-store"
        await response(scope, receive, send)


def _load_dotenv_if_not_testing() -> None:
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    repo_cwds = (SERVER_ROOT.resolve(), SERVER_ROOT.parent.resolve(), SERVER_ROOT.parent.parent.resolve())
    env_paths = [Path.cwd() / ".env", SERVER_ROOT / ".env"]
    if Path.cwd().resolve() in repo_cwds:
        env_paths.append(LEGACY_ENV_PATH)
    for env_path in env_paths:
        if not env_path.is_file():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value and key not in os.environ:
                os.environ[key] = value


@asynccontextmanager
async def lifespan(app: FastAPI):
    _load_dotenv_if_not_testing()
    init_db()
    index = RetrievalIndex()
    try:
        index.build()
    except Exception as exc:  # corpus missing or unreadable; keep serving health
        LOGGER.warning("retrieval index build failed: %s", exc)
    app.state.index = index

    kuzu_target = ":memory:" if "PYTEST_CURRENT_TEST" in os.environ else KUZU_PATH
    graph = KuzuGraphStore(db_path=kuzu_target)
    if graph.init() and index.rules:
        graph.sync_rules(index.rules)
    app.state.graph = graph
    set_shared_runtime(index, graph)

    mcp_instance = build_mcp_server()
    mcp_http = mcp_instance.streamable_http_app()
    app.state.mcp_http_app = mcp_http

    try:
        async with mcp_instance.session_manager.run():
            yield
    finally:
        app.state.mcp_http_app = None
        set_shared_runtime(None, None)
        graph.close()
        index.close()


app = FastAPI(title="TrustChain AI", version="0.2.0", lifespan=lifespan)
app.include_router(router)
app.include_router(debug_router)
app.add_middleware(ApiBodyLimitMiddleware, max_bytes=MAX_BODY_BYTES)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if SITE_DIR.is_dir():
    app.mount("/apps/trustchain-site", StaticFiles(directory=str(SITE_DIR)), name="site_assets_root")
    app.mount("/site/apps/trustchain-site", StaticFiles(directory=str(SITE_DIR)), name="site_assets")
if DOCS_DIR.is_dir():
    app.mount("/docs", StaticFiles(directory=str(DOCS_DIR), html=True), name="site_docs_root")
    app.mount("/site/docs", StaticFiles(directory=str(DOCS_DIR), html=True), name="site_docs")
if (REPO_ROOT / "index.html").is_file():
    @app.get("/site/", include_in_schema=False)
    def site_home():
        return FileResponse(REPO_ROOT / "index.html")
for _doc_rel in (
    "trustchain/packages/sdk-ts/README.md",
    "trustchain/packages/sdk-py/README.md",
    "apps/rbi-rag-chatbot/README.md",
    "examples/rbi-decision-agent/README.md",
):
    _doc_file = REPO_ROOT / _doc_rel
    if _doc_file.is_file():
        def _make_doc_route(target: Path = _doc_file):
            def _serve_doc():
                return FileResponse(target, media_type="text/markdown; charset=utf-8")
            return _serve_doc
        _doc_handler = _make_doc_route()
        app.get(f"/{_doc_rel}", include_in_schema=False)(_doc_handler)
        app.get(f"/site/{_doc_rel}", include_in_schema=False)(_doc_handler)


async def _mcp_asgi_mount(scope, receive, send):
    if scope.get("type") == "http":
        denied = _check_admin_token(Request(scope))
        if denied is not None:
            await denied(scope, receive, send)
            return
    target = getattr(app.state, "mcp_http_app", None)
    if target is None:
        resp = problem(503, "INTERNAL_ERROR", "MCP server not initialized", "/mcp")
        await resp(scope, receive, send)
        return
    await target(scope, receive, send)


app.mount("/mcp", _mcp_asgi_mount)


def _ist_now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


@app.middleware("http")
async def api_guard(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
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
    graph = getattr(app.state, "graph", None)
    kuzu_stats = graph.stats() if graph is not None else None

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "schema_version": SCHEMA_VERSION,
        "hmac_key_loaded": bool(os.environ.get("TRUSTCHAIN_HMAC_KEY")),
        "ollama": {"reachable": is_ollama_reachable(), "model": OLLAMA_MODEL},
        "cloud_llm": {
            "configured": is_cloud_configured(),
            "provider": cloud_provider_name(),
            "model": cloud_model_name(),
        },
        "providers": available_providers(),
        "rag_mode": rag_mode,
        "kuzu_graph": kuzu_stats,
        "time": _ist_now_iso(),
    }


def _is_site_only() -> bool:
    return os.environ.get("DOCKET_SITE_ONLY", "").strip().lower() in ("1", "true", "yes")


def _viewer_response():
    if _is_site_only():
        return RedirectResponse(url="/", status_code=307)
    return FileResponse(
        STATIC_DIR / "viewer.html",
        media_type="text/html; charset=utf-8",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


@app.get("/", response_class=FileResponse, include_in_schema=False)
def root_page(request: Request, view: str | None = None, trace: str | None = None):
    # Deep trace/workbench links (?view=... or ?trace=...) open the viewer directly unless site-only mode is active.
    if (view is not None or trace is not None) and not _is_site_only():
        return _viewer_response()
    # Legacy deep links (?case=..., ?tab=..., ?decision_trace=..., ...) must keep
    # resolving to the viewer (locked route contract), not the landing page.
    legacy_keys = ("case", "tab", "action", "time", "redteam", "decision_trace", "run", "pack", "project_id")
    if not _is_site_only() and any(key in request.query_params for key in legacy_keys):
        return _viewer_response()
    landing = REPO_ROOT / "index.html"
    if landing.is_file():
        return FileResponse(landing, media_type="text/html; charset=utf-8")
    return _viewer_response()


for _wb_route in ("/workbench", "/traces", "/decisions", "/runs", "/calibration", "/connect"):
    app.get(_wb_route, response_class=FileResponse, include_in_schema=False)(_viewer_response)
