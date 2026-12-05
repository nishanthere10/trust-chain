# Developer docs

TrustChain adds **explicit trace capture** to work your application already performs. It records instrumented events for inspection and **read-only replay**; your app still owns model, tool, and policy behavior.

## Choose a path

| If you want to… | Start with… |
|---|---|
| Run TrustChain locally and capture a first trace | [Get started](getting-started.md) |
| Connect a coding agent or MCP client | [Agents & MCP](agent-guide.md) |
| Add trace calls to an existing app | [Integration guide](developer-guide.md) |
| Use TypeScript or Python | [TypeScript SDK](../trustchain/packages/sdk-ts/README.md) · [Python SDK](../trustchain/packages/sdk-py/README.md) |
| Inspect event fields and HTTP routes | [Trace event contract](adr/0001-domain-agnostic-debug-traces.md) · [Trace API](api-design.md) · [Storage schema](schema.md) |
| Review data handling and deployment boundaries | [Security & privacy](threat-model.md) |

## How the trace flow works

1. **Instrument** a call or operation you already own.
2. **Capture** the fields your application measures; metadata-only capture is the default.
3. **Inspect** persisted events in the viewer. Playback is read-only and does not rerun work.

## Important boundaries

- **Not an evaluator:** TrustChain does not calculate generic answer-quality scores.
- **Not a policy decision-maker:** the LLM writes text; deterministic application code owns gates and outcomes.
- **Measurements stay honest:** omit unavailable values instead of writing `0`; record units and provenance for custom values.
- **Keep sensitive content out:** metadata and attributes are developer-supplied. Review them before capture, even when redaction is enabled.
- **Package status:** install SDKs from this repository checkout; npm publication is pending.
