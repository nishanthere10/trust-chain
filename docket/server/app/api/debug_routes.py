"""Authenticated API for passive, generic AI execution traces."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.routes import _check_admin_token, get_db, problem
from app.domain.debug_trace import (
    append_events,
    complete_trace,
    create_trace,
    DebugTraceError,
    delete_trace,
    get_trace_page,
    list_traces,
    MAX_BATCH_EVENTS,
    MAX_TRACE_PAGE,
    verify_trace,
)

router = APIRouter(prefix="/api/v1/debug/traces", tags=["generic-debug-traces"])


class TraceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=120)
    app_name: str = Field(min_length=1, max_length=120)
    started_at: str = Field(min_length=1, max_length=64)
    content_mode: Literal["metadata_only", "opt_in"] = "metadata_only"
    metadata: dict[str, Any] = Field(default_factory=dict)


class TraceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=80)
    parent_event_id: str | None = Field(default=None, max_length=80)
    kind: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    status: Literal["started", "ok", "error", "skipped"]
    started_at: str = Field(min_length=1, max_length=64)
    ended_at: str | None = Field(default=None, max_length=64)
    duration_ms: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    provider: str | None = Field(default=None, max_length=120)
    model: str | None = Field(default=None, max_length=160)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    error: str | dict[str, Any] | None = None
    input: Any = None
    output: Any = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class TraceEventBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[TraceEvent] = Field(min_length=1, max_length=MAX_BATCH_EVENTS)


class TraceCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capture_status: Literal["complete", "partial", "failed"]


def _denied(request: Request):
    return _check_admin_token(request)


def _error(exc: DebugTraceError, request: Request):
    if exc.code == "TRACE_NOT_FOUND":
        status = 404
    elif exc.code.endswith("CONFLICT") or exc.code in ("TRACE_CLOSED", "EVENT_ID_CONFLICT"):
        status = 409
    elif exc.code in ("TRACE_EVENT_LIMIT", "EVENT_TOO_LARGE"):
        status = 413
    else:
        status = 422
    return problem(status, exc.code, exc.detail, request.url.path)


@router.post("", status_code=201)
def create_debug_trace(
    body: TraceCreateRequest,
    request: Request,
    idempotency_key: str = Header(
        alias="Idempotency-Key", min_length=1, max_length=80, pattern=r"^[\x21-\x7e]+$"
    ),
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        result, created = create_trace(conn, body.model_dump(exclude_none=True), idempotency_key)
    except DebugTraceError as exc:
        return _error(exc, request)
    return JSONResponse(result, status_code=201 if created else 200)


@router.post("/{trace_id}/events")
def append_debug_events(
    trace_id: str,
    body: TraceEventBatch,
    request: Request,
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        result = append_events(
            conn,
            trace_id,
            [event.model_dump(exclude_none=True) for event in body.events],
        )
    except DebugTraceError as exc:
        return _error(exc, request)
    return result


@router.post("/{trace_id}/complete")
def complete_debug_trace(
    trace_id: str,
    body: TraceCompletionRequest,
    request: Request,
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        return complete_trace(conn, trace_id, body.capture_status)
    except DebugTraceError as exc:
        return _error(exc, request)


@router.get("")
def list_debug_traces(
    request: Request,
    project_id: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=25, ge=1, le=MAX_TRACE_PAGE),
    cursor: str | None = Query(default=None, max_length=512),
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        return list_traces(conn, project_id, limit, cursor)
    except DebugTraceError as exc:
        return _error(exc, request)


@router.get("/{trace_id}")
def read_debug_trace(
    trace_id: str,
    request: Request,
    after_seq: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=MAX_TRACE_PAGE),
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        return get_trace_page(conn, trace_id, after_seq, limit)
    except DebugTraceError as exc:
        return _error(exc, request)


@router.get("/{trace_id}/export")
def export_debug_trace(
    trace_id: str,
    request: Request,
    after_seq: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=MAX_TRACE_PAGE),
    conn=Depends(get_db),
):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        return get_trace_page(conn, trace_id, after_seq, limit)
    except DebugTraceError as exc:
        return _error(exc, request)


@router.get("/{trace_id}/verify")
def verify_debug_trace(trace_id: str, request: Request, conn=Depends(get_db)):
    denied = _denied(request)
    if denied is not None:
        return denied
    try:
        return verify_trace(conn, trace_id)
    except DebugTraceError as exc:
        return _error(exc, request)


@router.delete("/{trace_id}", status_code=204)
def delete_debug_trace(trace_id: str, request: Request, conn=Depends(get_db)):
    denied = _denied(request)
    if denied is not None:
        return denied
    if not delete_trace(conn, trace_id):
        return problem(404, "TRACE_NOT_FOUND", f"No debug trace with id {trace_id}", request.url.path)
    return Response(status_code=204)
