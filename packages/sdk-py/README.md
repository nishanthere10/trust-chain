# TrustChain AI passive trace SDK for Python

This small package records explicit, domain-agnostic spans to a self-hosted TrustChain debug-trace API. It does not run policy checks or re-execute work. Network writes happen only when `flush()` or `finish()` is called; capture failures are fail-open by default.

## Install from this repository

```bash
pip install ./packages/sdk-py
```

## Quickstart

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8080",
    project_id="my-app",
    app_name="assistant",
    api_token=None,  # Set for a protected or remote server.
    # content_mode="opt_in",  # Metadata-only is safer and is the default.
)
trace = traces.start_trace(metadata={"environment": "development"})

with trace.span(kind="model", name="answer", provider="openai", model="gpt-4.1-mini"):
    answer = call_your_model()

result = trace.finish()
print(result.trace_id, result.capture_status)
```

`finish()` returns capture status rather than raising on transport errors by default. Pass `strict_capture=True` only when the host app should treat capture failure as fatal. Content fields are omitted unless `content_mode="opt_in"`; known secret-like keys and common key strings are redacted before buffering. Redaction is defense in depth, not PII detection.

This SDK uses Python's standard library only. It does not persist API tokens or make provider calls.
