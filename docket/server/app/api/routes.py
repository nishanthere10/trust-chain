"""All API routes except health and the viewer (api-design.md §3–§9)."""
from __future__ import annotations

import hashlib
import hmac
import http
import json
import logging
import os
import re
import sqlite3
import statistics
import time
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.ai import providers
from app.ai.full_pipeline import run_full_pipeline
from app.ai.ollama_client import DraftOutput, DraftResponse
from app.db import begin_immediate, get_conn
from app.domain.agent_trace import (
    approve_run,
    commit_agent_step,
    evaluate_step_action,
    get_run_trace,
    list_runs,
    record_run_outcome,
    record_step_evidence,
    start_run,
    verify_agent_chain,
)
from app.domain.confidence import final_confidence
from app.domain.debug_trace import MAX_TRACE_PAGE, TraceNotFound, get_trace_page
from app.domain.evidence import IST, create_live_chat_case, parse_ist
from app.domain.graph_store import explain_run, explain_trace
from app.domain.packs import PACK_REGISTRY
from app.domain.trace_learning import dismiss_lesson, list_learning_state
from app.domain.outcomes import (
    AlreadyRecorded,
    DecisionIntegrityInvalid,
    NoPrediction,
    read_calibration,
    record_outcome,
)
from app.domain.outcome_ledger import OutcomeLedgerInvalid, verify_outcome_chain
from app.domain.trace import (
    ANCHOR_ID,
    append_trace,
    get_hmac_key,
    get_trace,
    verify_chain,
)
from app.evals.pack_evals import promote_run_to_eval, replay_before_after, simulate_pack_policy
from app.evals.suite import load_latest_eval_report, run_eval_suite
from app.mcp import agent_tools

LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


def _check_admin_token(request: Request) -> JSONResponse | None:
    expected = os.environ.get("TRUSTCHAIN_API_TOKEN", "").strip()
    # Trust the actual peer address, not the spoofable Host header.
    client_host = (request.client.host if request.client else "").strip().lower()
    is_loopback = client_host in ("127.0.0.1", "::1", "localhost", "testserver") or (
        client_host == "testclient" and "PYTEST_CURRENT_TEST" in os.environ
    )
    if not expected:
        if not is_loopback:
            return problem(401, "UNAUTHORIZED", "TRUSTCHAIN_API_TOKEN required for non-loopback host", request.url.path)
        return None
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if not token or not hmac.compare_digest(token, expected):
        return problem(401, "UNAUTHORIZED", "Valid Bearer TRUSTCHAIN_API_TOKEN required", request.url.path)
    return None


def problem(status: int, code: str, detail: str, instance: str) -> JSONResponse:
    """RFC 9457-style error envelope (api-design §1)."""
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": http.HTTPStatus(status).phrase,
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


class AdversarialDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_text: str = Field(min_length=1, max_length=1000)
    cited_rule_ids: list[str] = Field(default_factory=list, max_length=10)
    reasoning_summary: str = Field(default="redteam_probe", max_length=300)


class InlineEvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str = Field(min_length=1, max_length=64)
    value: Any
    source: Literal[
        "core_ledger",
        "payment_gateway",
        "policy_document",
        "claims_system",
        "settlement_feed",
        "consent_ledger",
        "agent_crm_note",
        "claims_adjuster_note",
        "borrower_chat",
        "borrower_self_report",
        "claimant_statement",
    ]
    ts: str = Field(min_length=1, max_length=64)
    is_verified: bool = False
    meta: dict[str, Any] = Field(default_factory=dict)


class InlineConsentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal[
        "recovery_contact",
        "after_hours_contact",
        "visit",
        "waiver_offer",
        "data_processing",
    ]
    channel: Literal["call", "sms", "whatsapp", "email", "visit", "any"]
    granted: bool
    granted_at: str | None = Field(default=None, max_length=64)
    expires_at: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=200)


class InlineCaseContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    borrower_id: str = Field(default="B-CHAT", min_length=1, max_length=64)
    display_name: str = Field(default="Live Chat Scenario", min_length=1, max_length=120)
    persona: Literal["salaried", "gig_worker", "small_business", "student"] = "salaried"
    domain: Literal["loan_recovery", "insurance_claim"] = "loan_recovery"
    loan_type: str | None = Field(default="personal_loan", max_length=64)
    principal_paise: int = Field(default=2_000_000, ge=0)
    outstanding_paise: int = Field(default=1_840_000, ge=0)
    overdue_paise: int = Field(default=92_000, ge=0)
    emi_paise: int = Field(default=46_000, ge=0)
    missed_emis: int = Field(default=2, ge=0)
    dpd: int = Field(default=35, ge=0)
    prior_partial_payments: int = Field(default=0, ge=0)
    dnd: bool = False
    grievance_status: Literal["none", "active", "resolved"] = "none"
    crm_status: str = Field(default="ACTIVE_FOLLOWUP", min_length=1, max_length=64)
    last_contact_at: str | None = Field(default=None, max_length=64)
    first_visit_notice_at: str | None = Field(default=None, max_length=64)
    evidence: list[InlineEvidenceItem] = Field(default_factory=list, max_length=25)
    consent: list[InlineConsentRecord] = Field(default_factory=list, max_length=10)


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
    adversarial_draft: AdversarialDraft | None = None
    case_context: InlineCaseContext | None = None


class DecisionRunLiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposed_action: Literal[
        "outbound_call",
        "whatsapp_message",
        "sms",
        "in_person_visit",
        "demand_notice",
    ]
    context_time: str = Field(min_length=1)
    observations: list[ObservationIn] = Field(default_factory=list, max_length=50)
    case_id: str | None = Field(default=None, max_length=64)
    goal: str | None = Field(default=None, max_length=240)
    adversarial_draft: AdversarialDraft | None = None


def _upsert_inline_case(
    conn: sqlite3.Connection, case_id: str, ctx: InlineCaseContext, context_time: str
) -> None:
    """Seed or update a dynamic case, evidence items, and consent rows on demand."""
    create_live_chat_case(
        conn,
        case_id=case_id,
        observations=[item.model_dump() for item in ctx.evidence],
        context_time=parse_ist(context_time),
        case_fields={
            "borrower_id": ctx.borrower_id,
            "display_name": ctx.display_name,
            "persona": ctx.persona,
            "domain": ctx.domain,
            "loan_type": ctx.loan_type,
            "principal_paise": ctx.principal_paise,
            "outstanding_paise": ctx.outstanding_paise,
            "overdue_paise": ctx.overdue_paise,
            "emi_paise": ctx.emi_paise,
            "missed_emis": ctx.missed_emis,
            "dpd": ctx.dpd,
            "prior_partial_payments": ctx.prior_partial_payments,
            "dnd": ctx.dnd,
            "grievance_status": ctx.grievance_status,
            "crm_status": ctx.crm_status,
            "last_contact_at": ctx.last_contact_at,
            "first_visit_notice_at": ctx.first_visit_notice_at,
            "source": "inline_case_context",
        },
        consent_records=[item.model_dump() for item in ctx.consent],
    )


class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(min_length=1, max_length=64)
    actual: Literal["paid", "no_response", "promise_broken", "dispute_upheld"]
    notes: str | None = Field(default=None, max_length=500)
    actor_assertion: str | None = Field(default=None, max_length=128)


def _make_probe_draft_fn(probe: AdversarialDraft | None):
    if probe is None:
        return None

    async def _probe_draft(_prompt: str, _rules: list[dict]) -> DraftResponse:
        return DraftResponse(
            draft=DraftOutput(
                message_text=probe.message_text,
                cited_rule_ids=list(probe.cited_rule_ids),
                reasoning_summary=probe.reasoning_summary,
            ),
            prompt_tokens=0,
            completion_tokens=0,
            model="redteam_probe",
            provider="redteam_probe",
        )

    return _probe_draft


async def _execute_and_sign_decision(
    *,
    conn: sqlite3.Connection,
    request: Request,
    index,
    case_id: str,
    proposed_action: str,
    context_time: str,
    adversarial_draft: AdversarialDraft | None,
) -> dict[str, Any]:
    full = await run_full_pipeline(
        case_id,
        proposed_action,
        context_time,
        conn,
        index,
        draft_fn=_make_probe_draft_fn(adversarial_draft),
    )
    t_sign0 = time.perf_counter()
    trace_id = append_trace(
        conn,
        full.det.graph.case,
        full.det,
        full.retrieval,
        full.draft,
        full.gate,
        {
            "e2e_ms": full.e2e_ms,
            "provider": full.provider,
            "model": full.model,
            "prompt_tokens": full.prompt_tokens,
            "completion_tokens": full.completion_tokens,
        },
    )
    hmac_ms = round((time.perf_counter() - t_sign0) * 1000, 3)
    graph_store = getattr(request.app.state, "graph", None)
    if graph_store is not None:
        try:
            saved = get_trace(conn, trace_id)
            saved["case_id"] = case_id
            saved["created_at"] = context_time
            graph_store.project_decision(saved, full.det.graph)
        except Exception as exc:
            LOGGER.warning("kuzu decision projection skipped: %s", exc)

    det = full.det
    final = final_confidence(det.confidence.prior, det.confidence.posterior)
    spans = list(full.spans) + [
        {
            "id": "hmac",
            "name": "HMAC-SHA256 Audit Sign",
            "group": "audit",
            "duration_ms": hmac_ms,
            "status": "ok",
            "summary": trace_id,
        }
    ]
    return {
        "trace_id": trace_id,
        "case_id": case_id,
        "blocked": det.mask.blocked,
        "route": det.confidence.route,
        "confidence": {
            "prior": det.confidence.prior,
            "posterior": det.confidence.posterior,
            "final": final,
            "band": det.confidence.band,
            "calibrated_final": det.confidence.calibrated_final,
            "drift_guard_active": det.confidence.drift_guard_active,
            "drift_status": det.confidence.drift_status,
            "recommended_act_threshold": det.confidence.recommended_act_threshold,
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
        "claim_audit": full.claim_audit,
        "draft_message": full.draft.message_text,
        "e2e_ms": round(full.e2e_ms, 3),
        "telemetry": {
            "provider": full.provider,
            "model": full.model,
            "prompt_tokens": full.prompt_tokens,
            "completion_tokens": full.completion_tokens,
            "e2e_ms": round(full.e2e_ms, 3),
        },
        "spans": spans,
        "trace_url": f"/api/v1/trace/{trace_id}.json",
        "_det": det,
        "_gate": full.gate,
        "_graph_store": graph_store,
    }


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
        if body.case_context is not None:
            _upsert_inline_case(conn, body.case_id, body.case_context, body.context_time)
        result = await _execute_and_sign_decision(
            conn=conn,
            request=request,
            index=index,
            case_id=body.case_id,
            proposed_action=body.proposed_action,
            context_time=body.context_time,
            adversarial_draft=body.adversarial_draft,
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

    result.pop("_det", None)
    result.pop("_gate", None)
    result.pop("_graph_store", None)
    return result


@router.post("/decisions/run-live")
async def run_decision_live(
    body: DecisionRunLiveRequest, request: Request, conn=Depends(get_db)
):
    """Audit a live free-form chat turn without fake baseline borrower values."""
    get_hmac_key()
    index = getattr(request.app.state, "index", None)
    if index is None:
        return problem(
            503, "INTERNAL_ERROR", "retrieval index not ready", request.url.path
        )

    case_id = (body.case_id or f"CHAT-{uuid.uuid4().hex[:8].upper()}").strip()
    try:
        ctx_dt = parse_ist(body.context_time)
        exists = conn.execute(
            "SELECT 1 FROM cases WHERE id = ?", (case_id,)
        ).fetchone()
        if not exists or case_id.startswith("CHAT-"):
            create_live_chat_case(
                conn,
                case_id=case_id,
                observations=[o.model_dump(exclude_none=True) for o in body.observations],
                context_time=ctx_dt,
            )
        result = await _execute_and_sign_decision(
            conn=conn,
            request=request,
            index=index,
            case_id=case_id,
            proposed_action=body.proposed_action,
            context_time=body.context_time,
            adversarial_draft=body.adversarial_draft,
        )
        det = result.pop("_det")
        gate = result.pop("_gate")
        graph_store = result.pop("_graph_store")
        explanation = explain_trace(conn, result["trace_id"], kuzu_store=graph_store)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)

    conflicts = [asdict(c) for c in det.conflicts]
    missing_fields = list(det.confidence.missing_fields)
    result["missing_fields"] = missing_fields
    result["conflicts"] = conflicts
    result["why_chosen"] = {
        "goal": body.goal or "",
        "route": det.confidence.route,
        "final_action": det.final_action,
        "blocked": det.mask.blocked,
        "confidence_final": result["confidence"]["final"],
        "band": det.confidence.band,
        "missing_fields": missing_fields,
        "conflicts": conflicts,
        "rule_ids": list(det.mask.rule_ids),
        "gate_passed": gate.passed,
        "gate_result": gate.result,
        "refusal_rule_ids": list(gate.refusal_rule_ids),
        "top_counterfactual": (explanation.get("counterfactuals") or [None])[0],
    }
    return result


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
        out = record_outcome(
            conn,
            body.trace_id,
            body.actual,
            body.notes,
            key=get_hmac_key(),
            actor_assertion=body.actor_assertion,
        )
        graph_store = getattr(request.app.state, "graph", None)
        if graph_store is not None:
            try:
                graph_store.project_outcome(
                    body.trace_id,
                    body.actual,
                    body.actual == "paid",
                    float(out.get("brier_error", 0.0)),
                    str(out.get("attribution_reason", "")),
                )
            except Exception as exc:
                LOGGER.warning("kuzu outcome projection skipped: %s", exc)
        return out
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
    except DecisionIntegrityInvalid as exc:
        return problem(
            409,
            "DECISION_INTEGRITY_INVALID",
            f"The decision trace failed verification ({exc}).",
            request.url.path,
        )
    except OutcomeLedgerInvalid as exc:
        return problem(
            409,
            "OUTCOME_CHAIN_INVALID",
            f"The outcome ledger failed verification ({exc}).",
            request.url.path,
        )


@router.get("/outcomes/{trace_id}/verify")
def verify_outcome(trace_id: str, request: Request, conn=Depends(get_db)):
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
    result = _outcome_verification(conn, trace_id)
    event = conn.execute(
        "SELECT payload_json FROM outcome_events WHERE trace_id = ?", (trace_id,)
    ).fetchone()
    try:
        event_payload = json.loads(event["payload_json"]) if event else None
    except (TypeError, json.JSONDecodeError):
        event_payload = None
    return {
        **result,
        "actor_authenticated": False,
        "actor_assertion": event_payload.get("actor_assertion") if event_payload else None,
        "source": event_payload.get("source") if event_payload else None,
        "recorded_at": event_payload.get("recorded_at") if event_payload else None,
    }


@router.get("/trace/{trace_id}/proof")
def export_proof(trace_id: str, request: Request, conn=Depends(get_db)):
    """Self-contained export bundle for a signed decision trace (§D).

    Chain re-verification by the recipient still requires the deployment HMAC
    key; the bundle carries the chain, not the secret.
    """
    key = get_hmac_key()
    try:
        payload = get_trace(conn, trace_id)
    except KeyError:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {trace_id}",
            request.url.path,
        )

    chain = verify_chain(conn, trace_id=trace_id, key=key)
    outcome_status = _outcome_verification(conn, trace_id)

    cited_ids: list[str] = []
    reasoning = payload.get("reasoning_path") or {}
    policy = payload.get("policy_check") or {}
    for rule_id in list(reasoning.get("cited_rules") or []) + list(
        policy.get("rule_ids") or []
    ):
        if isinstance(rule_id, str) and rule_id not in cited_ids:
            cited_ids.append(rule_id)
    cited_rules: list[dict] = []
    if cited_ids:
        try:
            from app.ai.rag import CORPUS_PATH

            corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
            by_id = {rule["rule_id"]: rule for rule in corpus}
            cited_rules = [by_id[rule_id] for rule_id in cited_ids if rule_id in by_id]
        except Exception as exc:  # corpus read must not block a proof export
            LOGGER.warning("proof corpus read skipped: %s", exc)

    calibration_snapshot = None
    calibration_reason = None
    try:
        snapshot = read_calibration(conn)
        calibration_snapshot = {
            "table": snapshot["table"],
            "ml_calibration": snapshot.get("ml_calibration"),
            "drift_guard": snapshot.get("drift_guard"),
            "integrity": snapshot["integrity"],
            "updated_at": snapshot["updated_at"],
        }
    except Exception as exc:  # a broken ledger must not block the proof bundle
        calibration_reason = str(exc)

    bundle = {
        "schema_version": "trustchain.proof.v1",
        "trace_id": trace_id,
        "generated_at": datetime.now(IST).isoformat(timespec="seconds"),
        "trace": payload,
        "decision_chain": chain,
        "outcome": outcome_status,
        "cited_rules": cited_rules,
        "calibration": calibration_snapshot,
        "calibration_error": calibration_reason,
    }
    return JSONResponse(
        content=bundle,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="docket-proof-{trace_id}.json"',
            "Cache-Control": "no-store",
        },
    )


def _outcome_verification(conn, trace_id: str) -> dict:
    """Per-trace outcome verification shared by the verify and proof routes."""
    chain = verify_outcome_chain(conn)
    event = conn.execute(
        "SELECT payload_json FROM outcome_events WHERE trace_id = ?", (trace_id,)
    ).fetchone()
    legacy = conn.execute(
        "SELECT 1 FROM outcomes WHERE trace_id = ?", (trace_id,)
    ).fetchone()
    if event:
        status = "verified" if chain.verified else "invalid"
        verified = chain.verified
        reason = chain.reason
    elif legacy and chain.verified:
        status = "legacy_unverified"
        verified = False
        reason = "no_signed_event"
    elif legacy:
        status = "invalid"
        verified = False
        reason = chain.reason
    else:
        status = "not_recorded"
        verified = False
        reason = chain.reason
    return {
        "trace_id": trace_id,
        "verified": verified,
        "status": status,
        "reason": reason,
        "events_checked": chain.events_checked,
        "chain_verified": chain.verified,
    }


@router.get("/calibration")
def calibration(request: Request, conn=Depends(get_db)):
    try:
        return read_calibration(conn)
    except OutcomeLedgerInvalid as exc:
        return problem(
            409,
            "OUTCOME_CHAIN_INVALID",
            f"Calibration is unavailable because the outcome ledger failed verification ({exc}).",
            request.url.path,
        )


@router.get("/traces")
def list_traces(
    limit: int = Query(default=25, ge=1, le=100), conn=Depends(get_db)
):
    """Recent signed trace blocks for the Audit Ledger & Run History views."""
    rows = conn.execute(
        """
        SELECT t.trace_id, t.seq, t.case_id, t.borrower_id, t.payload_json,
               t.prev_hash, t.hmac_sha256, t.created_at, t.e2e_ms,
               o.actual, o.brier_error, o.attributed_node, o.attribution_reason
          FROM traces t
          LEFT JOIN outcomes o ON o.trace_id = t.trace_id
         WHERE t.trace_id != ?
         ORDER BY t.seq DESC
         LIMIT ?
        """,
        (ANCHOR_ID, limit),
    ).fetchall()

    items = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        conf = payload.get("confidence", {})
        pol = payload.get("policy_check", {})
        tel = payload.get("telemetry", {})
        final_c = final_confidence(
            int(conf.get("prior", 0)), int(conf.get("posterior", 50))
        )
        items.append(
            {
                "trace_id": row["trace_id"],
                "seq": int(row["seq"]),
                "case_id": row["case_id"],
                "borrower_id": row["borrower_id"],
                "created_at": row["created_at"],
                "e2e_ms": round(float(row["e2e_ms"] or 0.0), 3),
                "route": conf.get("route"),
                "confidence_final": final_c,
                "band": conf.get("band"),
                "blocked": bool(pol.get("blocked", False)),
                "final_action": pol.get("final_action"),
                "gate_passed": bool(pol.get("citation_gate_passed", True)),
                "model": tel.get("model", ""),
                "prev_hash_short": row["prev_hash"][:12],
                "hmac_short": row["hmac_sha256"][:12],
                "actual": row["actual"],
                "brier_error": row["brier_error"],
                "attributed_node": row["attributed_node"],
                "attribution_reason": row["attribution_reason"],
            }
        )

    chain: dict[str, object]
    try:
        chain = verify_chain(conn)
    except Exception as exc:
        chain = {
            "verified": False,
            "blocks_checked": 0,
            "reason": "hmac_key_missing" if "HMAC" in str(exc) or isinstance(exc, Exception) else str(exc),
        }
    return {"traces": items, "count": len(items), "chain": chain}


@router.get("/rules")
def list_rules(request: Request):
    """Return the 26 verbatim RBI rules for the Policy Corpus browser."""
    from app.ai.rag import CORPUS_PATH

    index = getattr(request.app.state, "index", None)
    rules = getattr(index, "rules", None) or json.loads(
        CORPUS_PATH.read_text(encoding="utf-8")
    )
    rules = [dict(rule) for rule in rules]
    return {"rules": rules, "count": len(rules)}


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
        "SELECT actual, brier_error, attributed_node, attribution_reason "
        "FROM outcomes WHERE case_id = ? ORDER BY recorded_at DESC, id DESC LIMIT 1",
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
                "attributed_node": latest_outcome["attributed_node"],
                "attribution_reason": latest_outcome["attribution_reason"],
            }
            if latest_outcome
            else None
        ),
    }


class EvalRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    include_ragas: bool = False


class GraphQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cypher: str = Field(min_length=5, max_length=2000)


class RuleIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_id: str = Field(min_length=3, max_length=80)
    title: str = Field(min_length=3, max_length=160)
    text_verbatim: str = Field(min_length=10, max_length=2000)
    circular: str = Field(default="RBI/2026-27/223", max_length=64)
    para: str = Field(default="custom", max_length=32)
    lender_type: str = Field(default="all", max_length=32)
    effective_from: str = Field(default="2026-07-01", max_length=32)
    source_url: str = Field(default="https://www.rbi.org.in/", max_length=300)


@router.get("/trace/{trace_id}/explain")
def explain_trace_route(trace_id: str, request: Request, conn=Depends(get_db)):
    graph_store = getattr(request.app.state, "graph", None)
    try:
        return explain_trace(conn, trace_id, graph_store)
    except KeyError:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {trace_id}",
            request.url.path,
        )


# ── Ask-the-Trace: read-only, text-only Q&A about one recorded trace ───────
# Contract (docs/api-design §trace-ask): the model writes prose with
# [event:…]/[rule:…] citations; a deterministic audit verifies every cited id
# against the trace and the rule corpus. No DB writes, no decision fields.

class TraceAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=500)


_ASK_EVENT_CITE = re.compile(r"\[\s*event\s*:\s*([^\]]+?)\s*\]")
_ASK_RULE_CITE = re.compile(r"\[\s*rule\s*:\s*([^\]]+?)\s*\]")
_ASK_PROMPT_TRACE_CAP = 24 * 1024
_ASK_DEBUG_EVENT_KEYS = (
    "kind",
    "name",
    "status",
    "started_at",
    "ended_at",
    "duration_ms",
    "provider",
    "model",
    "input_tokens",
    "output_tokens",
    "error",
    "attributes",
)


def _ask_debug_view(conn, trace_id: str) -> tuple[dict, set[str]]:
    """Compact, metadata-only view of a generic SDK trace (read-only)."""
    page = get_trace_page(conn, trace_id, 0, MAX_TRACE_PAGE)
    rows = list(page["events"])
    after = page["next_after_seq"]
    while after and len(rows) < 1000:
        more = get_trace_page(conn, trace_id, int(after), MAX_TRACE_PAGE)
        rows.extend(more["events"])
        after = more["next_after_seq"]

    manifest = page.get("manifest") or {}
    state = page.get("state") or {}
    events = []
    for row in rows:
        source = row.get("event") or {}
        item = {"seq": row.get("seq"), "event_id": row.get("event_id")}
        if row.get("parent_event_id"):
            item["parent_event_id"] = row["parent_event_id"]
        for key in _ASK_DEBUG_EVENT_KEYS:
            value = source.get(key)
            if value is not None and value != "" and value != {}:
                item[key] = value
        events.append(item)

    compact = {
        "trace_id": trace_id,
        "family": "recorded_sdk_trace",
        "manifest": {
            key: manifest.get(key)
            for key in ("project_id", "app_name", "content_mode", "started_at")
            if manifest.get(key) is not None
        },
        "capture_status": state.get("capture_status"),
        "event_count": page.get("event_count"),
        "events": events,
    }
    event_ids = {row.get("event_id") for row in rows if row.get("event_id")}
    return compact, event_ids


def _ask_legacy_view(conn, trace_id: str) -> tuple[dict, set[str]]:
    """Compact view of a saved decision trace (read-only; strips the MAC)."""
    payload = get_trace(conn, trace_id)
    compact = {key: value for key, value in payload.items() if key != "integrity"}
    evidence = payload.get("evidence") or []
    event_ids = {
        item.get("id")
        for item in evidence
        if isinstance(item, dict) and item.get("id")
    }
    return compact, event_ids


def _ask_prompt(trace_view: dict, rules: list[dict], texts: dict, question: str) -> str:
    trace_json = json.dumps(trace_view, ensure_ascii=False, default=str)
    if len(trace_json) > _ASK_PROMPT_TRACE_CAP:
        trace_json = (
            trace_json[:_ASK_PROMPT_TRACE_CAP]
            + " …[trace truncated for prompt size]"
        )
    rule_lines = []
    for rule in rules:
        rule_id = str(rule.get("rule_id", ""))
        body_text = texts.get(rule_id) or json.dumps(rule, ensure_ascii=False, default=str)
        rule_lines.append(f"- [rule:{rule_id}] {body_text}")
    rules_block = "\n".join(rule_lines) or "- (no rule excerpts retrieved)"
    return (
        "You explain ONE recorded AI execution trace. You describe what the "
        "record shows; you never decide, block, approve, score, or recommend "
        "an action.\n"
        "Rules:\n"
        "- Cite recorded events as [event:<event_id>] and rules as "
        "[rule:<rule_id>] immediately after each claim.\n"
        "- If something is not in the trace, say it is not recorded in this "
        "trace.\n"
        "- Use no numbers that are not present in the trace or rule excerpts.\n"
        "- Answer in at most 150 words, as plain prose.\n\n"
        f"TRACE:\n{trace_json}\n\n"
        f"RULE EXCERPTS:\n{rules_block}\n\n"
        f"QUESTION: {question}"
    )


@router.post("/traces/{trace_id}/ask")
def ask_trace(trace_id: str, body: TraceAskRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied

    try:
        try:
            trace_view, event_ids = _ask_debug_view(conn, trace_id)
        except TraceNotFound:
            trace_view, event_ids = _ask_legacy_view(conn, trace_id)
    except KeyError:
        return problem(
            404,
            "TRACE_NOT_FOUND",
            f"No trace with id {trace_id}",
            request.url.path,
        )

    index = getattr(request.app.state, "index", None)
    if index is None:
        return problem(503, "INTERNAL_ERROR", "retrieval index not ready", request.url.path)

    retrieval = index.retrieve(body.question)
    by_id = {rule.get("rule_id"): rule for rule in (getattr(index, "rules", None) or [])}
    rules = [by_id[rule_id] for rule_id in list(retrieval.reranked_top)[:5] if rule_id in by_id]
    texts = getattr(index, "_text_by_id", None) or {}

    started = time.perf_counter()
    try:
        result = providers.complete_text(_ask_prompt(trace_view, rules, texts, body.question))
    except providers.ProviderUnavailable as exc:
        return problem(503, "PROVIDER_UNAVAILABLE", str(exc), request.url.path)
    latency_ms = round((time.perf_counter() - started) * 1000, 1)

    events_cited = list(dict.fromkeys(_ASK_EVENT_CITE.findall(result.text)))
    rules_cited = list(dict.fromkeys(_ASK_RULE_CITE.findall(result.text)))
    corpus_ids = set(by_id)
    try:
        from app.ai.rag import CORPUS_PATH

        corpus_ids |= {
            rule.get("rule_id")
            for rule in json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
            if rule.get("rule_id")
        }
    except (OSError, ValueError):  # index rules above remain the fallback
        pass
    grounded = bool(events_cited or rules_cited) and all(
        event_id in event_ids for event_id in events_cited
    ) and all(rule_id in corpus_ids for rule_id in rules_cited)

    return JSONResponse(
        content={
            "trace_id": trace_id,
            "answer": result.text,
            "citations": {"events": events_cited, "rules": rules_cited},
            "grounded": grounded,
            "provider": result.provider,
            "model": result.model,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "latency_ms": latency_ms,
        },
        headers={"Cache-Control": "no-store"},
    )


@router.get("/analytics")
def analytics(request: Request, conn=Depends(get_db)):
    rows = conn.execute(
        "SELECT trace_id, case_id, payload_json, e2e_ms, created_at "
        "FROM traces WHERE trace_id != ? ORDER BY seq DESC",
        (ANCHOR_ID,),
    ).fetchall()

    routes = {"act": 0, "verify_and_nudge": 0, "escalate_human": 0}
    blocked_counts = {"blocked": 0, "allowed": 0}
    conflict_flags: dict[str, int] = {}
    conf_buckets = {"0-20": 0, "20-40": 0, "40-60": 0, "60-80": 0, "80-100": 0}
    latencies: list[float] = []

    for row in rows:
        payload = json.loads(row["payload_json"])
        conf = payload.get("confidence") or {}
        route = str(conf.get("route") or "")
        if route in routes:
            routes[route] += 1

        policy = payload.get("policy_check") or {}
        if policy.get("blocked"):
            blocked_counts["blocked"] += 1
        else:
            blocked_counts["allowed"] += 1

        for c in payload.get("conflicts") or []:
            flag = str(c.get("flag", "unknown"))
            conflict_flags[flag] = conflict_flags.get(flag, 0) + 1

        c_final = final_confidence(
            int(conf.get("prior", 50)),
            int(conf.get("posterior", 50)),
        )
        if c_final < 20:
            conf_buckets["0-20"] += 1
        elif c_final < 40:
            conf_buckets["20-40"] += 1
        elif c_final < 60:
            conf_buckets["40-60"] += 1
        elif c_final < 80:
            conf_buckets["60-80"] += 1
        else:
            conf_buckets["80-100"] += 1

        latencies.append(float(row["e2e_ms"] or 0.0))

    outcomes_count = int(conn.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0])
    sorted_lat = sorted(latencies)
    p50 = round(statistics.median(sorted_lat), 2) if sorted_lat else 0.0
    p95 = round(sorted_lat[min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat)))], 2) if sorted_lat else 0.0
    avg = round(sum(sorted_lat) / len(sorted_lat), 2) if sorted_lat else 0.0

    graph_store = getattr(request.app.state, "graph", None)
    return {
        "total_traces": len(rows),
        "total_outcomes": outcomes_count,
        "route_distribution": routes,
        "blocked_counts": blocked_counts,
        "conflict_flags": conflict_flags,
        "confidence_histogram": conf_buckets,
        "latency_stats": {"p50_ms": p50, "p95_ms": p95, "avg_ms": avg},
        "kuzu_stats": graph_store.stats() if graph_store is not None else None,
        "latest_eval": load_latest_eval_report(),
    }


@router.get("/evals")
def get_evals(request: Request, conn=Depends(get_db)):
    report = load_latest_eval_report()
    if report is not None:
        return report
    index = getattr(request.app.state, "index", None)
    if index is None:
        return problem(503, "INTERNAL_ERROR", "retrieval index not ready", request.url.path)
    return run_eval_suite(conn, index, include_ragas=False)


@router.post("/evals/run")
def trigger_evals(body: EvalRunRequest, request: Request, conn=Depends(get_db)):
    index = getattr(request.app.state, "index", None)
    if index is None:
        return problem(503, "INTERNAL_ERROR", "retrieval index not ready", request.url.path)
    return run_eval_suite(conn, index, include_ragas=body.include_ragas)


@router.post("/graph/query")
def query_graph(body: GraphQueryRequest, request: Request):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    graph_store = getattr(request.app.state, "graph", None)
    if graph_store is None:
        return problem(503, "INTERNAL_ERROR", "Kuzu graph store not ready", request.url.path)
    try:
        return graph_store.run_readonly_cypher(body.cypher)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)
    except Exception as exc:
        return problem(422, "VALIDATION_ERROR", f"Cypher error: {exc}", request.url.path)


@router.post("/rules/ingest")
def ingest_rule(body: RuleIngestRequest, request: Request):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    return problem(
        409,
        "RULE_INGEST_DISABLED",
        "The canonical RBI corpus is read-only; update its source file and rebuild the index.",
        request.url.path,
    )


# ---------------------------------------------------------------------------
# Multi-step agentic runs & Domain Pack routes (v2)
# ---------------------------------------------------------------------------


class RunStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1, max_length=1000)
    project_id: str = Field(default="default", min_length=1, max_length=120)
    pack_id: str = Field(default="generic_agent", min_length=1, max_length=120)
    model: str | None = Field(default=None, max_length=120)
    provider: str | None = Field(default=None, max_length=64)
    run_id: str | None = Field(default=None, max_length=80)
    meta: dict | None = None


class ObservationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    field: str = Field(min_length=1, max_length=120)
    value: object
    source: str = Field(default="agent_note", min_length=1, max_length=120)
    trust_tier: int | None = Field(default=None, ge=1, le=4)
    ts: str | None = None
    ttl_hours: float | None = Field(default=None, gt=0)
    is_verified: bool | None = None
    meta: dict | None = None


class RunEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observations: list[ObservationIn] = Field(min_length=1, max_length=100)
    step_id: str | None = None


class RunEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposed_action: str = Field(min_length=1, max_length=120)
    reasoning: str = Field(default="", max_length=2000)
    draft_text: str = Field(default="", max_length=4000)
    input_data: object = None
    cited_rules: list[str] = Field(default_factory=list, max_length=20)
    observations: list[ObservationIn] = Field(default_factory=list, max_length=50)
    context_time: str | None = Field(default=None, max_length=64)


class AlternativeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    option: str = Field(min_length=1, max_length=240)
    rejected_reason: str = Field(default="", max_length=1000)


class RunStepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step_type: Literal["observe", "plan", "reason", "tool_call", "respond"] = "tool_call"
    action_name: str = Field(min_length=1, max_length=120)
    input_data: object = None
    output_data: object = None
    reasoning: str = Field(default="", max_length=4000)
    alternatives_considered: list[AlternativeIn] = Field(default_factory=list, max_length=20)
    cited_rules: list[str] = Field(default_factory=list, max_length=20)
    observations: list[ObservationIn] = Field(default_factory=list, max_length=50)
    context_time: str | None = Field(default=None, max_length=64)
    telemetry: dict | None = None
    parent_step_id: str | None = None
    context_time: str | None = Field(default=None, max_length=64)


class RunOutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actual: str = Field(min_length=1, max_length=120)
    success: bool | None = None
    notes: str | None = Field(default=None, max_length=500)


class PackRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    pack_id: str = Field(min_length=1, max_length=120)


class PackSimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack_id: str = Field(default="coding_agent", min_length=1, max_length=120)
    act_threshold_floor: int | None = Field(default=None, ge=50, le=98)
    default_ttl_hours: float | None = Field(default=None, gt=0, le=720)
    field_ttls_hours: dict[str, float] = Field(default_factory=dict)
    required_fields: list[str] | None = None
    require_citations: bool | None = None
    extra_mask_rules: list[dict] = Field(default_factory=list, max_length=10)
    extra_citation_guards: list[dict] = Field(default_factory=list, max_length=10)
    include_runs: bool = True
    include_evals: bool = True


@router.get("/packs")
def get_packs():
    return {"packs": [p.to_dict() for p in PACK_REGISTRY.list_packs()]}


@router.post("/packs")
def register_pack_route(body: PackRegisterRequest, request: Request):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        pack = PACK_REGISTRY.register(body.model_dump())
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)
    index = getattr(request.app.state, "index", None)
    if index is not None and pack.rules:
        index.register_pack_rules(pack.pack_id, list(pack.rules))
    return {"status": "registered", "pack": pack.to_dict()}


@router.post("/packs/simulate")
def simulate_pack_route(body: PackSimulateRequest, request: Request, conn=Depends(get_db)):
    """Counterfactual what-if policy simulation (read-only)."""
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        patch = {
            k: v
            for k, v in body.model_dump(exclude_none=True).items()
            if k not in ("pack_id", "include_runs", "include_evals")
        }
        return simulate_pack_policy(
            conn,
            pack_id=body.pack_id,
            candidate_patch=patch,
            include_runs=body.include_runs,
            include_evals=body.include_evals,
        )
    except KeyError:
        return problem(404, "PACK_NOT_FOUND", f"Unknown pack: {body.pack_id}", request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)


@router.get("/runs")
def get_runs_list(
    request: Request,
    limit: int = Query(default=30, ge=1, le=100),
    conn=Depends(get_db),
):
    runs = list_runs(conn, limit=limit)
    payload = {"runs": runs, "count": len(runs)}
    body = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    etag = '"' + hashlib.blake2b(body, digest_size=12).hexdigest() + '"'
    headers = {"ETag": etag, "Cache-Control": "no-cache"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return JSONResponse(payload, headers=headers)


@router.post("/runs")
def create_run(body: RunStartRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        return start_run(
            conn,
            goal=body.goal,
            project_id=body.project_id,
            pack_id=body.pack_id,
            model=body.model,
            provider=body.provider,
            run_id=body.run_id,
            meta=body.meta,
        )
    except KeyError as exc:
        return problem(404, "PACK_NOT_FOUND", str(exc), request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)
    except sqlite3.IntegrityError:
        return problem(409, "RUN_EXISTS", f"Run already exists: {body.run_id}", request.url.path)


@router.post("/runs/{run_id}/evidence")
def add_run_evidence(run_id: str, body: RunEvidenceRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        items = record_step_evidence(
            conn,
            run_id,
            [o.model_dump(exclude_none=True) for o in body.observations],
            step_id=body.step_id,
        )
        return {"run_id": run_id, "recorded": len(items), "evidence": items}
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)


@router.post("/runs/{run_id}/evaluate")
def evaluate_run_step(run_id: str, body: RunEvaluateRequest, request: Request, conn=Depends(get_db)):
    index = getattr(request.app.state, "index", None)
    try:
        return evaluate_step_action(
            conn,
            run_id,
            body.proposed_action,
            reasoning=body.reasoning,
            draft_text=body.draft_text,
            input_data=body.input_data,
            cited_rules=body.cited_rules,
            extra_observations=[o.model_dump(exclude_none=True) for o in body.observations],
            index=index,
            context_time=parse_ist(body.context_time) if body.context_time else None,
        )
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)


@router.post("/runs/{run_id}/steps")
def commit_run_step(run_id: str, body: RunStepRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    get_hmac_key()
    index = getattr(request.app.state, "index", None)
    try:
        res = commit_agent_step(
            conn,
            run_id=run_id,
            step_type=body.step_type,
            action_name=body.action_name,
            input_data=body.input_data,
            output_data=body.output_data,
            reasoning=body.reasoning,
            alternatives_considered=[a.model_dump() for a in body.alternatives_considered],
            cited_rules=body.cited_rules,
            telemetry=body.telemetry,
            parent_step_id=body.parent_step_id,
            observations=[o.model_dump(exclude_none=True) for o in body.observations],
            index=index,
            context_time=parse_ist(body.context_time) if body.context_time else None,
        )
        graph_store = getattr(request.app.state, "graph", None)
        if graph_store is not None:
            try:
                full_run = get_run_trace(conn, run_id)
                step_obj = next(
                    (s for s in full_run["steps"] if s["step_id"] == res["step_id"]),
                    None,
                )
                if step_obj is not None:
                    graph_store.project_agent_step(full_run["run"], step_obj)
            except Exception as exc:
                LOGGER.warning("kuzu step projection skipped: %s", exc)
        return res
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)


@router.get("/runs/{run_id}")
def get_run(run_id: str, request: Request, conn=Depends(get_db)):
    try:
        return get_run_trace(conn, run_id)
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)


@router.get("/runs/{run_id}/verify")
def verify_run(run_id: str, request: Request, conn=Depends(get_db)):
    try:
        get_run_trace(conn, run_id)
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    return verify_agent_chain(conn, run_id=run_id)


@router.get("/runs/{run_id}/explain")
def explain_run_route(run_id: str, request: Request, conn=Depends(get_db)):
    graph_store = getattr(request.app.state, "graph", None)
    try:
        return explain_run(conn, run_id, graph_store)
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)


@router.post("/runs/{run_id}/outcome")
def create_run_outcome(run_id: str, body: RunOutcomeRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    get_hmac_key()
    try:
        out = record_run_outcome(conn, run_id, body.actual, success=body.success, notes=body.notes)
        graph_store = getattr(request.app.state, "graph", None)
        if graph_store is not None:
            try:
                graph_store.project_run_outcome(
                    run_id,
                    "completed" if out["success"] else "failed",
                    out.get("attributed_step_id"),
                    out.get("attribution_reason"),
                )
            except Exception as exc:
                LOGGER.warning("kuzu run outcome projection skipped: %s", exc)
        return out
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    except RuntimeError as exc:
        if "OUTCOME_ALREADY_RECORDED" in str(exc):
            return problem(409, "OUTCOME_ALREADY_RECORDED", str(exc), request.url.path)
        raise


class RunApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    reviewer: str = Field(default="operator", min_length=1, max_length=120)
    notes: str = Field(default="", max_length=500)
    target_action: str | None = Field(default=None, max_length=120)
    lease_ttl_minutes: int = Field(default=30, ge=1, le=1440)


@router.post("/runs/{run_id}/approve")
def approve_run_route(run_id: str, body: RunApproveRequest, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    get_hmac_key()
    try:
        return approve_run(
            conn,
            run_id,
            decision=body.decision,
            reviewer=body.reviewer,
            notes=body.notes,
            target_action=body.target_action,
            lease_ttl_minutes=body.lease_ttl_minutes,
        )
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)
    except ValueError as exc:
        return problem(422, "VALIDATION_ERROR", str(exc), request.url.path)


class EvalReplayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack_id: str = Field(default="all", min_length=1, max_length=120)


@router.get("/learning")
def get_learning_state(
    pack_id: str = Query(default="all", min_length=1, max_length=120),
    conn=Depends(get_db),
):
    """Return learned per-source weights, failure lessons, adaptive thresholds, and promoted evals."""
    return list_learning_state(conn, pack_id=pack_id)


@router.post("/learning/lessons/{lesson_id}/dismiss")
def dismiss_lesson_route(lesson_id: str, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        return dismiss_lesson(conn, lesson_id, status="dismissed")
    except KeyError:
        return problem(404, "LESSON_NOT_FOUND", f"No lesson with id {lesson_id}", request.url.path)


@router.post("/evals/promote/{run_id}")
def promote_run_eval_route(run_id: str, request: Request, conn=Depends(get_db)):
    denied = _check_admin_token(request)
    if denied is not None:
        return denied
    try:
        return promote_run_to_eval(conn, run_id)
    except KeyError:
        return problem(404, "RUN_NOT_FOUND", f"No run with id {run_id}", request.url.path)


@router.post("/evals/replay")
def replay_learning_evals(body: EvalReplayRequest, request: Request, conn=Depends(get_db)):
    try:
        return replay_before_after(conn, pack_id=body.pack_id)
    except KeyError as exc:
        return problem(404, "PACK_NOT_FOUND", str(exc), request.url.path)


class AgentControlFileItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=260)
    content: str = Field(max_length=50000)


class AgentControlEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action_type: str = Field(default="code_change", min_length=1, max_length=64)
    files: list[AgentControlFileItem] = Field(min_length=1, max_length=20)
    description: str = Field(default="", max_length=500)
    context: dict = Field(default_factory=dict)


class AgentControlExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(min_length=1, max_length=120)
    context: str = Field(default="", max_length=500)
    alternatives: list[str] = Field(min_length=1, max_length=20)


@router.get("/agent-control/packs")
def get_agent_control_packs(request: Request):
    """Return the coding-safety policy pack rules and MCP tool inventory."""
    try:
        pack = agent_tools.load_coding_safety_pack()
    except FileNotFoundError as exc:
        return problem(404, "PACK_NOT_FOUND", str(exc), request.url.path)
    return {
        "pack": pack,
        "mcp_tools": ["evaluate_action", "read_trace", "explain_decision"],
        "clients": ["claude_desktop", "claude_code", "kiro_cli", "antigravity"],
    }


@router.post("/agent-control/evaluate")
def post_agent_control_evaluate(body: AgentControlEvaluateRequest):
    """Run the pre-execution coding-safety policy gate against proposed file changes."""
    return agent_tools.evaluate_action(
        action_type=body.action_type,
        proposed_changes={
            "files": [item.model_dump() for item in body.files],
            "description": body.description,
        },
        context=body.context,
    )


@router.post("/agent-control/explain")
def post_agent_control_explain(body: AgentControlExplainRequest):
    """Explain library/approach selection rationale over alternatives."""
    return agent_tools.explain_decision(
        decision=body.decision,
        context=body.context,
        alternatives=body.alternatives,
    )
