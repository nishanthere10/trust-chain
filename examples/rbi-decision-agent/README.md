# SDK-linked decision demo

This small caller demonstrates the existing Python SDK against TrustChain's
synthetic decision and outcome APIs. It is an integration example, not a new
SDK feature: the caller explicitly links the returned legacy decision ID to a
generic SDK trace. The RBI Q&A chatbot remains a separate compatibility demo.

**Use a disposable local database only.** The decision endpoint appends a
signed record; `--synthetic-outcome` explicitly appends an outcome and changes
the matching calibration sample count. Do not point this example at production
or real borrower data. Every case and outcome in this example is synthetic.

## Run it locally

Start an isolated, seeded TrustChain server in one terminal. From
`trustchain/server/`, configure a temporary database and the HMAC key through
your shell environment, then run:

```powershell
uv run trustchain serve --host 127.0.0.1 --port 8000 --seed-demo
```

Install the Python SDK from this checkout; no package publication is needed:

```powershell
python -m pip install ../../trustchain/packages/sdk-py
```

From this directory, run one conflict + policy + synthetic outcome journey:

```powershell
python demo.py --case-id C-0006 --action in_person_visit --context-time 2026-12-02T10:00:00+05:30 --synthetic-outcome paid
```

The label is a **synthetic test outcome**, not an observed payment. Omit
`--synthetic-outcome` to leave the outcome unavailable. The runner prints the
legacy decision ID and generic SDK trace ID separately, plus the capture state.

### Environment

| Variable | Default | Purpose |
|---|---|---|
| `TRUSTCHAIN_SERVER_URL` | `http://127.0.0.1:8000` | Existing decision/outcome API base URL |
| `TRUSTCHAIN_TRACE_URL` | Same as server URL | Generic trace API base URL |
| `TRUSTCHAIN_PROJECT_ID` | `synthetic-rbi-decision-demo` | Generic trace project identity |
| `TRUSTCHAIN_API_TOKEN` | Unset | Bearer token for the decision/outcome API; also used for capture unless overridden |
| `TRUSTCHAIN_TRACE_API_TOKEN` | `TRUSTCHAIN_API_TOKEN` | Optional separate bearer token for generic trace capture |
| `TRUSTCHAIN_TRACE_TIMEOUT_SECONDS` | `1` | Existing SDK per-request network timeout; capture remains non-strict/fail-open |

Use `--no-capture` to compare the decision path without SDK transport. Set
`TRUSTCHAIN_TRACE_API_TOKEN` to an invalid value to test capture-auth failure
without changing the token used for decision/outcome requests. An unavailable or
stalled trace endpoint reports capture failure without replacing a successful
decision. The SDK timeout is per HTTP request, not a total trace deadline. Do not
put tokens in command-line URLs or the browser URL.

## Inspect the saved records

Open <http://127.0.0.1:8000/?view=traces>, enter the API token in the session
field if the server requires one, and refresh the trace list. Select
`rbi-decision-agent`, then choose **Open linked decision**. The Decision
Inspector loads the saved signed trace and outcome; opening it does **not** run
a new decision. Use **Return to SDK trace** to go back to the generic recorded
events.

The generic event `legacy_decision_trace_id` is the actual ID returned by the
decision API. It is distinct from the SDK trace ID. The stage events are
recorded from the decision API's returned span list after the request completes:
order, status, summary, and duration come from that response. Their timestamps
are SDK capture timestamps, not per-stage start times. The client-observed API
request duration and server-measured `e2e_ms` are shown as separate values.

The outcome event stores only the explicitly selected synthetic label, server
verification status, and the verified calibration bucket's sample count before
and after the record. It does not store the chatbot prompt, generated answer,
borrower name, outcome notes, or secrets. The demo does not report accuracy,
real-world learning, or answer quality. Heuristic attribution remains partial.

## Tests

With the SDK installed, run:

```powershell
python -m unittest discover -s tests -v
```

The full integration/browser verifier is [`../../.forge/verify-sdk-linked-decision.py`](../../.forge/verify-sdk-linked-decision.py).
It uses a temporary seeded database and synthetic HMAC/token values, builds and
installs a local SDK wheel into a temporary consumer environment, and drives the
real viewer in Edge. It does not publish a package or touch the normal local DB.
