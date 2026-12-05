import { existsSync, readFileSync } from "node:fs";
import { basename, join } from "node:path";
import { CODING_AGENT_PACK, GENERIC_AGENT_PACK } from "./engine/packs.js";
import type { DomainPack, TrustTier } from "./types.js";

export interface DetectedProjectProfile {
  projectId: string;
  frameworks: string[];
  recommendedPackId: string;
  pack: DomainPack;
  snippet: string;
}

const KNOWN_NODE_DEPS: Record<string, string> = {
  openai: "openai",
  "@anthropic-ai/sdk": "anthropic",
  "@google/genai": "gemini",
  "@google/generative-ai": "gemini",
  ai: "vercel-ai",
  "@modelcontextprotocol/sdk": "mcp",
  langchain: "langchain",
  "@langchain/core": "langchain",
  vitest: "vitest",
  jest: "jest",
};

const KNOWN_PY_TOKENS = ["fastapi", "openai", "anthropic", "google-genai", "langchain", "langgraph", "mcp", "pytest"];

export function detectProjectProfile(cwd: string): DetectedProjectProfile {
  let projectId = basename(cwd) || "default";
  const frameworks = new Set<string>();
  let hasCodingTooling = false;

  const pkgPath = join(cwd, "package.json");
  if (existsSync(pkgPath)) {
    try {
      const pkg = JSON.parse(readFileSync(pkgPath, "utf8")) as {
        name?: string;
        dependencies?: Record<string, string>;
        devDependencies?: Record<string, string>;
      };
      if (pkg.name) projectId = pkg.name;
      const allDeps = { ...(pkg.dependencies ?? {}), ...(pkg.devDependencies ?? {}) };
      for (const [dep, label] of Object.entries(KNOWN_NODE_DEPS)) {
        if (dep in allDeps) {
          frameworks.add(label);
          if (label === "vitest" || label === "jest") hasCodingTooling = true;
        }
      }
      if ("typescript" in allDeps) hasCodingTooling = true;
    } catch {
      // Ignore malformed package.json and fall back to directory defaults.
    }
  }

  const pyPath = join(cwd, "pyproject.toml");
  if (existsSync(pyPath)) {
    const content = readFileSync(pyPath, "utf8").toLowerCase();
    for (const token of KNOWN_PY_TOKENS) {
      if (content.includes(token)) {
        frameworks.add(token);
        if (token === "pytest") hasCodingTooling = true;
      }
    }
  }

  const detectedList = [...frameworks];
  const basePack = hasCodingTooling && !detectedList.includes("fastapi") ? CODING_AGENT_PACK : GENERIC_AGENT_PACK;
  const sourceTiers: Record<string, TrustTier> = { ...basePack.source_tiers };
  for (const fw of detectedList) {
    if (fw === "vitest" || fw === "jest" || fw === "pytest") sourceTiers[fw] = 1;
    else if (fw === "mcp") sourceTiers["mcp_tool"] = 2;
    else sourceTiers[`${fw}_llm`] = 4;
  }

  const pack: DomainPack = {
    ...basePack,
    pack_id: projectId.replace(/[^a-zA-Z0-9_-]+/g, "_").toLowerCase() || basePack.pack_id,
    description: `Auto-configured TrustChain pack for ${projectId}${detectedList.length ? ` (${detectedList.join(", ")})` : ""}.`,
    source_tiers: sourceTiers,
  };

  const snippet = [
    `import { createTrustChain, wrapTool } from "trustchain-ai";`,
    ``,
    `const tc = createTrustChain({`,
    `  projectId: ${JSON.stringify(projectId)},`,
    `  pack: ".trustchain/pack.json",`,
    `  engineUrl: process.env.TRUSTCHAIN_URL ?? "http://127.0.0.1:8080",`,
    `  mode: "hybrid",`,
    `});`,
    ``,
    `const run = await tc.startRun({ goal: "Execute verified agent workflow" });`,
    `const safeTool = wrapTool(run, { actionName: "execute_action" }, async (input) => ({ ok: true, input }));`,
    `// Open live dashboard on http://127.0.0.1:8080/?view=runs`,
  ].join("\n");

  return {
    projectId,
    frameworks: detectedList,
    recommendedPackId: pack.pack_id,
    pack,
    snippet,
  };
}
