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

export interface WrapToolOptions<TInput> {
  actionName?: string;
  observe?: (input: TInput) => ObservationInput[];
  reasoning?: string | ((input: TInput) => string);
  provider?: string;
  model?: string;
  enforceGate?: boolean;
  recordErrorOutcome?: boolean;
}

/**
 * Plug-and-play wrapper for any existing async/sync tool or agent handler.
 * Automatically captures observations, runs pre-execution TrustChain policy/conflict checks,
 * commits an HMAC-signed trace step, and reports runtime failures into Trace Learning.
 */
export function wrapTool<TInput, TOutput>(
  run: TrustRunHandle,
  nameOrOptions: string | WrapToolOptions<TInput>,
  fn: (input: TInput) => Promise<TOutput> | TOutput,
): (input: TInput) => Promise<TOutput> {
  const opts: WrapToolOptions<TInput> =
    typeof nameOrOptions === "string" ? { actionName: nameOrOptions } : nameOrOptions;
  const actionName = opts.actionName ?? (fn.name || "tool_call");

  return async (input: TInput): Promise<TOutput> => {
    const observations = opts.observe ? opts.observe(input) : [];
    const reasoning =
      typeof opts.reasoning === "function" ? opts.reasoning(input) : (opts.reasoning ?? `Executing ${actionName}`);

    if (observations.length) {
      await run.observe(observations);
    }
    const verdict = await run.guard(actionName, { reasoning });
    if (opts.enforceGate !== false && !verdict.allowed) {
      await run.commitStep({
        stepType: "tool_call",
        actionName,
        inputData: input,
        outputData: { blocked_by_trustchain: true, verdict: verdict.verdict, final_action: verdict.final_action },
        reasoning,
        telemetry: { provider: opts.provider, model: opts.model },
      });
      throw new Error(`TrustChain blocked '${actionName}': ${verdict.verdict} (${verdict.final_action})`);
    }

    const started = performance.now();
    try {
      const output = await fn(input);
      const e2eMs = Number((performance.now() - started).toFixed(3));
      await run.commitStep({
        stepType: "tool_call",
        actionName,
        inputData: input,
        outputData: output,
        reasoning,
        telemetry: { provider: opts.provider, model: opts.model, e2eMs },
      });
      return output;
    } catch (err) {
      const e2eMs = Number((performance.now() - started).toFixed(3));
      const message = err instanceof Error ? err.message : String(err);
      await run.commitStep({
        stepType: "tool_call",
        actionName,
        inputData: input,
        outputData: { error: message },
        reasoning: `${reasoning} (failed: ${message})`,
        telemetry: { provider: opts.provider, model: opts.model, e2eMs },
      });
      if (opts.recordErrorOutcome !== false) {
        try {
          await run.recordOutcome("tool_error", { success: false, notes: message });
        } catch {
          // Avoid masking the original error if outcome was already recorded for this run.
        }
      }
      throw err;
    }
  };
}
