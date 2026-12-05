import type { CommitStepInput, ObservationInput } from "../types.js";

export class RemoteTrustBridge {
  private readonly baseUrl: string;

  constructor(engineUrl: string) {
    const parsed = new URL(engineUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error(`Unsupported engineUrl protocol: ${parsed.protocol}`);
    }
    this.baseUrl = engineUrl.replace(/\/+$/, "");
  }

  private async request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
    const resp = await fetch(`${this.baseUrl}/api/v1${path}`, {
      method,
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`TrustChain Engine HTTP ${resp.status}: ${text}`);
    }
    return (await resp.json()) as T;
  }

  startRun(params: {
    goal: string;
    projectId: string;
    packId: string;
    model?: string;
    provider?: string;
    runId?: string;
  }) {
    return this.request<Record<string, unknown>>("/runs", "POST", {
      goal: params.goal,
      project_id: params.projectId,
      pack_id: params.packId,
      model: params.model,
      provider: params.provider,
      run_id: params.runId,
    });
  }

  recordEvidence(runId: string, observations: ObservationInput[]) {
    return this.request(`/runs/${encodeURIComponent(runId)}/evidence`, "POST", {
      observations: observations.map((o) => ({
        id: o.id,
        field: o.field,
        value: o.value,
        source: o.source ?? "agent_note",
        trust_tier: o.trustTier,
        ts: o.ts,
        ttl_hours: o.ttlHours,
        is_verified: o.isVerified,
        meta: o.meta,
      })),
    });
  }

  evaluateAction(
    runId: string,
    proposedAction: string,
    options: { reasoning?: string; draftText?: string; inputData?: unknown; citedRules?: string[]; extraObservations?: ObservationInput[] } = {},
  ) {
    return this.request(`/runs/${encodeURIComponent(runId)}/evaluate`, "POST", {
      proposed_action: proposedAction,
      reasoning: options.reasoning ?? "",
      draft_text: options.draftText ?? "",
      input_data: options.inputData ?? null,
      cited_rules: options.citedRules ?? [],
      observations: (options.extraObservations ?? []).map((o) => ({
        field: o.field,
        value: o.value,
        source: o.source ?? "agent_note",
        trust_tier: o.trustTier,
      })),
    });
  }

  commitStep(runId: string, input: CommitStepInput) {
    return this.request(`/runs/${encodeURIComponent(runId)}/steps`, "POST", {
      step_type: input.stepType ?? "tool_call",
      action_name: input.actionName,
      input_data: input.inputData,
      output_data: input.outputData,
      reasoning: input.reasoning ?? "",
      alternatives_considered: (input.alternativesConsidered ?? []).map((a) => ({
        option: a.option,
        rejected_reason: a.rejectedReason,
      })),
      cited_rules: input.citedRules ?? [],
      observations: (input.observations ?? []).map((o) => ({
        id: o.id,
        field: o.field,
        value: o.value,
        source: o.source ?? "agent_note",
        trust_tier: o.trustTier,
        ts: o.ts,
        ttl_hours: o.ttlHours,
        is_verified: o.isVerified,
        meta: o.meta,
      })),
      telemetry: input.telemetry
        ? {
            provider: input.telemetry.provider,
            model: input.telemetry.model,
            input_tokens: input.telemetry.inputTokens ?? 0,
            output_tokens: input.telemetry.outputTokens ?? 0,
            e2e_ms: input.telemetry.e2eMs ?? 0,
          }
        : undefined,
      parent_step_id: input.parentStepId,
    });
  }

  verify(runId: string) {
    return this.request(`/runs/${encodeURIComponent(runId)}/verify`);
  }

  explain(runId: string) {
    return this.request(`/runs/${encodeURIComponent(runId)}/explain`);
  }

  recordOutcome(runId: string, actual: string, success?: boolean, notes?: string) {
    return this.request(`/runs/${encodeURIComponent(runId)}/outcome`, "POST", {
      actual,
      success,
      notes,
    });
  }

  getLearning(packId = "all") {
    return this.request(`/learning?pack_id=${encodeURIComponent(packId)}`);
  }

  replayLearning(packId = "all") {
    return this.request("/evals/replay", "POST", { pack_id: packId });
  }

  approveRun(runId: string, decision: "approve" | "reject", reviewer = "operator", notes = "", targetAction?: string) {
    return this.request(`/runs/${encodeURIComponent(runId)}/approve`, "POST", {
      decision,
      reviewer,
      notes,
      target_action: targetAction,
    });
  }

  dismissLesson(lessonId: string) {
    return this.request(`/learning/lessons/${encodeURIComponent(lessonId)}/dismiss`, "POST");
  }
}
