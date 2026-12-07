import type { TrustRunHandle } from "../client.js";

/**
 * Vercel AI SDK `wrapLanguageModel` middleware factory.
 * Captures prompts, generated outputs, tool calls, token usage, and latency into TrustChain.
 */
export function trustchainVercelMiddleware(
  run: TrustRunHandle,
  options: { provider?: string; modelId?: string; actionName?: string; enforceGate?: boolean } = {},
) {
  return {
    wrapGenerate: async ({
      doGenerate,
      params,
    }: {
      doGenerate: () => Promise<{
        text?: string;
        toolCalls?: unknown[];
        usage?: { promptTokens?: number; completionTokens?: number; inputTokens?: number; outputTokens?: number };
      }>;
      params: unknown;
    }) => {
      const action = options.actionName ?? "vercel_ai_generate";
      if (options.enforceGate) {
        const check = await run.guard(action, { reasoning: "Pre-generation TrustChain check" });
        if (!check.allowed) {
          throw new Error(`TrustChain blocked action ${action}: ${check.policy_check.gate_result}`);
        }
      }
      const started = performance.now();
      const result = await doGenerate();
      const e2eMs = Number((performance.now() - started).toFixed(3));
      const postCheck = await run.guard(action, {
        reasoning: "Post-generation TrustChain citation guard",
        draftText: result.text ?? "",
      });
      await run.commitStep({
        stepType: "reason",
        actionName: action,
        inputData: params,
        outputData: { text: result.text ?? "", toolCalls: result.toolCalls ?? [] },
        reasoning: "Captured via Vercel AI SDK LanguageModelMiddleware.",
        telemetry: {
          provider: options.provider ?? "vercel_ai",
          model: options.modelId ?? "unknown",
          inputTokens: result.usage?.inputTokens ?? result.usage?.promptTokens ?? 0,
          outputTokens: result.usage?.outputTokens ?? result.usage?.completionTokens ?? 0,
          e2eMs,
        },
      });
      if (options.enforceGate !== false && !postCheck.allowed) {
        throw new Error(`TrustChain blocked action ${action}: ${postCheck.policy_check.gate_result}`);
      }
      return result;
    },
  };
}
