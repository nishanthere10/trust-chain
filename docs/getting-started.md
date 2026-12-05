# Get started with TrustChain

Add **explicit traces** around work your application already performs. The SDK is passive: it records instrumented events for inspection and **read-only replay**; it does not call your model, rerun tools, or change your app’s result.

## You’ll need

- Python 3.12 and [uv](https://docs.astral.sh/uv/) to run the self-hosted server.
- This repository checkout. Public registry installation is not the documented path yet; see each SDK README for the current package status.

## 1. Start the local server

From the repository root, open a terminal:

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Keep the server bound to **loopback** for local development. Non-loopback access needs `TRUSTCHAIN_API_TOKEN` and network controls. Set `TRUSTCHAIN_HMAC_KEY` through the environment; never paste a real key into source, trace data, or screenshots.

## 2. Install the Python SDK from the checkout

From the repository root, in a second terminal:

```powershell
python -m pip install ./trustchain/packages/sdk-py
```

For TypeScript, build and pack the local SDK from `trustchain/packages/sdk-ts`; the [TypeScript SDK README](../trustchain/packages/sdk-ts/README.md) has the exact steps. The last recorded npm registry check for `trustchain-ai` returned 404 on 4 Dec 2026; recheck before relying on a public install.

## 3. Wrap one operation

Replace `call_your_model()` with the existing function in your app:

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant",
)
trace = traces.start_trace(metadata={"environment": "development"})

try:
    with trace.span(kind="model", name="answer"):
        answer = call_your_model()
finally:
    capture = trace.finish()

print(capture.trace_id, capture.capture_status)
```

`span()` measures elapsed wall-clock time around the wrapped call and re-raises the same application exception. `finish()` reports capture status and fails open on transport errors by default. **Only work you wrap is captured.**

## 4. Inspect the saved trace

Open <http://127.0.0.1:8000/>. With no generic traces, the viewer starts at **Connect an app**; after your SDK sends an event, it opens the project workspace. Use the project selector to scope the trace list, search by app or trace ID, and open the trace matching the ID printed by your app. The connection check makes a real read-only API request and does not create a trace or prove the app can write. Check `capture_status` and confirm the expected operations are present; an SDK call does not imply complete instrumentation.

## Before sending data

- **Metadata-only is the default.** Content capture requires explicit opt-in.
- **Attributes are still your data.** Review them before capture; redaction is not comprehensive PII detection.
- **Missing is not zero.** Leave unavailable token counts, durations, and scores unset.
- **Integrity is not truth.** HMAC detects changes to signed stored records; it does not prove measurements are correct or instrumentation is complete.

For agents, MCP setup, and integration gotchas, read [Agents & MCP](agent-guide.md). To see the explicitly linked synthetic decision/outcome journey, open the [linked decision example](../examples/rbi-decision-agent/README.md).
