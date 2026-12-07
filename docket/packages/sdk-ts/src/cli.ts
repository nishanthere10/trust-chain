#!/usr/bin/env node
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { detectProjectProfile } from "./detect.js";
import { LocalTrustEngine } from "./engine/localEngine.js";

const [, , command = "help", ...args] = process.argv;

function printHelp() {
  console.log(`trustchain-ai CLI

Commands:
  init [--dir .trustchain] [--force]  Inspect project manifest and scaffold .trustchain/pack.json + snippet
  up [--url http://127.0.0.1:8080]    Check live TrustChain port 8080 dashboard or print serve command
  verify [--dir .trustchain]          Verify local HMAC chain & __agent_head__ anchor
  inspect <run_id>                    Explain a recorded local run trace
  mcp-config                          Print MCP server snippet for Claude/Cursor/Antigravity
`);
}

function getFlag(flag: string, fallback: string): string {
  const idx = args.indexOf(flag);
  return idx >= 0 && args[idx + 1] ? args[idx + 1] : fallback;
}

async function runCli() {
  if (command === "init") {
    const dir = getFlag("--dir", ".trustchain");
    const force = args.includes("--force");
    const profile = detectProjectProfile(process.cwd());
    mkdirSync(dir, { recursive: true });
    const packPath = join(dir, "pack.json");
    const snippetPath = join(dir, "trustchain.setup.ts");
    if (force || !existsSync(packPath)) {
      writeFileSync(packPath, JSON.stringify(profile.pack, null, 2), "utf8");
    }
    if (force || !existsSync(snippetPath)) {
      writeFileSync(snippetPath, profile.snippet + "\n", "utf8");
    }
    const keyHex = randomBytes(32).toString("hex");
    console.log(`Detected project: ${profile.projectId} [${profile.frameworks.join(", ") || "generic"}]`);
    console.log(`Scaffolded ${packPath} & ${snippetPath}`);
    console.log(`Sample dev key (or let 'trustchain serve' auto-generate): TRUSTCHAIN_HMAC_KEY=${keyHex}`);
    console.log(`Start dashboard on port 8080: uv run --project trustchain/server trustchain serve --port 8080`);
  } else if (command === "up" || command === "dashboard") {
    const url = getFlag("--url", "http://127.0.0.1:8080").replace(/\/+$/, "");
    try {
      const res = await fetch(`${url}/api/v1/health`);
      if (res.ok) {
        const health = (await res.json()) as { status?: string; rag_mode?: string };
        console.log(`TrustChain dashboard LIVE at ${url} (status=${health.status ?? "ok"}, rag=${health.rag_mode ?? "ready"})`);
        console.log(`Agent Runs UI : ${url}/?view=runs`);
        console.log(`Calibration   : ${url}/?view=calibration`);
        console.log(`MCP endpoint  : ${url}/mcp`);
        return;
      }
    } catch {
      // Server not running yet; print exact command.
    }
    console.log(`TrustChain dashboard is not reachable at ${url}.`);
    console.log(`Run: uv run --project trustchain/server trustchain serve --port 8080`);
    process.exitCode = 1;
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
              args: ["run", "--project", "./trustchain/server", "trustchain-mcp", "--transport", "stdio"],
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
}

void runCli();
