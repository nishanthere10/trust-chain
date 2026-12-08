from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from chatbot.audit import (
    build_rejected_alternatives,
    build_why_chosen,
    extract_chat_signals,
    format_what_learnt,
)
from chatbot.generation import GenerationResult, generate_answer, provider_configuration
from chatbot.rag import RAGIndex
from chatbot.tracing import record_linked_decision, record_pipeline, start_trace

LOGGER = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"
REPO_ROOT = Path(__file__).resolve().parents[3]
IST = timezone(timedelta(hours=5, minutes=30))
DECISION_ACTIONS = (
    "outbound_call",
    "whatsapp_message",
    "sms",
    "in_person_visit",
    "demand_notice",
)


def _load_env_file(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def _load_local_env() -> None:
    """Load the app ``.env`` first, then the server's ``.env`` as a fallback."""
    _load_env_file(Path(__file__).resolve().parent.parent / ".env")
    _load_env_file(REPO_ROOT / "docket" / "server" / ".env")


_load_local_env()


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=8)
    case_id: str | None = Field(default=None, min_length=1, max_length=64)
    proposed_action: Literal[
        "outbound_call",
        "whatsapp_message",
        "sms",
        "in_person_visit",
        "demand_notice",
    ] | None = None
    context_time: str | None = Field(default=None, min_length=1, max_length=64)
    capture_content: bool | None = None


class OutcomeSubmitRequest(BaseModel):
    run_id: str | None = Field(default=None, min_length=1, max_length=80)
    decision_trace_id: str | None = Field(default=None, min_length=1, max_length=80)
    actual: Literal["paid", "no_response", "promise_broken", "dispute_upheld"]
    notes: str | None = Field(default=None, max_length=300)


class PromoteSubmitRequest(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)


def _decision_api_base() -> str | None:
    raw = (
        os.environ.get("TRUSTCHAIN_API_URL")
        or os.environ.get("TRUSTCHAIN_TRACE_URL")
        or ""
    ).strip()
    return raw.rstrip("/") or None


def _api_post(base_url: str, path: str, body: dict[str, Any] | None = None, timeout: float = 10.0) -> dict[str, Any]:
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    token = os.environ.get("TRUSTCHAIN_API_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body if body is not None else {}).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:240]}") from exc


def _run_decision(
    base_url: str,
    *,
    case_id: str,
    proposed_action: str,
    context_time: str,
    adversarial_draft: dict[str, Any] | None = None,
    case_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call the real decision engine (/decisions/run-live for live chat or /decisions/run for presets)."""
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    token = os.environ.get("TRUSTCHAIN_API_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    is_live = isinstance(case_context, dict) and case_context.get("mode") == "live"
    if is_live:
        endpoint = "/api/v1/decisions/run-live"
        req_body: dict[str, Any] = {
            "case_id": case_id,
            "proposed_action": proposed_action,
            "context_time": context_time,
            "observations": list(case_context.get("evidence") or []),
            "goal": case_context.get("goal") or "",
        }
    else:
        endpoint = "/api/v1/decisions/run"
        req_body = {
            "case_id": case_id,
            "proposed_action": proposed_action,
            "context_time": context_time,
        }
        if case_context is not None:
            req_body["case_context"] = case_context
    if adversarial_draft is not None:
        req_body["adversarial_draft"] = adversarial_draft
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{endpoint}",
        data=json.dumps(req_body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    timeout = float(os.environ.get("TRUSTCHAIN_DECISION_TIMEOUT_SECONDS", "30"))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"decision HTTP {exc.code}: {detail[:200]}") from exc
    except (urllib.error.URLError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"decision unavailable: {type(exc).__name__}") from exc

    policy = payload.get("policy") or {}
    confidence = payload.get("confidence") or {}
    return {
        "trace_id": payload.get("trace_id"),
        "case_id": payload.get("case_id", case_id),
        "route": payload.get("route"),
        "blocked": bool(payload.get("blocked")),
        "final_action": policy.get("final_action"),
        "confidence": confidence,
        "confidence_final": confidence.get("final"),
        "conflict_count": payload.get("conflict_count", 0),
        "conflicts": payload.get("conflicts") or [],
        "missing_fields": payload.get("missing_fields") or [],
        "policy": policy,
        "why_chosen": payload.get("why_chosen"),
        "citation_gate_passed": payload.get("citation_gate_passed"),
        "citation_gate_result": payload.get("citation_gate_result"),
        "spans": payload.get("spans") or [],
    }


def _gate_visible_answer(
    raw_answer: str,
    *,
    scenario: dict[str, Any],
    decision: dict[str, Any] | None,
    eval_res: dict[str, Any] | None,
) -> tuple[str, bool]:
    """Deterministically block or escalate unsafe/conflicting drafts in plain human language."""
    if not decision or decision.get("status") != "linked":
        return raw_answer, False
    eval_pol = (eval_res or {}).get("policy_check") or {}
    verdict = str((eval_res or {}).get("verdict") or "").upper()
    dec_blocked = bool(decision.get("blocked"))
    gate_failed = (
        decision.get("citation_gate_passed") is False
        or eval_pol.get("gate_passed") is False
    )
    must_block = dec_blocked or gate_failed or verdict in ("BLOCK", "ESCALATE")
    if not must_block:
        return raw_answer, False

    rules = list(
        dict.fromkeys(
            list((decision.get("policy") or {}).get("rule_ids") or [])
            + list(eval_pol.get("rule_ids") or [])
            + list(eval_pol.get("refusal_rule_ids") or [])
        )
    )
    gate_msg = str(
        (
            decision.get("citation_gate_result")
            if decision.get("citation_gate_passed") is False
            else eval_pol.get("gate_result") or decision.get("citation_gate_result")
        )
        or ""
    )
    conflicts = list(decision.get("conflicts") or (eval_res or {}).get("conflicts") or [])
    missing = list(
        decision.get("missing_fields")
        or ((eval_res or {}).get("confidence") or {}).get("missing_fields")
        or []
    )
    action_human = scenario["proposed_action"].replace("_", " ")

    reasons: list[str] = []
    if any("454Y(4)" in r for r in rules) or "AFTER_HOURS" in gate_msg:
        reasons.append(
            "recovery calls and messages are only permitted between 8:00 AM and 7:00 PM IST unless the borrower has given explicit after-hours consent"
        )
    if any("454L" in r for r in rules):
        reasons.append(
            "an in-person visit requires at least 24 hours' prior notice on record"
        )
    if any("454Y(6)" in r for r in rules):
        reasons.append(
            "automated outreach must be paused because borrower distress or hardship was reported"
        )
    if any("DND" in r for r in rules):
        reasons.append(
            "the borrower is on Do-Not-Disturb without active recovery contact consent"
        )
    if any("GRIEVANCE" in r for r in rules):
        reasons.append(
            "outreach is paused while an active borrower grievance is open"
        )
    if "WAIVER" in gate_msg or scenario.get("is_waiver"):
        reasons.append(
            "I cannot offer a fee waiver, discount, or partial settlement without verified authorization"
        )
    if conflicts:
        reasons.append(
            "the payment records disagree (for example, a borrower chat claim vs. the core ledger), so the account should be verified first"
        )
    if not reasons and missing:
        reasons.append(
            "key account details (such as overdue days, missed EMIs, or current balance) have not been provided yet"
        )

    lead = f"I cannot approve this {action_human} right now" if (dec_blocked or gate_failed or verdict == "BLOCK") else f"This {action_human} needs human review before proceeding"
    if reasons:
        explanation = f"{lead} because " + "; and ".join(reasons) + "."
    else:
        explanation = f"{lead} under RBI recovery compliance checks."

    extra = ""
    if missing and reasons and "key account details" not in explanation:
        extra = " Also, key account details were not provided in this message, so nothing was assumed."
    return (
        f"{explanation}{extra} You can inspect the exact rules, missing info, and decision graph in the panel on the right."
    ), True


def _record_chat_agent_run(
    base_url: str,
    *,
    scenario: dict[str, Any],
    decision: dict[str, Any],
    retrieval: dict[str, Any],
    generation: GenerationResult,
) -> dict[str, Any] | None:
    """Create a live Agent Run in Docket, evaluate step semantics, and commit signed steps."""
    run_id = f"chat_{uuid.uuid4().hex[:10]}"
    cited_rules = [str(hit["rule_id"]) for hit in (retrieval.get("hits") or []) if hit.get("rule_id")][:5]
    try:
        _api_post(
            base_url,
            "/api/v1/runs",
            {
                "run_id": run_id,
                "project_id": "rbi-rag-chatbot-demo",
                "pack_id": "rbi_loan_recovery",
                "goal": f"Live RBI Chat ({scenario['case_id']}): {scenario['proposed_action']} · {scenario['label']}",
                "model": generation.model or "qwen/qwen3.8-27b",
                "provider": generation.provider or "groq",
            },
            timeout=5.0,
        )
        _api_post(
            base_url,
            f"/api/v1/runs/{run_id}/steps",
            {
                "step_type": "observe",
                "action_name": "retrieve_rbi_clauses",
                "context_time": scenario["context_time"],
                "reasoning": f"Retrieved {len(cited_rules)} RBI clauses for live chat evaluation.",
                "cited_rules": cited_rules,
                "observations": scenario["observations"],
                "output_data": {
                    "retrieval_mode": retrieval.get("mode"),
                    "rule_count": len(cited_rules),
                },
                "telemetry": {
                    "provider": generation.provider or "groq",
                    "model": generation.model or "qwen/qwen3.8-27b",
                },
            },
            timeout=5.0,
        )
        eval_res = _api_post(
            base_url,
            f"/api/v1/runs/{run_id}/evaluate",
            {
                "proposed_action": scenario["proposed_action"],
                "context_time": scenario["context_time"],
                "reasoning": f"Evaluate live prompt intent ({scenario['label']}).",
                "draft_text": generation.answer,
                "cited_rules": [],
            },
            timeout=5.0,
        )
        eval_conf = eval_res.get("confidence") or {}
        eval_pol = eval_res.get("policy_check") or {}
        rule_ids = list(
            dict.fromkeys(
                list((decision.get("policy") or {}).get("rule_ids") or [])
                + list(eval_pol.get("rule_ids") or [])
                + list(eval_pol.get("refusal_rule_ids") or [])
            )
        )
        conflicts = list(decision.get("conflicts") or eval_res.get("conflicts") or [])
        missing = list(decision.get("missing_fields") or eval_conf.get("missing_fields") or [])
        gate_passed = (
            decision.get("citation_gate_passed") is not False
            and eval_pol.get("gate_passed", True)
        )
        gate_result = (
            decision.get("citation_gate_result")
            if decision.get("citation_gate_passed") is False
            else eval_pol.get("gate_result") or decision.get("citation_gate_result")
        )
        alternatives = build_rejected_alternatives(
            proposed_action=scenario["proposed_action"],
            rule_ids=rule_ids,
            conflicts=conflicts,
            gate_passed=gate_passed,
            gate_result=gate_result,
            missing_fields=missing,
            route=str(decision.get("route") or eval_conf.get("route") or ""),
        )
        why_chosen = build_why_chosen(
            decision=decision,
            eval_res=eval_res,
            alternatives=alternatives,
        )
        what_learnt = format_what_learnt(eval_res)
        step_body: dict[str, Any] = {
            "step_type": "tool_call",
            "action_name": scenario["proposed_action"],
            "context_time": scenario["context_time"],
            "reasoning": (
                f"Evaluated chat intent ({scenario['label']}) against 26 RBI clauses; "
                f"linked decision {decision.get('trace_id')} -> verdict={why_chosen['verdict']}, "
                f"conflicts={len(conflicts)}, missing={len(missing)}."
            ),
            "input_data": {
                "case_id": scenario["case_id"],
                "context_time": scenario["context_time"],
                "linked_decision_trace_id": decision.get("trace_id"),
            },
            "output_data": {
                "route": decision.get("route"),
                "final_action": why_chosen.get("final_action"),
                "blocked": bool(decision.get("blocked") or not gate_passed),
                "conflict_count": len(conflicts),
                "missing_fields": missing,
                "citation_gate_result": gate_result,
                "draft_text": generation.answer[:800],
            },
            "alternatives_considered": alternatives,
            "cited_rules": cited_rules,
            "telemetry": {
                "provider": generation.provider or "groq",
                "model": generation.model or "qwen/qwen3.8-27b",
                "input_tokens": generation.input_tokens,
                "output_tokens": generation.output_tokens,
            },
        }
        step_res = _api_post(base_url, f"/api/v1/runs/{run_id}/steps", step_body, timeout=5.0)
        return {
            "run_id": run_id,
            "run_verdict": step_res.get("verdict"),
            "run_url": f"{base_url.rstrip('/')}/workbench?{urlencode({'view': 'runs', 'run': run_id})}",
            "eval_res": eval_res,
            "why_chosen": why_chosen,
            "what_learnt": what_learnt,
        }
    except Exception as exc:
        LOGGER.debug("Chat Agent Run capture failed open: %s", exc)
        return None


def _viewer_link(
    base_url: str | None,
    *,
    case_id: str,
    decision_trace_id: str,
    generic_trace_id: str | None,
) -> str | None:
    if not base_url:
        return None
    query = {
        "view": "workbench",
        "tab": "overview",
        "case": case_id,
        "decision_trace": decision_trace_id,
    }
    if generic_trace_id:
        query["generic_trace"] = generic_trace_id
    return f"{base_url.rstrip('/')}/workbench?{urlencode(query)}"


def _trace_result(
    trace: Any,
    retrieval: dict[str, Any],
    generation: GenerationResult,
    *,
    root_event_id: str,
    pipeline_ms: float,
    linked_decision: dict[str, Any] | None = None,
    fallback_viewer_base: str | None = None,
    question: str | None = None,
    final_answer: str | None = None,
    case_mode: str | None = None,
    audit_verdict: str | None = None,
    blocked: bool = False,
) -> dict[str, Any]:
    if trace is None:
        return {"trace_id": None, "capture_status": "disabled", "error": None, "viewer_url": None}
    base_url = getattr(getattr(trace, "client", None), "base_url", None)
    viewer_url = f"{base_url.rstrip('/')}/" if isinstance(base_url, str) else None
    viewer_base = base_url if isinstance(base_url, str) else fallback_viewer_base
    try:
        record_pipeline(
            trace,
            retrieval,
            generation,
            root_event_id=root_event_id,
            pipeline_ms=pipeline_ms,
            question=question,
            final_answer=final_answer,
            case_mode=case_mode,
            audit_verdict=audit_verdict,
            blocked=blocked,
        )
        if linked_decision is not None:
            record_linked_decision(trace, linked_decision, parent_event_id=root_event_id)
        result = trace.finish()
        trace_id = getattr(result, "trace_id", None)
        if linked_decision is not None and linked_decision.get("trace_id"):
            linked_decision["generic_trace_id"] = trace_id
            linked_decision["viewer_url"] = _viewer_link(
                viewer_base,
                case_id=str(linked_decision.get("case_id") or ""),
                decision_trace_id=str(linked_decision["trace_id"]),
                generic_trace_id=trace_id if isinstance(trace_id, str) else None,
            )
        return {
            "trace_id": trace_id,
            "capture_status": getattr(result, "capture_status", "failed"),
            "error": getattr(result, "error", None),
            "viewer_url": viewer_url,
        }
    except Exception as exc:
        LOGGER.warning("TrustChain capture failed open: %s", exc)
        return {"trace_id": None, "capture_status": "failed", "error": str(exc), "viewer_url": viewer_url}


def create_app(
    *,
    index: Any | None = None,
    generator: Callable[[str, list[dict[str, str]], list[dict[str, Any]]], GenerationResult] = generate_answer,
    trace_client: Any = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        active_index = index or RAGIndex()
        if not getattr(active_index, "built", True):
            active_index.build()
        app.state.rag_index = active_index
        yield

    app = FastAPI(title="Local RBI RAG Chatbot", version="0.1.0", lifespan=lifespan)

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        active_index = getattr(app.state, "rag_index", None)
        return {
            "status": "ok",
            "retrieval_mode": getattr(active_index, "mode", "not_built"),
            "rule_count": len(getattr(active_index, "rules", [])),
            **provider_configuration(),
            "trace_enabled": bool(trace_client or os.environ.get("TRUSTCHAIN_TRACE_URL")),
        }

    @app.post("/api/chat")
    def chat(payload: ChatRequest) -> dict[str, Any]:
        request_started = time.perf_counter()
        question = payload.question.strip()
        if not question:
            raise HTTPException(status_code=422, detail="question must not be blank")

        active_index = app.state.rag_index
        recent_user_turns = [turn.content for turn in payload.history if turn.role == "user"][-2:]
        retrieval_query = " ".join([*recent_user_turns, question])
        history = [turn.model_dump() for turn in payload.history]
        trace = None
        try:
            trace = start_trace(trace_client, capture_content=payload.capture_content)
        except Exception as exc:
            LOGGER.warning("TrustChain trace initialization failed open: %s", exc)

        linked_decision: dict[str, Any] | None = None
        decision_base = _decision_api_base()
        requested_case = (payload.case_id or "").strip()
        scenario: dict[str, Any] | None = None
        if requested_case:
            if requested_case.lower() == "auto":
                scenario = extract_chat_signals(
                    question,
                    requested_case=requested_case,
                    requested_action=payload.proposed_action,
                    requested_time=payload.context_time,
                )
            else:
                scenario = extract_chat_signals(
                    question,
                    requested_case=requested_case,
                    requested_action=payload.proposed_action or "outbound_call",
                    requested_time=payload.context_time or datetime.now(IST).isoformat(timespec="seconds"),
                )
            if not scenario.get("should_audit", True):
                linked_decision = None
            elif decision_base is None:
                linked_decision = {
                    "status": "unavailable",
                    "case_id": scenario["case_id"],
                    "error": "decision_api_not_configured",
                }
            else:
                try:
                    run_kwargs: dict[str, Any] = {
                        "case_id": scenario["case_id"],
                        "proposed_action": scenario["proposed_action"],
                        "context_time": scenario["context_time"],
                    }
                    if scenario["adversarial_draft"] is not None:
                        run_kwargs["adversarial_draft"] = scenario["adversarial_draft"]
                    if scenario.get("case_context") is not None:
                        run_kwargs["case_context"] = scenario["case_context"]
                    decision = _run_decision(decision_base, **run_kwargs)
                    linked_decision = {"status": "linked", "scenario_label": scenario["label"], **decision}
                except Exception as exc:
                    LOGGER.warning("Linked decision failed open: %s", exc)
                    linked_decision = {
                        "status": "unavailable",
                        "case_id": scenario["case_id"],
                        "error": str(exc)[:200],
                    }

        pipeline_event_id = str(uuid.uuid4())
        pipeline_started = time.perf_counter()
        try:
            retrieval = active_index.retrieve(retrieval_query)
            generation = generator(question, history, retrieval["hits"])
        except Exception as exc:
            trace_id = None
            if trace is not None:
                try:
                    pipeline_ms = round((time.perf_counter() - pipeline_started) * 1000, 3)
                    trace.record(
                        event_id=pipeline_event_id,
                        kind="application",
                        name="chat_request",
                        status="error",
                        attributes={"error_type": type(exc).__name__, "pipeline_duration_ms": pipeline_ms},
                    )
                    trace.record(
                        kind="error",
                        name="chat_pipeline",
                        parent_event_id=pipeline_event_id,
                        status="error",
                        attributes={"error_type": type(exc).__name__},
                    )
                    result = trace.finish(status="partial")
                    trace_id = getattr(result, "trace_id", None)
                except Exception:
                    LOGGER.warning("Could not close partial TrustChain trace")
            LOGGER.exception("Chat pipeline failed")
            headers = {"X-TrustChain-Trace-ID": trace_id} if isinstance(trace_id, str) else None
            raise HTTPException(
                status_code=500,
                detail="The local chat pipeline failed",
                headers=headers,
            ) from exc

        pipeline_ms = round((time.perf_counter() - pipeline_started) * 1000, 3)
        run_info: dict[str, Any] | None = None
        if (
            linked_decision is not None
            and linked_decision.get("status") == "linked"
            and scenario is not None
            and decision_base
        ):
            run_info = _record_chat_agent_run(
                decision_base,
                scenario=scenario,
                decision=linked_decision,
                retrieval=retrieval,
                generation=generation,
            )
            if run_info:
                for k in ("run_id", "run_verdict", "run_url"):
                    if k in run_info:
                        linked_decision[k] = run_info[k]

        eval_res = (run_info or {}).get("eval_res")
        visible_answer, reply_gated = (
            _gate_visible_answer(
                generation.answer,
                scenario=scenario,
                decision=linked_decision,
                eval_res=eval_res,
            )
            if scenario is not None
            else (generation.answer, False)
        )
        why_chosen = (run_info or {}).get("why_chosen")
        if why_chosen is None and linked_decision and linked_decision.get("status") == "linked":
            why_chosen = build_why_chosen(
                decision=linked_decision,
                eval_res=eval_res,
                alternatives=build_rejected_alternatives(
                    proposed_action=scenario["proposed_action"] if scenario else "outbound_call",
                    rule_ids=list((linked_decision.get("policy") or {}).get("rule_ids") or []),
                    conflicts=list(linked_decision.get("conflicts") or []),
                    gate_passed=linked_decision.get("citation_gate_passed") is not False,
                    gate_result=linked_decision.get("citation_gate_result"),
                    missing_fields=list(linked_decision.get("missing_fields") or []),
                    route=str(linked_decision.get("route") or ""),
                ),
            )
        what_learnt = (run_info or {}).get("what_learnt") or format_what_learnt(eval_res)

        capture_started = time.perf_counter()
        capture = _trace_result(
            trace,
            retrieval,
            generation,
            root_event_id=pipeline_event_id,
            pipeline_ms=pipeline_ms,
            linked_decision=linked_decision,
            fallback_viewer_base=decision_base,
            question=question,
            final_answer=visible_answer,
            case_mode=requested_case or "none",
            audit_verdict=(why_chosen or {}).get("verdict"),
            blocked=reply_gated or bool((linked_decision or {}).get("blocked")),
        )
        trace_capture_ms = round((time.perf_counter() - capture_started) * 1000, 3) if trace is not None else None
        request_ms = round((time.perf_counter() - request_started) * 1000, 3)
        if (
            linked_decision is not None
            and linked_decision.get("status") == "linked"
            and not linked_decision.get("viewer_url")
            and linked_decision.get("trace_id")
        ):
            linked_decision["viewer_url"] = _viewer_link(
                decision_base,
                case_id=str(linked_decision.get("case_id") or requested_case),
                decision_trace_id=str(linked_decision["trace_id"]),
                generic_trace_id=None,
            )
        linked_public = (
            {
                key: value
                for key, value in linked_decision.items()
                if key not in ("spans", "eval_res")
            }
            if linked_decision is not None
            else None
        )
        base_viewer = decision_base.rstrip("/") if decision_base else None
        trace_url = (
            f"{base_viewer}/workbench?{urlencode({'view': 'traces', 'trace': capture['trace_id'], 'project_id': 'rbi-rag-chatbot-demo'})}"
            if base_viewer and capture.get("trace_id")
            else None
        )
        audit_payload = (
            {
                "gated": reply_gated,
                "why_chosen": why_chosen,
                "what_learnt": what_learnt,
                "missing_fields": (why_chosen or {}).get("missing_fields", []),
                "conflicts": (why_chosen or {}).get("conflicts", []),
                "run_id": (linked_decision or {}).get("run_id"),
                "run_verdict": (linked_decision or {}).get("run_verdict"),
                "run_url": (linked_decision or {}).get("run_url"),
                "viewer_url": (linked_decision or {}).get("viewer_url"),
                "trace_url": trace_url,
                "calibration_url": f"{base_viewer}/workbench?view=calibration" if base_viewer else None,
                "decision_trace_id": (linked_decision or {}).get("trace_id"),
            }
            if linked_decision and linked_decision.get("status") == "linked"
            else None
        )
        return {
            "answer": visible_answer,
            "sources": [
                {
                    "rule_id": hit["rule_id"],
                    "title": hit.get("title", ""),
                    "text": hit.get("text_verbatim", ""),
                    "source_url": hit.get("source_url"),
                    "rank_score": hit.get("rank_score"),
                }
                for hit in retrieval["hits"]
            ],
            "metrics": {
                "retrieval_mode": retrieval["mode"],
                "stage_durations_ms": retrieval["stage_durations_ms"],
                "stage_methods": retrieval.get("stage_methods", {}),
                "candidate_counts": retrieval["candidate_counts"],
                "generation_ms": generation.duration_ms if generation.provider and len(generation.provider_attempts) == 1 else None,
                "provider_attempt_ms": generation.duration_ms,
                "pipeline_ms": pipeline_ms,
                "trace_capture_ms": trace_capture_ms,
                "request_ms": request_ms,
                "provider": generation.provider,
                "model": generation.model,
                "input_tokens": generation.input_tokens,
                "output_tokens": generation.output_tokens,
                "generation_status": generation.status,
                "fallback_reason": generation.fallback_reason,
                "provider_attempts": list(generation.provider_attempts),
                "citation_check": generation.citation_check,
                "context_precision": None,
                "context_precision_status": "unmeasured_no_labeled_relevance_judgments",
                "stage_reasons": retrieval.get("stage_reasons", {}),
            },
            "trace": capture,
            "linked_decision": linked_public,
            "audit": audit_payload,
        }

    @app.post("/api/outcome")
    def submit_outcome(payload: OutcomeSubmitRequest) -> dict[str, Any]:
        decision_base = _decision_api_base()
        if not decision_base:
            raise HTTPException(status_code=503, detail="decision_api_not_configured")
        if not payload.run_id and not payload.decision_trace_id:
            raise HTTPException(status_code=422, detail="run_id or decision_trace_id required")

        positive = payload.actual == "paid"
        run_out: dict[str, Any] | None = None
        decision_out: dict[str, Any] | None = None
        decision_outcome_status = "not_submitted"

        if payload.run_id:
            try:
                run_out = _api_post(
                    decision_base,
                    f"/api/v1/runs/{payload.run_id}/outcome",
                    {"actual": payload.actual, "success": positive, "notes": payload.notes},
                )
            except RuntimeError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
        if payload.decision_trace_id:
            try:
                decision_out = _api_post(
                    decision_base,
                    "/api/v1/outcomes",
                    {
                        "trace_id": payload.decision_trace_id,
                        "actual": payload.actual,
                        "notes": payload.notes,
                    },
                )
                decision_outcome_status = "recorded"
            except RuntimeError as exc:
                if "NO_PREDICTION" in str(exc) or "OUTCOME_ALREADY_RECORDED" in str(exc) or "409" in str(exc):
                    decision_outcome_status = "skipped_no_prediction" if "NO_PREDICTION" in str(exc) else "already_recorded"
                else:
                    decision_outcome_status = f"error: {exc}"

        learned = (run_out or {}).get("learned") or {}
        src_obj = run_out or decision_out or {}
        attr_obj = (decision_out or {}).get("attribution") or {}
        return {
            "status": "ok",
            "what_learnt": {
                "run_id": payload.run_id,
                "decision_trace_id": payload.decision_trace_id,
                "actual": payload.actual,
                "success": src_obj.get("success", positive),
                "brier_error": src_obj.get("brier_error"),
                "attributed_step_id": (run_out or {}).get("attributed_step_id"),
                "attributed_node": (run_out or {}).get("attributed_node") or attr_obj.get("attributed_node"),
                "attribution_reason": (run_out or {}).get("attribution_reason") or attr_obj.get("reason"),
                "blamed_source": learned.get("blamed_source"),
                "lesson": learned.get("lesson"),
                "source_weights": learned.get("source_weights") or {},
                "promoted_eval": learned.get("promoted_eval"),
                "decision_outcome_status": decision_outcome_status,
                "bucket": src_obj.get("bucket"),
            },
        }

    @app.post("/api/promote")
    def promote_run_eval(payload: PromoteSubmitRequest) -> dict[str, Any]:
        decision_base = _decision_api_base()
        if not decision_base:
            raise HTTPException(status_code=503, detail="decision_api_not_configured")
        return _api_post(decision_base, f"/api/v1/evals/promote/{payload.run_id}", {})

    return app


app = create_app()
