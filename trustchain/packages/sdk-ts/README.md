# TrustChain AI — TypeScript SDK

The passive trace API records explicitly instrumented, domain-agnostic events to a local or self-hosted TrustChain server. It does not call model providers, enforce policy, evaluate answer quality, or change an application's result. The policy-enforcing agent-run APIs below are a separate compatibility surface.

As checked on 4 Dec 2026, `npm view trustchain-ai version` returned registry 404, so this package is not currently available at that public npm name. Build and consume it from this repository checkout:

```powershell
cd trustchain/packages/sdk-ts
npm ci
npm run build
npm pack
```

`npm pack` writes `trustchain-ai-0.2.0.tgz` in the SDK directory. Copy the archive into your application directory, then run:

```powershell
npm install ./trustchain-ai-0.2.0.tgz
```

For the generic SDK integration details, privacy defaults, custom metrics, and evaluation boundaries, see [`../../../docs/developer-guide.md`](../../../docs/developer-guide.md).

## Passive generic trace capture

Record instrumented steps from an existing TypeScript app without invoking policy gates or changing application behavior. `debugTrace` is opt-in, uses a local/self-hosted API URL, and defaults to metadata-only capture.

```ts
import { createTrustChain } from "trustchain-ai";

const tc = createTrustChain({
  projectId: "checkout-service",
  debugTrace: {
    baseUrl: "http://127.0.0.1:8000",
    appName: "checkout-assistant",
    apiToken: process.env.TRUSTCHAIN_API_TOKEN,
    // contentMode: "opt_in", // only if you intend to capture redacted content
  },
});

const trace = tc.startTrace({ environment: "development" });
const answer = await trace.span(
  { kind: "model", name: "draft-reply", provider: "openai", model: "gpt-4.1-mini" },
  () => callYourModel(),
);
const capture = await trace.finish(); // flushes events and marks complete/partial
console.log(answer, capture.traceId, capture.captureStatus);
```

`span()` returns the wrapped function's value and rethrows the same application error. Network writes are buffered until `flush()` or `finish()`; capture failures are fail-open by default and reported in the result. Set `strictCapture: true` only when capture failure should fail the host operation. `finish()` is terminal for that trace handle. Known secret-like fields and common API-key/bearer strings are redacted before buffering; this is not comprehensive PII detection. The API token is sent as a bearer header and is never persisted by the SDK.

Open the TrustChain viewer at `http://127.0.0.1:8000/`. With no generic traces, it opens **Connect an app**; after events arrive, it opens the latest recorded project workspace. The connection check confirms viewer read access only, not SDK write credentials. If the server requires a token, enter it in the viewer for the current session or configure the app’s bearer token in its environment.

The passive `startTrace()` path is separate from the policy-enforcing `startRun()` APIs below.

## Quickstart (Standalone Local Mode — Zero Python Required)

```ts
import { createTrustChain, traceStep } from "trustchain-ai";

const tc = createTrustChain({
  projectId: "my-coding-agent",
  pack: "coding_agent", // or "generic_agent" or path to ./pack.json
  hmacKey: process.env.TRUSTCHAIN_HMAC_KEY,
  // Optional: connect to the Python TrustChain server for Qdrant+FlashRank RAG & Kuzu graph lineage
  engineUrl: process.env.TRUSTCHAIN_ENGINE_URL,
});

const run = await tc.startRun({
  goal: "Fix checkout race condition and push safely",
  provider: "gemini",
  model: "gemini-2.5-flash",
});

await run.observe([
  { field: "target_files", value: ["src/checkout.ts"], source: "git_diff", trustTier: 2 },
  { field: "test_status", value: "failed", source: "test_runner", trustTier: 1 },
  { field: "claimed_test_status", value: "passed", source: "llm_memory", trustTier: 4 },
]);

const res = await traceStep(
  run,
  {
    actionName: "git_push",
    reasoning: "Checked memory vs Tier-1 test_runner before pushing.",
    alternativesConsidered: [
      { option: "fix_tests_first", rejectedReason: "Tried fast path" },
    ],
  },
  { branch: "main" },
  async () => "pushed",
);

console.log("Blocked?", res.blocked); // true — Tier 1 test_runner failed + conflict detected
console.log("Verified?", await run.verify());
```

## Model-Agnostic Adapters (Online + Local Ollama)

```ts
import { wrapOpenAICompat, trustchainVercelMiddleware } from "trustchain-ai";
```

- `wrapOpenAICompat(client, run)` works with OpenAI, Groq, OpenRouter, and local Ollama (`/v1`).
- `trustchainVercelMiddleware(run, { enforceGate: true })` hooks directly into Vercel AI SDK `wrapLanguageModel`.

## CLI

The CLI ships in the package. After installing the local package or tarball into your application, run from that application's directory:

```bash
npm exec trustchain-ai -- init
npm exec trustchain-ai -- verify
npm exec trustchain-ai -- inspect RUN_ID
npm exec trustchain-ai -- mcp-config
```

`RUN_ID` is the run identifier you want to inspect. The commands above use the locally installed binary; do not use them before installing the package.
