#!/usr/bin/env node
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { LocalTrustEngine } from "./engine/localEngine.js";
import { GENERIC_AGENT_PACK } from "./engine/packs.js";

const [, , command = "help", ...args] = process.argv;

function printHelp() {
  console.log(`trustchain-ai CLI

Commands:
  init [--dir .trustchain]     Scaffold .trustchain/pack.json + sample MCP config
  verify [--dir .trustchain]   Verify local HMAC chain & __agent_head__ anchor
  inspect <run_id>             Explain a recorded local run trace
  mcp-config                   Print MCP server snippet for Claude/Cursor/Antigravity
`);
}

function getFlag(flag: string, fallback: string): string {
  const idx = args.indexOf(flag);
  return idx >= 0 && args[idx + 1] ? args[idx + 1] : fallback;
}

if (command === "init") {
  const dir = getFlag("--dir", ".trustchain");
  mkdirSync(dir, { recursive: true });
  const packPath = join(dir, "pack.json");
  if (!existsSync(packPath)) {
    writeFileSync(packPath, JSON.stringify(GENERIC_AGENT_PACK, null, 2), "utf8");
  }
  const keyHex = randomBytes(32).toString("hex");
  console.log(`Initialized ${packPath}`);
  console.log(`Generated sample key (add to .env): TRUSTCHAIN_HMAC_KEY=${keyHex}`);
} else if (command === "verify") {
  const dir = getFlag("--dir", ".trustchain");
  const engine = new LocalTrustEngine(dir);
  const res = engine.verify();
  console.log(JSON.stringify(res, null, 2));
  process.exit(res.verified ? 0 : 1);
} else if (command === "inspect") {
  const runId = args[0];
  if (!runId) {
    console.error("Usage: trustchain-ai inspect <run_id>");
    process.exit(1);
  }
  const dir = getFlag("--dir", ".trustchain");
  const engine = new LocalTrustEngine(dir);
  console.log(JSON.stringify(engine.explain(runId), null, 2));
} else if (command === "mcp-config") {
  console.log(
    JSON.stringify(
      {
        mcpServers: {
          "trustchain-ai": {
            command: "uv",
            args: ["run", "--project", "./trustchain-ai", "trustchain-mcp", "--transport", "stdio"],
            env: { TRUSTCHAIN_HMAC_KEY: "<64-hex-chars>" },
          },
        },
      },
      null,
      2,
    ),
  );
} else {
  printHelp();
}
