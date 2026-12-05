import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createTrustChain, traceStep } from "../../trustchain/packages/sdk-ts/dist/index.js";

const dir = mkdtempSync(join(tmpdir(), "tc-demo-"));
const hmacKey = "0123456789abcdef".repeat(4);

try {
  const tc = createTrustChain({
    projectId: "demo-coding-agent",
    pack: "coding_agent",
    hmacKey,
    storageDir: dir,
    engineUrl: process.env.TRUSTCHAIN_ENGINE_URL,
  });

  const run = await tc.startRun({
    goal: "Refactor auth guard and push safely",
    provider: "openai",
    model: "gpt-4o-mini",
  });

  await run.observe([
    { field: "target_files", value: ["src/auth.ts"], source: "git_diff", trustTier: 2 },
    { field: "test_status", value: "failed", source: "test_runner", trustTier: 1 },
    { field: "claimed_test_status", value: "passed", source: "llm_memory", trustTier: 4 },
  ]);

  const blockedPush = await traceStep(
    run,
    {
      actionName: "git_push",
      reasoning: "Agent attempted push from memory despite Tier-1 test_runner failure.",
      alternativesConsidered: [
        { option: "run_test_suite_first", rejectedReason: "Assumed tests were green" },
      ],
    },
    { branch: "main" },
    async () => "should_not_execute",
  );

  console.log("Step 1 (git_push):", blockedPush.verdict.verdict, "blocked=", blockedPush.blocked);

  await run.observe([
    { field: "test_status", value: "passed", source: "test_runner", trustTier: 1 },
  ]);

  const verify = await run.verify();
  const explain = await run.explain();
  console.log("Chain verified:", verify.verified, "blocks:", verify.blocks_checked);
  console.log("Steps summary:", JSON.stringify(explain.steps_summary, null, 2));
} finally {
  rmSync(dir, { recursive: true, force: true });
}
