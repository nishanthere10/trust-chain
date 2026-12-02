"""All API routes except health and the viewer (api-design.md §3–§9)."""
from __future__ import annotations

import json
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.ai.full_pipeline import run_full_pipeline
from app.db import get_conn
from app.domain.confidence import final_confidence
from app.domain.outcomes import (
    AlreadyRecorded,
    NoPrediction,
    read_calibration,
    record_outcome,
)
from app.domain.trace import (
    ANCHOR_ID,
    append_trace,
    get_hmac_key,
    get_trace,
    verify_chain,
)

router = APIRouter(prefix="/api/v1")

HTTP_TITLES = {
    400: "Bad Request",
    404: "Not Found",
    409: "Conflict",
    413: "Payload Too Large",
    422: "Unprocessable Entity",
    500: "Internal Server Error",
    503: "Service Unavailable",
}


def problem(status: int, code: str, detail: str, instance: str) -> JSONResponse:
    """RFC 9457-style error envelope (api-design §1)."""
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": HTTP_TITLES.get(status, "Error"),
            "status": status,
            "detail": detail,
            "code": code,
            "instance": instance,
        },
    )


def get_db():
    conn = get_conn()
    try:
        yield conn
    finally:
        conn.close()


class DecisionRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1, max_length=64)
    proposed_action: Literal[
        "outbound_call",
        "whatsapp_message",
        "sms",
        "in_person_visit",
        "demand_notice",
    ]
    context_time: str = Field(min_length=1)


class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(min_length=1, max_length=64)
    actual: Literal["paid", "no_response", "promise_broken", "dispute_upheld"]
    notes: str | None = Field(default=None, max_length=500)


@router.post("/decisions/run")
async def run_decision(
    body: DecisionRunRequest, request: Request, conn=Depends(get_db)
):
    """Stages 1–6, then one signed trace block. Never idempotent."""
    get_hmac_key()  # fail fast with 500 HMAC_KEY_MISSING before doing work
    index = getattr(request.app.state, "index", None)
    if index is None:
        return problem(
            503, "INTERNAL_ERROR", "retrieval index not ready", request.url.path
        )

    try:
        full = await run_full_pipeline(
            body.case_id, body.proposed_action, body.context_time, conn, index
        )
        trace_id = append_trace(
            conn,
            full.det.graph.case,
            full.det,
            full.retrieval,
            full.draft,
            full.gate,
            {
                "e2e_ms": full.e2e_ms,
                "model": full.model,
                "prompt_tokens": full.prompt_tokens,
                "completion_tokens": full.completion_tokens,
            },
        )
    except KeyError:
        return problem(
            404,
            "CASE_NOT_FOUND",
            f"No case with id {body.case_id}",
            request.url.path,
        )
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)

    det = full.det
    final = final_confidence(det.confidence.prior, det.confidence.posterior)
    return {
        "trace_id": trace_id,
        "case_id": body.case_id,
        "blocked": det.mask.blocked,
        "route": det.confidence.route,
        "confidence": {
            "prior": det.confidence.prior,
            "posterior": det.confidence.posterior,
            "final": final,
            "band": det.confidence.band,
        },
        "conflict_count": len(det.conflicts),
        "policy": {
            "blocked": det.mask.blocked,
            "final_action": det.final_action,
            "scheduled_for": det.mask.scheduled_for,
            "rule_ids": det.mask.rule_ids,
        },
        "citation_gate_passed": full.gate.passed,
        "citation_gate_result": full.gate.result,
        "e2e_ms": round(full.e2e_ms, 3),
        "trace_url": f"/api/v1/trace/{trace_id}.json",
    }


@router.get("/trace/{trace_id}.json")
def export_trace(trace_id: str, request: Request, conn=Depends(get_db)):
    try:
        payload = get_trace(conn, trace_id)
    except KeyError:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {trace_id}",
            request.url.path,
        )
    return JSONResponse(content=payload, media_type="application/json")


@router.get("/trace/{trace_id}/verify")
def verify_trace(trace_id: str, request: Request, conn=Depends(get_db)):
    exists = conn.execute(
        "SELECT 1 FROM traces WHERE trace_id = ? AND trace_id != ?",
        (trace_id, ANCHOR_ID),
    ).fetchone()
    if not exists:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {trace_id}",
            request.url.path,
        )
    return verify_chain(conn, trace_id=trace_id)


@router.post("/outcomes")
def create_outcome(body: OutcomeRequest, request: Request, conn=Depends(get_db)):
    get_hmac_key()  # the outcome path is part of the chain-touching surface
    try:
        return record_outcome(conn, body.trace_id, body.actual, body.notes)
    except KeyError:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {body.trace_id}",
            request.url.path,
        )
    except NoPrediction:
        return problem(
            409,
            "NO_PREDICTION",
            "This trace has no forecast to score (human review).",
            request.url.path,
        )
    except AlreadyRecorded:
        return problem(
            409,
            "OUTCOME_ALREADY_RECORDED",
            f"An outcome already exists for {body.trace_id}",
            request.url.path,
        )


@router.get("/calibration")
def calibration(conn=Depends(get_db)):
    return read_calibration(conn)


@router.get("/cases/{case_id}")
def get_case(case_id: str, request: Request, conn=Depends(get_db)):
    row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if row is None:
        return problem(
            404,
            "CASE_NOT_FOUND",
            f"No case with id {case_id}",
            request.url.path,
        )

    evidence = [
        {
            "id": item["id"],
            "field": item["field"],
            "value": json.loads(item["value_json"]),
            "source": item["source"],
            "trust_tier": int(item["trust_tier"]),
            "ts": item["ts"],
            "is_verified": bool(item["is_verified"]),
        }
        for item in conn.execute(
            "SELECT * FROM evidence_items WHERE case_id = ? "
            "ORDER BY trust_tier ASC, ts ASC, id ASC",
            (case_id,),
        )
    ]

    consent = [
        {
            "id": item["id"],
            "purpose": item["purpose"],
            "channel": item["channel"],
            "granted": bool(item["granted"]),
            "granted_at": item["granted_at"],
            "expires_at": item["expires_at"],
        }
        for item in conn.execute(
            "SELECT * FROM consent_ledger WHERE case_id = ? "
            "ORDER BY created_at DESC, id DESC",
            (case_id,),
        )
    ]

    latest_trace = conn.execute(
        "SELECT trace_id FROM traces WHERE case_id = ? AND trace_id != ? "
        "ORDER BY seq DESC LIMIT 1",
        (case_id, ANCHOR_ID),
    ).fetchone()
    latest_outcome = conn.execute(
        "SELECT actual, brier_error FROM outcomes WHERE case_id = ? "
        "ORDER BY recorded_at DESC, id DESC LIMIT 1",
        (case_id,),
    ).fetchone()

    return {
        "case": {
            "id": row["id"],
            "borrower_id": row["borrower_id"],
            "display_name": row["display_name"],
            "persona": row["persona"],
            "domain": row["domain"],
            "loan_type": row["loan_type"],
            "outstanding_paise": int(row["outstanding_paise"]),
            "overdue_paise": int(row["overdue_paise"]),
            "missed_emis": int(row["missed_emis"]),
            "dpd": int(row["dpd"]),
            "dnd": bool(row["dnd"]),
            "grievance_status": row["grievance_status"],
            "crm_status": row["crm_status"],
            "data_label": row["data_label"],
            "created_at": row["created_at"],
        },
        "evidence": evidence,
        "consent": consent,
        "latest_trace_id": latest_trace["trace_id"] if latest_trace else None,
        "latest_outcome": (
            {
                "actual": latest_outcome["actual"],
                "brier_error": latest_outcome["brier_error"],
            }
            if latest_outcome
            else None
        ),
    }
