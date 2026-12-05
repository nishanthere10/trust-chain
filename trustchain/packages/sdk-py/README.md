# TrustChain AI passive trace SDK for Python

This small package records explicit, domain-agnostic spans to a self-hosted TrustChain debug-trace API. It does not run policy checks or re-execute work. Network writes happen only when `flush()` or `finish()` is called; capture failures are fail-open by default.

## Install from this repository

```bash
pip install ./trustchain/packages/sdk-py
```

## Quickstart

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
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

This SDK uses Python's standard library only. It does not persist API tokens or make provider calls. Registry publication has not been verified; install it from this repository checkout as shown above.

See [`../../../docs/developer-guide.md`](../../../docs/developer-guide.md) for TypeScript/Python integration patterns, custom metric provenance, evaluation boundaries, and privacy guidance.

Open the TrustChain viewer at `http://127.0.0.1:8000/`. With no generic traces, it opens **Connect an app**; after events arrive, it opens the latest recorded project workspace. The connection check confirms viewer read access only, not SDK write credentials. If the server requires a token, enter it in the viewer for the current session or configure the app’s bearer token in its environment.
