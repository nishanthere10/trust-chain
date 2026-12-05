from __future__ import annotations

import logging
import os
import time
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from chatbot.generation import GenerationResult, generate_answer, provider_configuration
from chatbot.rag import RAGIndex
from chatbot.tracing import record_pipeline, start_trace

LOGGER = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _load_local_env() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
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


_load_local_env()


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=8)


def _trace_result(
    trace: Any,
    retrieval: dict[str, Any],
    generation: GenerationResult,
    *,
    root_event_id: str,
    pipeline_ms: float,
) -> dict[str, Any]:
    if trace is None:
        return {"trace_id": None, "capture_status": "disabled", "error": None, "viewer_url": None}
    base_url = getattr(getattr(trace, "client", None), "base_url", None)
    viewer_url = f"{base_url.rstrip('/')}/" if isinstance(base_url, str) else None
    try:
        record_pipeline(
            trace,
            retrieval,
            generation,
            root_event_id=root_event_id,
            pipeline_ms=pipeline_ms,
        )
        result = trace.finish()
        return {
            "trace_id": getattr(result, "trace_id", None),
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
            trace = start_trace(trace_client)
        except Exception as exc:
            LOGGER.warning("TrustChain trace initialization failed open: %s", exc)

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
        capture_started = time.perf_counter()
        capture = _trace_result(
            trace,
            retrieval,
            generation,
            root_event_id=pipeline_event_id,
            pipeline_ms=pipeline_ms,
        )
        trace_capture_ms = round((time.perf_counter() - capture_started) * 1000, 3) if trace is not None else None
        request_ms = round((time.perf_counter() - request_started) * 1000, 3)
        return {
            "answer": generation.answer,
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
        }

    return app


app = create_app()
