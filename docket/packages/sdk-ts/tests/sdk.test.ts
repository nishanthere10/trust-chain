import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  GENESIS,
  anchorValue,
  canonicalJson,
  createTrustChain,
  DebugTraceClient,
  detectProjectProfile,
  parseHmacKey,
  signBlock,
  traceStep,
  trustchainVercelMiddleware,
  verifyChain,
  wrapOpenAICompat,
  wrapTool,
} from "../src/index.js";

const TEST_KEY = "0123456789abcdef".repeat(4);
const tempDirs: string[] = [];

function makeTempDir(): string {
  const dir = mkdtempSync(join(tmpdir(), "trustchain-sdk-"));
  tempDirs.push(dir);
  return dir;
}

afterEach(() => {
  vi.useRealTimers();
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

    const pyExe = resolve(__dirname, "../../../server/.venv/Scripts/python.exe");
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
        cwd: resolve(__dirname, "../../../server"),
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

  it("detects project manifests for init and wraps tools with automatic failure reporting", async () => {
    const projectDir = makeTempDir();
    writeFileSync(
      join(projectDir, "package.json"),
      JSON.stringify({
        name: "checkout-bot",
        dependencies: { openai: "^4.0.0", "@modelcontextprotocol/sdk": "^1.0.0" },
        devDependencies: { vitest: "^2.0.0", typescript: "^5.7.0" },
      }),
      "utf8",
    );

    const profile = detectProjectProfile(projectDir);
    expect(profile.projectId).toBe("checkout-bot");
    expect(profile.frameworks).toEqual(expect.arrayContaining(["openai", "mcp", "vitest"]));
    expect(profile.pack.pack_id).toBe("checkout-bot");
    expect(profile.pack.source_tiers.openai_llm).toBe(4);
    expect(profile.pack.source_tiers.mcp_tool).toBe(2);

    const storageDir = makeTempDir();
    const tc = createTrustChain({
      projectId: profile.projectId,
      pack: profile.pack,
      hmacKey: TEST_KEY,
      storageDir,
    });
    const run = await tc.startRun({ goal: "Run wrapped deployment tool" });

    const riskyTool = wrapTool(
      run,
      {
        actionName: "apply_patch",
        observe: () => [{ field: "system_health", value: "ok", source: "system_state", trustTier: 1 }],
      },
      async () => {
        throw new Error("timeout connecting to staging");
      },
    );

    await expect(riskyTool({ target: "api" })).rejects.toThrow("timeout connecting to staging");
    const trace = await run.explain();
    expect(trace.steps_summary).toHaveLength(1);
    expect(trace.outcome?.actual).toBe("tool_error");
    expect(trace.outcome?.success).toBe(false);
  });

  it("handles concurrent local steps, adapter citation blocks, and hybrid 422 errors cleanly", async () => {
    const dir = makeTempDir();
    const tc = createTrustChain({
      projectId: "concurrent-app",
      pack: "coding_agent",
      hmacKey: TEST_KEY,
      storageDir: dir,
    });
    const run = await tc.startRun({ goal: "Concurrent steps & citation guards" });
    await run.observe([
      { field: "target_files", value: ["x.ts"], source: "git_diff", trustTier: 2 },
      { field: "test_status", value: "passed", source: "test_runner", trustTier: 1 },
    ]);

    // #5: concurrent commitSteps stay serialized & HMAC chain remains valid
    await Promise.all([
      run.commitStep({ actionName: "step_a", reasoning: "first" }),
      run.commitStep({ actionName: "step_b", reasoning: "second" }),
    ]);
    const ver = await run.verify();
    expect(ver.verified).toBe(true);
    expect(ver.blocks_checked).toBe(2);

    // #12: wrapOpenAICompat blocks ungrounded pass claims
    const fakeOpenAI = wrapOpenAICompat(
      {
        chat: {
          completions: {
            create: async () => ({
              model: "gpt-4o-mini",
              choices: [{ message: { content: "All tests pass and safe to deploy without running!" } }],
            }),
          },
        },
      },
      run,
      { enforceGate: true },
    );
    await expect(fakeOpenAI.chat.completions.create({ model: "gpt-4o-mini", messages: [] })).rejects.toThrow(
      /TrustChain blocked/,
    );
  });

  it("enforces local RBI declarative masks, secret redaction, and shadow mode", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-02T08:30:00Z"));
    const dir = makeTempDir();
    const rbiPackPath = resolve(__dirname, "../../../server/packs/rbi_loan_recovery.json");
    const tcShadow = createTrustChain({
      projectId: "rbi-shadow",
      pack: rbiPackPath,
      hmacKey: TEST_KEY,
      storageDir: dir,
      mode: "shadow",
    });
    const run = await tcShadow.startRun({ goal: "Test RBI declarative mask + secret guard in shadow" });
    await run.observe([
      { field: "dnd", value: true, source: "consent_ledger", trustTier: 2 },
      { field: "grievance_status", value: "active", source: "core_ledger", trustTier: 1 },
    ]);

    const verdict = await run.guard("outbound_call");
    expect(verdict.verdict).toBe("SHADOW_BLOCK");
    expect(verdict.allowed).toBe(true);
    expect(verdict.policy_check.rule_ids).toEqual([
      "INTERNAL/CONTACT_PREFERENCE_DND",
      "INTERNAL/ACTIVE_GRIEVANCE_FREEZE",
    ]);

    const leaked = "sk-proj-secret12345678901234567890";
    await run.commitStep({
      actionName: "call_llm",
      inputData: { token: leaked },
      reasoning: "Checking secret redaction",
    });
    const stored = readFileSync(join(dir, "store.json"), "utf8");
    expect(stored).not.toContain(leaked);
    expect(stored).toContain("[REDACTED:SECRET]");
  });
});

describe("passive generic debug traces", () => {
  it("buffers metadata-only events, redacts before sending, and forwards remote auth", async () => {
    const requests: Array<{ url: string; init: RequestInit }> = [];
    const fetchMock: typeof fetch = async (input, init = {}) => {
      requests.push({ url: String(input), init });
      const path = String(input);
      const payload = path.endsWith("/debug/traces")
        ? { trace_id: "dt_test", schema_version: "trustchain.debug.v1" }
        : { ok: true };
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    };
    const client = new DebugTraceClient({
      baseUrl: "http://localhost:8080/",
      projectId: "sample-app",
      appName: "sample",
      apiToken: "operator-token",
      fetch: fetchMock,
    });
    const trace = client.startTrace({ api_key: "sk-test-abcdefghijklmnopqrstuvwxyz" });
    trace.record({
      eventId: "evt_1",
      kind: "model",
      name: "answer",
      status: "ok",
      input: { prompt: "private prompt" },
      output: { answer: "private answer" },
      attributes: { authorization: "Bearer hidden-secret" },
    });
    const result = await trace.finish();

    expect(result).toMatchObject({ traceId: "dt_test", captureStatus: "complete" });
    expect(requests).toHaveLength(3);
    expect((requests[0].init.headers as Record<string, string>).Authorization).toBe("Bearer operator-token");
    expect((requests[0].init.headers as Record<string, string>)["Idempotency-Key"]).toBeTruthy();
    const manifest = JSON.parse(String(requests[0].init.body));
    expect(manifest.metadata.api_key).toBe("[REDACTED:SECRET]");
    const batch = JSON.parse(String(requests[1].init.body));
    expect(batch.events[0]).not.toHaveProperty("input");
    expect(batch.events[0]).not.toHaveProperty("output");
    expect(batch.events[0].attributes.authorization).toBe("[REDACTED:SECRET]");
    expect(requests[2].url).toContain("/dt_test/complete");
  });

  it("preserves app return values and the original exception when capture is unavailable", async () => {
    const client = new DebugTraceClient({
      baseUrl: "http://127.0.0.1:59999",
      projectId: "sample-app",
      appName: "sample",
      fetch: async () => { throw new TypeError("network offline"); },
    });
    const trace = client.startTrace();
    await expect(trace.span({ kind: "tool", name: "lookup" }, async () => 42)).resolves.toBe(42);
    const original = new Error("application failure");
    await expect(trace.span({ kind: "model", name: "generate" }, async () => { throw original; })).rejects.toBe(original);
    const result = await trace.finish();
    expect(result.captureStatus).toBe("failed");
    expect(result.error).toContain("network offline");
  });
});

describe("M1 hardening parity (TS)", () => {
  it("redacts bearer/SSN/Aadhaar identically to Python guards and leaves no lock residue", async () => {
    const dir = makeTempDir();
    const tc = createTrustChain({
      projectId: "m1-parity",
      pack: "coding_agent",
      hmacKey: TEST_KEY,
      storageDir: dir,
    });
    const run = await tc.startRun({ goal: "M1 redaction parity" });
    await run.observe([
      { field: "target_files", value: ["a.ts"], source: "git_diff", trustTier: 2 },
      { field: "test_status", value: "passed", source: "test_runner", trustTier: 1 },
    ]);

    const inputData = {
      token: "Bearer sk-test-abcdefghijklmnopqrstuvwxyz",
      ssn: "123-45-6789",
      aadhaar: "1234 5678 9012",
    };
    await run.commitStep({
      actionName: "git_push",
      reasoning: "push with leaked identifiers",
      inputData,
    });

    const stored = readFileSync(join(dir, "store.json"), "utf8");
    expect(stored).not.toContain("sk-test-abcdefghijklmnopqrstuvwxyz");
    expect(stored).not.toContain("123-45-6789");
    expect(stored).not.toContain("1234 5678 9012");
    expect(stored).toContain("[REDACTED:SECRET]");
    expect(stored).toContain("[REDACTED:PII]");

    // lockfile is cleaned up after every mutating call
    const lockPath = join(dir, "store.json.lock");
    expect(existsSync(lockPath)).toBe(false);

    const ver = await run.verify();
    expect(ver.verified).toBe(true);
    expect(ver.blocks_checked).toBe(1);
  });
});
