import type { TrustRunHandle } from "../client.js";
import type { AlternativeConsidered, ObservationInput } from "../types.js";

export interface TraceStepOptions {
  actionName: string;
  reasoning?: string;
  alternativesConsidered?: AlternativeConsidered[];
  observations?: ObservationInput[];
  provider?: string;
  model?: string;
  enforceGate?: boolean;
}

/**
 * Wrap any async tool or agent step with pre-execution gating and signed trace commit.
 */
export async function traceStep<TInput, TOutput>(
  run: TrustRunHandle,
  options: TraceStepOptions,
  inputData: TInput,
  fn: (input: TInput) => Promise<TOutput> | TOutput,
): Promise<{ output: TOutput | null; blocked: boolean; verdict: Awaited<ReturnType<TrustRunHandle["guard"]>> }> {
  if (options.observations?.length) {
    await run.observe(options.observations);
  }
  const verdict = await run.guard(options.actionName, { reasoning: options.reasoning });

  if (options.enforceGate !== false && !verdict.allowed) {
    await run.commitStep({
      stepType: "tool_call",
      actionName: options.actionName,
      inputData,
      outputData: { blocked_by_trustchain: true, verdict: verdict.verdict, final_action: verdict.final_action },
      reasoning: options.reasoning ?? "Blocked by pre-execution TrustChain policy/conflict gate.",
      alternativesConsidered: options.alternativesConsidered,
      telemetry: { provider: options.provider, model: options.model },
    });
    return { output: null, blocked: true, verdict };
  }

  const started = performance.now();
  const output = await fn(inputData);
  const e2eMs = Number((performance.now() - started).toFixed(3));

  await run.commitStep({
    stepType: "tool_call",
    actionName: options.actionName,
    inputData,
    outputData: output,
    reasoning: options.reasoning ?? "",
    alternativesConsidered: options.alternativesConsidered,
    telemetry: { provider: options.provider, model: options.model, e2eMs },
  });

  return { output, blocked: false, verdict };
}
