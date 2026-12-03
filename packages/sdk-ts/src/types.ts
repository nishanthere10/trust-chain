export type TrustTier = 1 | 2 | 3 | 4;

export type StepType = "observe" | "plan" | "reason" | "tool_call" | "respond";

export type GateVerdict = "ALLOW" | "VERIFY" | "BLOCK" | "ESCALATE" | "SHADOW_ALLOW" | "SHADOW_VERIFY" | "SHADOW_BLOCK" | "SHADOW_ESCALATE";

export type RouteDecision = "act" | "verify_and_nudge" | "escalate_human";

export interface ObservationInput {
  id?: string;
  field: string;
  value: unknown;
  source?: string;
  trustTier?: TrustTier;
  ts?: string;
  ttlHours?: number;
  isVerified?: boolean;
  meta?: Record<string, unknown>;
}

export interface RecordedObservation {
  id: string;
  field: string;
  value: unknown;
  source: string;
  trust_tier: TrustTier;
  ts: string;
  ttl_hours?: number | null;
  is_verified: boolean;
  meta?: Record<string, unknown>;
}

export interface AlternativeConsidered {
  option: string;
  rejectedReason: string;
}

export interface ConflictItem {
  id: string;
  type: string;
  flag: "CONFLICTING" | "PENDING_SETTLEMENT" | "MINOR_DRIFT" | "BALANCE_MISMATCH" | "DISTRESS_OVERRIDE";
  nodes: string[];
  tier_delta: number;
  highest_tier: number;
  severity: "soft" | "hard";
  resolution: string;
  penalty: number;
}

export interface ConfidenceSummary {
  prior: number;
  posterior: number;
  final: number;
  band: "low" | "medium" | "high";
  route: RouteDecision;
  missing_fields: string[];
  completeness?: number;
  agreement?: number;
  freshness?: number;
}

export interface PolicyCheckResult {
  proposed_action?: string;
  final_action?: string;
  blocked: boolean;
  rule_ids: string[];
  gate_passed: boolean;
  gate_result: string;
  refusal_rule_ids: string[];
}

export interface EvaluationResult {
  run_id: string;
  pack_id: string;
  verdict: GateVerdict;
  allowed: boolean;
  proposed_action: string;
  final_action: string;
  confidence: ConfidenceSummary;
  conflicts: ConflictItem[];
  policy_check: PolicyCheckResult;
  retrieval: {
    mode: string;
    rule_ids: string[];
    scores: Record<string, number>;
  };
}

export interface StepTelemetry {
  provider?: string;
  model?: string;
  inputTokens?: number;
  outputTokens?: number;
  e2eMs?: number;
}

export interface CommitStepInput {
  stepType?: StepType;
  actionName: string;
  inputData?: unknown;
  outputData?: unknown;
  reasoning?: string;
  alternativesConsidered?: AlternativeConsidered[];
  citedRules?: string[];
  observations?: ObservationInput[];
  telemetry?: StepTelemetry;
  parentStepId?: string;
}

export interface NumericDeltaRule {
  name: string;
  fields: string[];
  minor_abs: number;
  minor_pct: number;
}

export interface MaskRuleSpec {
  rule_id: string;
  description?: string;
  actions?: string[];
  require_min_tier?: number;
  require_field_equals?: { field: string; value: string; min_tier?: number };
  require_tier1_token?: string;
  block_if_override_signal?: boolean;
  time_window_ist?: { start_hour?: number; end_hour?: number; consent_field?: string };
  block_if_field_true?: { field: string; consent_field?: string };
  block_if_field_equals?: { field: string; value: string };
  max_contacts_7d?: number;
  fallback_action?: string;
}

export interface CitationGuardSpec {
  rule_id: string;
  pattern: string;
  override_tier1_field?: string;
  refusal_code?: string;
}

export interface DomainPack {
  pack_id: string;
  version?: string;
  description?: string;
  source_tiers: Record<string, TrustTier>;
  required_fields?: string[];
  default_ttl_hours?: number;
  field_ttls_hours?: Record<string, number>;
  normalizers?: Record<string, { type: "linear" | "token_map"; max?: number; map?: Record<string, number> }>;
  conflict_groups?: string[][];
  numeric_delta_rules?: NumericDeltaRule[];
  override_keywords?: string[];
  mask_rules?: MaskRuleSpec[];
  citation_guards?: CitationGuardSpec[];
  rules?: Array<{ rule_id: string; title: string; text_verbatim: string }>;
  outcome_taxonomy?: {
    positive_labels?: string[];
    negative_labels?: string[];
    no_prediction_actions?: string[];
  };
}

export interface ChainVerification {
  verified: boolean;
  blocks_checked: number;
  broken_at: string | null;
  reason: string;
}

export interface TrustChainConfig {
  debugTrace?: {
    baseUrl: string;
    appName: string;
    apiToken?: string;
    contentMode?: "metadata_only" | "opt_in";
    metadata?: Record<string, unknown>;
    strictCapture?: boolean;
  };
  projectId?: string;
  pack?: string | DomainPack;
  hmacKey?: string;
  mode?: "local" | "remote" | "hybrid" | "shadow";
  engineUrl?: string;
  storageDir?: string;
  defaultProvider?: string;
  defaultModel?: string;
}
