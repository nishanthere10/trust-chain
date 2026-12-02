import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import {
  GENESIS,
  anchorValue,
  canonicalJson,
  createTrustChain,
  parseHmacKey,
  signBlock,
  traceStep,
  trustchainVercelMiddleware,
  verifyChain,
  wrapOpenAICompat,
} from "../src/index.js";

const TEST_KEY = "0123456789abcdef".repeat(4);
const tempDirs: string[] = [];

function makeTempDir(): string {
  const dir = mkdtempSync(join(tmpdir(), "trustchain-sdk-"));
  tempDirs.push(dir);
  return dir;
}

afterEach(() => {
  while (tempDirs.length) {
    const dir = tempDirs.pop()!;
    rmSync(dir, { recursive: true, force: true });
  }
});

describe("TrustChain TS SDK (Option A Hybrid)", () => {
  it("matches Python canonical JSON and HMAC-SHA256 signatures byte-for-byte", () => {
    const payload = {
      z_last: [3, 1, 2],
      a_first: "café ₹10",
      nested: { b: true, a: null, c: 42 },
    };
    const tsCanonical = canonicalJson(payload);
    const key = parseHmacKey(TEST_KEY);
    const tsSig = signBlock(key, GENESIS, tsCanonical);
    const tsAnchor = anchorValue(key, tsSig);

    const pyExe = resolve(__dirname, "../../../trustchain-ai/.venv/Scripts/python.exe");
    if (existsSync(pyExe)) {
      const pyScript = [
        "import json, sys",
        "from app.domain.trace import canonical, sign_block, anchor_value, GENESIS",
        "obj = json.loads(sys.argv[1])",
        "b = canonical(obj)",
        "sig = sign_block(bytes.fromhex(sys.argv[2]), GENESIS, b)",
        "anc = anchor_value(bytes.fromhex(sys.argv[2]), sig)",
        "print(json.dumps({'canonical': b.decode('utf-8'), 'sig': sig, 'anchor': anc}))",
      ].join("; ");
      const raw = execFileSync(pyExe, ["-c", pyScript, JSON.stringify(payload), TEST_KEY], {
        cwd: resolve(__dirname, "../../../trustchain-ai"),
        encoding: "utf8",
      });
      const pyOut = JSON.parse(raw.trim());
      expect(tsCanonical).toBe(pyOut.canonical);
      expect(tsSig).toBe(pyOut.sig);
      expect(tsAnchor).toBe(pyOut.anchor);
    }
  });

  it("blocks unverified git_push, logs alternatives, verifies tamper, and attributes misses locally", async () => {
    const dir = makeTempDir();
    const tc = createTrustChain({
      projectId: "payments-api",
      pack: "coding_agent",
      hmacKey: TEST_KEY,
      storageDir: dir,
      defaultProvider: "openai",
      defaultModel: "gpt-4o-mini",
    });

    const run = await tc.startRun({ goal: "Deploy hotfix safely" });
    await run.observe([
      { field: "target_files", value: ["src/pay.ts"], source: "git_diff", trustTier: 2 },
      { field: "test_status", value: "failed", source: "test_runner", trustTier: 1 },
      { field: "claimed_test_status", value: "passed", source: "llm_memory", trustTier: 4 },
    ]);

    const blockedStep = await traceStep(
      run,
      {
        actionName: "git_push",
        reasoning: "Attempted push despite conflicting memory vs runner.",
        alternativesConsidered: [
          { option: "fix_failing_test_first", rejectedReason: "Tried fast path first" },
        ],
      },
      { branch: "main" },
      async () => "should_not_run",
    );

    expect(blockedStep.blocked).toBe(true);
    expect(blockedStep.output).toBeNull();
    expect(blockedStep.verdict.verdict).toBe("BLOCK");

    const verification = await run.verify();
    expect(verification.verified).toBe(true);
    expect(verification.blocks_checked).toBe(1);

    const outcome = await run.recordOutcome("build_broken", { success: false });
    expect(outcome.attribution_reason).toBe("conflict");

    // Mutate stored block -> tamper detection fails
    const storePath = join(dir, "store.json");
    const store = JSON.parse(readFileSync(storePath, "utf8"));
    store.blocks[0].payload_json = store.blocks[0].payload_json.replace("git_push", "deploy_prod");
    writeFileSync(storePath, JSON.stringify(store), "utf8");

    const broken = await run.verify();
    expect(broken.verified).toBe(false);
    expect(broken.reason).toBe("hmac_mismatch");
  });

  it("wraps OpenAI-compatible (online + Ollama) and Vercel AI SDK middleware cleanly", async () => {
    const dir = makeTempDir();
    const tc = createTrustChain({
      projectId: "assistant",
      pack: "generic_agent",
      hmacKey: TEST_KEY,
      storageDir: dir,
    });
    const run = await tc.startRun({ goal: "Answer user safely", model: "qwen2.5:7b", provider: "ollama" });
    await run.observe([{ field: "system_health", value: "ok", source: "system_state", trustTier: 1 }]);

    const fakeOpenAI = wrapOpenAICompat(
      {
        chat: {
          completions: {
            create: async () => ({
              model: "qwen2.5:7b",
              choices: [{ message: { content: "Checked health: all systems nominal." } }],
              usage: { prompt_tokens: 45, completion_tokens: 11 },
            }),
          },
        },
      },
      run,
      { provider: "ollama" },
    );
    await fakeOpenAI.chat.completions.create({ model: "qwen2.5:7b", messages: [] });

    const mw = trustchainVercelMiddleware(run, { provider: "gemini", modelId: "gemini-2.5-flash", enforceGate: true });
    const gen = await mw.wrapGenerate({
      params: { prompt: "Summarize" },
      doGenerate: async () => ({
        text: "Summary ready.",
        usage: { inputTokens: 20, outputTokens: 5 },
      }),
    });
    expect(gen.text).toBe("Summary ready.");

    const explained = await run.explain();
    expect(explained.steps_summary).toHaveLength(2);
    expect((await run.verify()).verified).toBe(true);
  });

  it("falls back to local engine in hybrid mode when remote server is unreachable", async () => {
    const dir = makeTempDir();
    const tc = createTrustChain({
      projectId: "hybrid-app",
      pack: "generic_agent",
      hmacKey: TEST_KEY,
      storageDir: dir,
      mode: "hybrid",
      engineUrl: "http://127.0.0.1:59999",
    });
    const run = await tc.startRun({ goal: "Resilient hybrid run" });
    await run.observe([{ field: "auth_status", value: "active", source: "system_state", trustTier: 1 }]);
    const verdict = await run.guard("read_profile");
    expect(verdict.allowed).toBe(true);
    expect(verdict.verdict).toBe("ALLOW");
  });
});
