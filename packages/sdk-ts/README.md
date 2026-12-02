# trustchain-ai (TypeScript / npm SDK)

Model-agnostic, domain-agnostic trust, policy gating, reasoning provenance, and cryptographic trace verification for AI agents.

## Install

```bash
npm install trustchain-ai
```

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

```bash
npx trustchain-ai init
npx trustchain-ai verify
npx trustchain-ai inspect <run_id>
npx trustchain-ai mcp-config
```
