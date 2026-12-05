# Get started with TrustChain

Add **explicit traces** around work your application already performs. TrustChain is **passive**: it does not call your model, rerun tools, or change your app’s result.

## 1. Start the local server

From the repository root, open a terminal:

```powershell
cd trustchain/server
uv sync
uv run trustchain serve --host 127.0.0.1 --port 8000
```

Keep the server bound to **loopback** for local development. A non-loopback deployment needs `TRUSTCHAIN_API_TOKEN` and network controls. Set `TRUSTCHAIN_HMAC_KEY` through the environment; never paste a real key into source or trace data.

## 2. Install an SDK from the checkout

The packages are in this repository. The TypeScript package is **not published under the public npm name yet**; public PyPI availability has not been checked.

Install Python from the repository root:

```bash
pip install ./trustchain/packages/sdk-py
```

Or build the TypeScript tarball from the repository root:

```bash
cd trustchain/packages/sdk-ts
npm ci
npm run build
npm pack
```

Install the generated tarball from your application directory:

```bash
npm install ./trustchain-ai-0.2.0.tgz
```

## 3. Wrap one operation

Python example; replace `run_model` with the call your app already makes:

```python
from trustchain_debug import DebugTraceClient

traces = DebugTraceClient(
    base_url="http://127.0.0.1:8000",
    project_id="my-app",
    app_name="assistant",
)
trace = traces.start_trace(metadata={"environment": "development"})

with trace.span(kind="model", name="answer"):
    answer = run_model()

capture = trace.finish()
print(capture.trace_id, capture.capture_status)
```

`span()` measures elapsed wall-clock time around the wrapped call and re-raises the same application exception. **Only work you wrap is captured.** See the [TypeScript SDK](../trustchain/packages/sdk-ts/README.md) for its async equivalent.

## 4. Inspect the trace

Open <http://127.0.0.1:8000/> and find the trace by its returned ID. A successful SDK call does not mean the trace is complete: check `capture_status` and confirm the operations you expected are present.

## Before sending data

- **Metadata-only is the default.** Content capture requires explicit opt-in.
- **Attributes are still your data.** Do not add prompts, retrieved passages, answers, credentials, or personal information without reviewing that data flow.
- **Missing is not zero.** Leave unavailable token counts, durations, and scores unset.
- **Integrity is not truth.** HMAC verification detects changes to signed stored records; it does not prove measurements are correct or instrumentation is complete.

For agent clients and MCP-specific setup, use [Agents & MCP](agent-guide.md).