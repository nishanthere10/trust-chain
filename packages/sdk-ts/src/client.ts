import { LocalTrustEngine } from "./engine/localEngine.js";
import { resolvePack } from "./engine/packs.js";
import { RemoteTrustBridge } from "./engine/remoteBridge.js";
import type {
  ChainVerification,
  CommitStepInput,
  DomainPack,
  EvaluationResult,
  ObservationInput,
  TrustChainConfig,
} from "./types.js";

export class TrustRunHandle {
  constructor(
    public readonly runId: string,
    private readonly pack: DomainPack,
    private readonly local: LocalTrustEngine,
    private readonly remote: RemoteTrustBridge | null,
    private readonly mode: "local" | "remote" | "hybrid",
    private readonly defaultProvider?: string,
    private readonly defaultModel?: string,
  ) {}

  private async dispatch<T>(
    localFn: () => T,
    remoteFn: (bridge: RemoteTrustBridge) => Promise<T>,
    mirrorToLocal = false,
  ): Promise<T> {
    if (this.mode === "local" || !this.remote) {
      return localFn();
    }
    if (this.mode === "remote") {
      return remoteFn(this.remote);
    }
    try {
      const res = await remoteFn(this.remote);
      if (mirrorToLocal) {
        try {
          localFn();
        } catch {
          // Keep remote authoritative when local store has no HMAC key
        }
      }
      return res;
    } catch {
      return localFn();
    }
  }

  observe(observations: ObservationInput[]) {
    return this.dispatch(
      () => ({ run_id: this.runId, recorded: observations.length, evidence: this.local.recordEvidence(this.runId, observations, this.pack) }),
      (b) => b.recordEvidence(this.runId, observations),
      true,
    );
  }

  guard(
    proposedAction: string,
    options: {
      reasoning?: string;
      draftText?: string;
      citedRules?: string[];
      extraObservations?: ObservationInput[];
    } = {},
  ): Promise<EvaluationResult> {
    return this.dispatch(
      () => this.local.evaluateAction(this.runId, proposedAction, this.pack, options),
      (b) => b.evaluateAction(this.runId, proposedAction, options) as Promise<EvaluationResult>,
    );
  }

  commitStep(input: CommitStepInput) {
    const withDefaults: CommitStepInput = {
      ...input,
      telemetry: {
        provider: input.telemetry?.provider ?? this.defaultProvider,
        model: input.telemetry?.model ?? this.defaultModel,
        inputTokens: input.telemetry?.inputTokens ?? 0,
        outputTokens: input.telemetry?.outputTokens ?? 0,
        e2eMs: input.telemetry?.e2eMs ?? 0,
      },
    };
    return this.dispatch(
      () => this.local.commitStep(this.runId, withDefaults, this.pack),
      (b) => b.commitStep(this.runId, withDefaults),
      true,
    );
  }

  verify(): Promise<ChainVerification> {
    return this.dispatch(
      () => this.local.verify(this.runId),
      (b) => b.verify(this.runId) as Promise<ChainVerification>,
    );
  }

  explain() {
    return this.dispatch(
      () => this.local.explain(this.runId),
      (b) => b.explain(this.runId),
    );
  }

  recordOutcome(actual: string, options: { success?: boolean; notes?: string } = {}) {
    return this.dispatch(
      () => this.local.recordOutcome(this.runId, actual, this.pack, options.success, options.notes),
      (b) => b.recordOutcome(this.runId, actual, options.success, options.notes),
      true,
    );
  }
}

export class TrustChainClient {
  private readonly projectId: string;
  private readonly pack: DomainPack;
  private readonly local: LocalTrustEngine;
  private readonly remote: RemoteTrustBridge | null;
  private readonly mode: "local" | "remote" | "hybrid";
  private readonly defaultProvider?: string;
  private readonly defaultModel?: string;

  constructor(config: TrustChainConfig = {}) {
    this.projectId = config.projectId ?? "default";
    this.pack = resolvePack(config.pack);
    this.local = new LocalTrustEngine(config.storageDir ?? ".trustchain", config.hmacKey);
    const engineUrl = config.engineUrl ?? process.env.TRUSTCHAIN_ENGINE_URL;
    this.remote = engineUrl ? new RemoteTrustBridge(engineUrl) : null;
    this.mode = config.mode ?? (this.remote ? "hybrid" : "local");
    this.defaultProvider = config.defaultProvider;
    this.defaultModel = config.defaultModel;
  }

  async startRun(options: {
    goal: string;
    model?: string;
    provider?: string;
    runId?: string;
  }): Promise<TrustRunHandle> {
    const model = options.model ?? this.defaultModel;
    const provider = options.provider ?? this.defaultProvider;
    const localRun = this.local.startRun({
      goal: options.goal,
      projectId: this.projectId,
      pack: this.pack,
      model,
      provider,
      runId: options.runId,
    });
    let runId = localRun.run_id;

    if (this.remote && this.mode !== "local") {
      try {
        const remoteRun = await this.remote.startRun({
          goal: options.goal,
          projectId: this.projectId,
          packId: this.pack.pack_id,
          model,
          provider,
          runId,
        });
        if (typeof remoteRun.run_id === "string") runId = remoteRun.run_id;
      } catch (err) {
        if (this.mode === "remote") throw err;
      }
    }

    return new TrustRunHandle(runId, this.pack, this.local, this.remote, this.mode, provider, model);
  }

  verifyAll(): ChainVerification {
    return this.local.verify();
  }
}

export function createTrustChain(config: TrustChainConfig = {}): TrustChainClient {
  return new TrustChainClient(config);
}
