import type { TrustRunHandle } from "../client.js";

export interface OpenAICompatClientLike {
  chat: {
    completions: {
      create: (params: Record<string, unknown>) => Promise<{
        model?: string;
        choices?: Array<{ message?: { content?: string | null; tool_calls?: unknown[] } }>;
        usage?: { prompt_tokens?: number; completion_tokens?: number };
      }>;
    };
  };
}

/**
 * Wrap any OpenAI-compatible client (OpenAI, Groq, OpenRouter, or local Ollama `/v1`).
 */
export function wrapOpenAICompat<T extends OpenAICompatClientLike>(
  client: T,
  run: TrustRunHandle,
  options: { provider?: string; actionName?: string; reasoning?: string; enforceGate?: boolean } = {},
): T {
  const originalCreate = client.chat.completions.create.bind(client.chat.completions);
  const wrapped = {
    ...client,
    chat: {
      ...client.chat,
      completions: {
        ...client.chat.completions,
        create: async (params: Record<string, unknown>) => {
          const action = options.actionName ?? "llm_chat_completion";
          const started = performance.now();
          const res = await originalCreate(params);
          const e2eMs = Number((performance.now() - started).toFixed(3));
          const content = res.choices?.[0]?.message?.content ?? "";
          const check = await run.guard(action, {
            reasoning: options.reasoning ?? "Model completion captured via OpenAI-compatible adapter.",
            draftText: content,
          });
          await run.commitStep({
            stepType: "reason",
            actionName: action,
            inputData: { model: params.model, messages: params.messages },
            outputData: content,
            reasoning: options.reasoning ?? "Model completion captured via OpenAI-compatible adapter.",
            telemetry: {
              provider: options.provider ?? "openai_compat",
              model: String(res.model ?? params.model ?? "unknown"),
              inputTokens: res.usage?.prompt_tokens ?? 0,
              outputTokens: res.usage?.completion_tokens ?? 0,
              e2eMs,
            },
          });
          if (options.enforceGate !== false && !check.allowed) {
            throw new Error(`TrustChain blocked '${action}': ${check.policy_check.gate_result}`);
          }
          return res;
        },
      },
    },
  };
  return wrapped as T;
}
