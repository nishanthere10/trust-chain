export type DebugContentMode = "metadata_only" | "opt_in";
export type DebugCaptureStatus = "complete" | "partial" | "failed";
export type DebugEventStatus = "started" | "ok" | "error" | "skipped";

export interface DebugTraceConfig {
  baseUrl: string;
  projectId: string;
  appName: string;
  apiToken?: string;
  contentMode?: DebugContentMode;
  metadata?: Record<string, unknown>;
  fetch?: typeof fetch;
  strictCapture?: boolean;
}

export interface DebugTraceEvent {
  eventId?: string;
  parentEventId?: string;
  kind: string;
  name: string;
  status: DebugEventStatus;
  startedAt?: string;
  endedAt?: string;
  durationMs?: number;
  provider?: string;
  model?: string;
  inputTokens?: number;
  outputTokens?: number;
  error?: string | Record<string, unknown>;
  input?: unknown;
  output?: unknown;
  attributes?: Record<string, unknown>;
}

export interface DebugTraceResult {
  traceId?: string;
  captureStatus: DebugCaptureStatus;
  error?: string;
}

const SECRET_KEY = /(?:^|[^a-z0-9])(?:authorization|api[_-]?key|apikey|access[_-]?token|refresh[_-]?token|token|password|secret|client[_-]?secret|cookie|set[_-]?cookie|session(?:[_-]?(?:id|key|token))?|csrf|xsrf)(?=$|[^a-z0-9])/i;
const API_KEY_VALUE = /\b(?:sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,})\b/g;
const BEARER_VALUE = /\bBearer\s+[A-Za-z0-9._~+/-]+=*/gi;
const BATCH_SIZE = 10;

function createId(): string {
  return globalThis.crypto.randomUUID();
}

function redact(value: unknown, key = ""): unknown {
  if (SECRET_KEY.test(key)) return "[REDACTED:SECRET]";
  if (typeof value === "string") {
    return value.replace(BEARER_VALUE, "Bearer [REDACTED:SECRET]").replace(API_KEY_VALUE, "[REDACTED:SECRET]");
  }
  if (Array.isArray(value)) return value.map((item) => redact(item));
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([childKey, child]) => [childKey, redact(child, childKey)]));
  }
  return value;
}

function toWireEvent(event: DebugTraceEvent, contentMode: DebugContentMode): Record<string, unknown> {
  const wire: Record<string, unknown> = {
    event_id: event.eventId ?? createId(),
    parent_event_id: event.parentEventId,
    kind: event.kind,
    name: event.name,
    status: event.status,
    started_at: event.startedAt ?? new Date().toISOString(),
    ended_at: event.endedAt,
    duration_ms: event.durationMs,
    provider: event.provider,
    model: event.model,
    input_tokens: event.inputTokens,
    output_tokens: event.outputTokens,
    error: event.error,
    attributes: event.attributes ?? {},
  };
  if (contentMode === "opt_in") {
    wire.input = event.input;
    wire.output = event.output;
  }
  return redact(wire) as Record<string, unknown>;
}

export class DebugTraceHandle {
  readonly startedAt: string;
  readonly idempotencyKey: string;
  private readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;
  private readonly apiToken?: string;
  private readonly contentMode: DebugContentMode;
  private readonly strictCapture: boolean;
  private readonly manifest: Record<string, unknown>;
  private readonly events: Record<string, unknown>[] = [];
  private traceId?: string;
  private captureStatus: DebugCaptureStatus = "complete";
  private captureError?: string;
  private complete = false;

  constructor(config: DebugTraceConfig, metadata: Record<string, unknown> = {}) {
    this.baseUrl = config.baseUrl.replace(/\/+$/, "");
    this.fetchImpl = config.fetch ?? globalThis.fetch.bind(globalThis);
    this.apiToken = config.apiToken;
    this.contentMode = config.contentMode ?? "metadata_only";
    this.strictCapture = config.strictCapture ?? false;
    this.startedAt = new Date().toISOString();
    this.idempotencyKey = createId();
    this.manifest = {
      project_id: config.projectId,
      app_name: config.appName,
      started_at: this.startedAt,
      content_mode: this.contentMode,
      metadata: redact({ ...(config.metadata ?? {}), ...metadata }),
    };
  }

  get id(): string | undefined {
    return this.traceId;
  }

  record(event: DebugTraceEvent): void {
    if (this.complete) throw new Error("Cannot record events after the trace is complete");
    if (!event.kind.trim() || !event.name.trim()) throw new TypeError("Debug event kind and name are required");
    try {
      const wireEvent = toWireEvent(event, this.contentMode);
      const encoded = JSON.stringify(wireEvent);
      if (new TextEncoder().encode(encoded).byteLength > 4096) {
        throw new RangeError("Debug event exceeds the 4 KiB event limit and was not captured");
      }
      this.events.push(wireEvent);
    } catch (error) {
      this.markPartial(error);
      if (this.strictCapture) throw error;
    }
  }

  async span<T>(
    event: Omit<DebugTraceEvent, "status" | "startedAt" | "endedAt" | "durationMs" | "error" | "output">,
    fn: () => T | Promise<T>,
  ): Promise<T> {
    const startedAt = new Date().toISOString();
    const start = performance.now();
    let output: T;
    try {
      output = await fn();
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      try {
        this.record({ ...event, status: "error", startedAt, endedAt: new Date().toISOString(), durationMs: performance.now() - start, error: message });
      } catch (captureError) {
        this.markPartial(captureError);
      }
      throw error;
    }
    try {
      this.record({ ...event, status: "ok", startedAt, endedAt: new Date().toISOString(), durationMs: performance.now() - start, output });
    } catch (captureError) {
      this.markPartial(captureError);
      if (this.strictCapture) throw captureError;
    }
    return output;
  }

  async flush(): Promise<DebugTraceResult> {
    try {
      await this.ensureCreated();
      while (this.events.length > 0) {
        const batch = this.events.slice(0, BATCH_SIZE);
        await this.request(`/${encodeURIComponent(this.traceId!)}/events`, "POST", { events: batch });
        this.events.splice(0, batch.length);
      }
      if (this.captureStatus === "partial") {
        return { traceId: this.traceId, captureStatus: this.captureStatus, error: this.captureError };
      }
      return { traceId: this.traceId, captureStatus: this.captureStatus };
    } catch (error) {
      this.markPartial(error);
      return this.failureResult(error);
    }
  }

  async finish(status: DebugCaptureStatus = "complete"): Promise<DebugTraceResult> {
    const flushed = await this.flush();
    if (flushed.captureStatus === "failed" || !this.traceId) return flushed;
    try {
      const finalStatus = status === "complete" && this.captureStatus === "partial" ? "partial" : status;
      await this.request(`/${encodeURIComponent(this.traceId)}/complete`, "POST", { capture_status: finalStatus });
      this.complete = true;
      this.captureStatus = finalStatus;
      return { traceId: this.traceId, captureStatus: finalStatus, error: this.captureError };
    } catch (error) {
      this.markPartial(error);
      return this.failureResult(error);
    }
  }

  private async ensureCreated(): Promise<void> {
    if (this.traceId) return;
    const response = await this.request("", "POST", this.manifest, { "Idempotency-Key": this.idempotencyKey });
    if (!response || typeof response.trace_id !== "string") throw new Error("Trace API returned no trace_id");
    this.traceId = response.trace_id;
  }

  private async request(
    suffix: string,
    method: string,
    body: unknown,
    extraHeaders: Record<string, string> = {},
  ): Promise<Record<string, unknown>> {
    const headers: Record<string, string> = { Accept: "application/json", "Content-Type": "application/json", ...extraHeaders };
    if (this.apiToken) headers.Authorization = `Bearer ${this.apiToken}`;
    const response = await this.fetchImpl(`${this.baseUrl}/api/v1/debug/traces${suffix}`, {
      method,
      headers,
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`Trace capture HTTP ${response.status}${detail ? `: ${detail}` : ""}`);
    }
    if (response.status === 204) return {};
    return (await response.json()) as Record<string, unknown>;
  }

  private markPartial(error: unknown): void {
    this.captureStatus = "partial";
    this.captureError = error instanceof Error ? error.message : String(error);
  }

  private failureResult(error: unknown): DebugTraceResult {
    const result: DebugTraceResult = {
      traceId: this.traceId,
      captureStatus: this.traceId ? "partial" : "failed",
      error: error instanceof Error ? error.message : String(error),
    };
    if (this.strictCapture) throw error;
    return result;
  }
}

export class DebugTraceClient {
  constructor(private readonly config: DebugTraceConfig) {
    if (!config.baseUrl || !config.projectId || !config.appName) {
      throw new TypeError("baseUrl, projectId, and appName are required for debug trace capture");
    }
    const url = new URL(config.baseUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new TypeError("Trace server URL must use HTTP or HTTPS");
    }
  }

  startTrace(metadata: Record<string, unknown> = {}): DebugTraceHandle {
    return new DebugTraceHandle(this.config, metadata);
  }
}
