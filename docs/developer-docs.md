# Developer docs

TrustChain adds **explicit trace capture** to work your application already performs. The SDK records instrumented events for inspection and **read-only replay**; your app still owns model, tool, and policy behavior.

## Choose a path

| If you want to… | Start with… |
|---|---|
| Run TrustChain locally and capture a first trace | [Get started](getting-started.md) |
| Connect a coding agent or MCP client | [Agents & MCP](agent-guide.md) |
| Add trace calls to an existing app | [Integration guide](developer-guide.md) |
| Use TypeScript or Python | [TypeScript SDK](../trustchain/packages/sdk-ts/README.md) · [Python SDK](../trustchain/packages/sdk-py/README.md) |
| See a saved decision explicitly linked to a generic SDK trace | [Linked decision example](../examples/rbi-decision-agent/README.md) |
| Inspect event fields and HTTP routes | [Trace contract](adr/0001-domain-agnostic-debug-traces.md) · [Trace API](api-design.md) · [Storage schema](schema.md) |
| Review data handling and deployment boundaries | [Security & privacy](threat-model.md) |

## How capture works

1. **Instrument** a call or operation your application already owns.
2. **Capture** only fields your app supplies or measures; metadata-only is the default.
3. **Inspect** persisted events in the viewer. Playback is read-only and does not rerun work.

## The linked decision example

For the SNH-AI-05 demonstration, [`examples/rbi-decision-agent/`](../examples/rbi-decision-agent/README.md) explicitly correlates a generic Python SDK trace with an existing synthetic signed decision and outcome. One viewer journey connects evidence and provenance to the saved decision, the explicitly synthetic outcome, and verified calibration. This is a **caller-side example integration**; the SDK does not infer domain semantics or link arbitrary applications automatically. The isolated [RBI RAG chatbot](../apps/rbi-rag-chatbot/README.md) is a separate SDK compatibility example and does not make decisions.

## Important boundaries

- **Not an evaluator:** TrustChain does not calculate generic answer-quality scores.
- **Not an automatic observer:** only instrumented work is recorded; framework-wide auto-instrumentation is not included.
- **Not a policy decision-maker:** the generic trace SDK does not block, approve, score, or alter application results. Separate agent-run policy APIs are a different integration.
- **Measurements stay honest:** omit unavailable values instead of writing `0`; give custom values clear names, units, and provenance.
- **Review attributes before capture:** metadata and attributes are developer-supplied and can contain sensitive content even when content capture is disabled.
- **Registry status:** install SDKs from this repository checkout. The last npm check returned 404 for `trustchain-ai` on 4 Dec 2026; PyPI availability has not been verified.
