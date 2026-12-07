from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
import uuid
from urllib.parse import urlsplit
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Iterator, Literal

ContentMode = Literal["metadata_only", "opt_in"]
CaptureStatus = Literal["complete", "partial", "failed"]
EventStatus = Literal["started", "ok", "error", "skipped"]

_SECRET_KEY = re.compile(
    r"(?:^|[^a-z0-9])(?:authorization|api[_-]?key|apikey|access[_-]?token|"
    r"refresh[_-]?token|token|password|secret|client[_-]?secret|clientsecret|"
    r"cookie|set[_-]?cookie|session(?:[_-]?(?:id|key|token))?|csrf|xsrf)(?=$|[^a-z0-9])",
    re.I,
)
_API_KEY_VALUE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,})\b")
_BEARER_VALUE = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]+=*", re.I)
_BATCH_SIZE = 10


def _redact(value: Any, key: str = "") -> Any:
    if _SECRET_KEY.search(key):
        return "[REDACTED:SECRET]"
    if isinstance(value, str):
        value = _BEARER_VALUE.sub("Bearer [REDACTED:SECRET]", value)
        return _API_KEY_VALUE.sub("[REDACTED:SECRET]", value)
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, dict):
        return {str(child_key): _redact(child, str(child_key)) for child_key, child in value.items()}
    return value


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class TraceResult:
    trace_id: str | None
    capture_status: CaptureStatus
    error: str | None = None


class DebugTraceClient:
    """Small, passive client for the generic TrustChain trace API."""

    def __init__(
        self,
        *,
        base_url: str,
        project_id: str,
        app_name: str,
        api_token: str | None = None,
        content_mode: ContentMode = "metadata_only",
        metadata: dict[str, Any] | None = None,
        timeout: float = 5.0,
        strict_capture: bool = False,
    ) -> None:
        if not base_url or not project_id or not app_name:
            raise ValueError("base_url, project_id, and app_name are required")
        if content_mode not in ("metadata_only", "opt_in"):
            raise ValueError("content_mode must be metadata_only or opt_in")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if urlsplit(base_url).scheme not in ("http", "https"):
            raise ValueError("base_url must use HTTP or HTTPS")
        self.base_url = base_url.rstrip("/")
        self.project_id = project_id
        self.app_name = app_name
        self.api_token = api_token
        self.content_mode = content_mode
        self.metadata = metadata or {}
        self.timeout = timeout
        self.strict_capture = strict_capture

    def start_trace(self, metadata: dict[str, Any] | None = None) -> DebugTraceHandle:
        return DebugTraceHandle(self, metadata or {})


class DebugTraceHandle:
    def __init__(self, client: DebugTraceClient, metadata: dict[str, Any]) -> None:
        self.client = client
        self.started_at = _now()
        self.idempotency_key = str(uuid.uuid4())
        self.trace_id: str | None = None
        self.capture_status: CaptureStatus = "complete"
        self.capture_error: str | None = None
        self.complete = False
        self._events: list[dict[str, Any]] = []
        self._manifest = {
            "project_id": client.project_id,
            "app_name": client.app_name,
            "started_at": self.started_at,
            "content_mode": client.content_mode,
            "metadata": _redact({**client.metadata, **metadata}),
        }

    def record(
        self,
        *,
        kind: str,
        name: str,
        status: EventStatus = "ok",
        event_id: str | None = None,
        parent_event_id: str | None = None,
        started_at: str | None = None,
        ended_at: str | None = None,
        duration_ms: float | None = None,
        provider: str | None = None,
        model: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        error: str | dict[str, Any] | None = None,
        input: Any = None,
        output: Any = None,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        if self.complete:
            self._capture_error(ValueError("Cannot record events after the trace is complete"))
            return
        if not kind.strip() or not name.strip():
            self._capture_error(ValueError("event kind and name are required"))
            return
        event: dict[str, Any] = {
            "event_id": event_id or str(uuid.uuid4()),
            "parent_event_id": parent_event_id,
            "kind": kind,
            "name": name,
            "status": status,
            "started_at": started_at or _now(),
            "ended_at": ended_at,
            "duration_ms": duration_ms,
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "error": error,
            "attributes": attributes or {},
        }
        if self.client.content_mode == "opt_in":
            event["input"] = input
            event["output"] = output
        try:
            clean_event = _redact(event)
            encoded = json.dumps(clean_event, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(encoded) > 4096:
                raise ValueError("Debug event exceeds the 4 KiB event limit and was not captured")
            self._events.append(clean_event)
        except (TypeError, ValueError) as exc:
            self._capture_error(exc)

    @contextmanager
    def span(
        self,
        *,
        kind: str,
        name: str,
        parent_event_id: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        input: Any = None,
        attributes: dict[str, Any] | None = None,
    ) -> Iterator[None]:
        started_at = _now()
        start = time.perf_counter()
        try:
            yield
        except BaseException as exc:
            self.record(
                kind=kind,
                name=name,
                status="error",
                parent_event_id=parent_event_id,
                started_at=started_at,
                ended_at=_now(),
                duration_ms=(time.perf_counter() - start) * 1000,
                provider=provider,
                model=model,
                error=str(exc),
                input=input,
                attributes=attributes,
            )
            raise
        else:
            self.record(
                kind=kind,
                name=name,
                status="ok",
                parent_event_id=parent_event_id,
                started_at=started_at,
                ended_at=_now(),
                duration_ms=(time.perf_counter() - start) * 1000,
                provider=provider,
                model=model,
                input=input,
                attributes=attributes,
            )

    @asynccontextmanager
    async def async_span(
        self,
        *,
        kind: str,
        name: str,
        parent_event_id: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        input: Any = None,
        attributes: dict[str, Any] | None = None,
    ) -> AsyncIterator[None]:
        started_at = _now()
        start = time.perf_counter()
        try:
            yield
        except BaseException as exc:
            self.record(
                kind=kind,
                name=name,
                status="error",
                parent_event_id=parent_event_id,
                started_at=started_at,
                ended_at=_now(),
                duration_ms=(time.perf_counter() - start) * 1000,
                provider=provider,
                model=model,
                error=str(exc),
                input=input,
                attributes=attributes,
            )
            raise
        else:
            self.record(
                kind=kind,
                name=name,
                status="ok",
                parent_event_id=parent_event_id,
                started_at=started_at,
                ended_at=_now(),
                duration_ms=(time.perf_counter() - start) * 1000,
                provider=provider,
                model=model,
                input=input,
                attributes=attributes,
            )

    def flush(self) -> TraceResult:
        try:
            self._ensure_created()
            while self._events:
                batch = self._events[:_BATCH_SIZE]
                self._request(f"/{self.trace_id}/events", "POST", {"events": batch})
                del self._events[: len(batch)]
            return TraceResult(self.trace_id, self.capture_status, self.capture_error)
        except Exception as exc:
            self._capture_error(exc)
            return self._result_for(exc)

    def finish(self, status: CaptureStatus = "complete") -> TraceResult:
        flushed = self.flush()
        if flushed.capture_status == "failed" or not self.trace_id:
            return flushed
        final_status: CaptureStatus = "partial" if status == "complete" and self.capture_status == "partial" else status
        try:
            self._request(f"/{self.trace_id}/complete", "POST", {"capture_status": final_status})
            self.complete = True
            self.capture_status = final_status
            return TraceResult(self.trace_id, final_status, self.capture_error)
        except Exception as exc:
            self._capture_error(exc)
            return self._result_for(exc)

    def _ensure_created(self) -> None:
        if self.trace_id:
            return
        response = self._request("", "POST", self._manifest, {"Idempotency-Key": self.idempotency_key})
        trace_id = response.get("trace_id")
        if not isinstance(trace_id, str):
            raise RuntimeError("Trace API returned no trace_id")
        self.trace_id = trace_id

    def _request(
        self,
        suffix: str,
        method: str,
        body: dict[str, Any],
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json", "Content-Type": "application/json", **(extra_headers or {})}
        if self.client.api_token:
            headers["Authorization"] = f"Bearer {self.client.api_token}"
        request = urllib.request.Request(
            f"{self.client.base_url}/api/v1/debug/traces{suffix}",
            data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.client.timeout) as response:
                if response.status == 204:
                    return {}
                payload = response.read()
                return json.loads(payload) if payload else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Trace capture HTTP {exc.code}: {detail}") from exc

    def _capture_error(self, error: Exception) -> None:
        self.capture_status = "partial"
        self.capture_error = str(error)
        if self.client.strict_capture:
            raise error

    def _result_for(self, error: Exception) -> TraceResult:
        if self.client.strict_capture:
            raise error
        return TraceResult(self.trace_id, "partial" if self.trace_id else "failed", str(error))
