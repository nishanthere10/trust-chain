import { randomUUID } from "node:crypto";
import { appendFileSync, closeSync, existsSync, mkdirSync, openSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  AGENT_ANCHOR_ID,
  GENESIS,
  anchorValue,
  canonicalJson,
  parseHmacKey,
  signBlock,
  type SignedChainBlock,
  verifyChain,
} from "../crypto/chain.js";
import type {
  ChainVerification,
  CommitStepInput,
  ConfidenceSummary,
  ConflictItem,
  DomainPack,
  EvaluationResult,
  ObservationInput,
  RecordedObservation,
  RouteDecision,
  TrustTier,
} from "../types.js";

const PENALTY: Record<ConflictItem["flag"], number> = {
  CONFLICTING: 18,
  PENDING_SETTLEMENT: 0,
  MINOR_DRIFT: 5,
  BALANCE_MISMATCH: 20,
  DISTRESS_OVERRIDE: 25,
};

interface StoredRun {
  run_id: string;
  project_id: string;
  pack_id: string;
  goal: string;
  status: string;
  model?: string;
  provider?: string;
  created_at: string;
}

interface StoredBucket {
  alpha: number;
  beta: number;
  successes: number;
  failures: number;
}

interface LocalStoreData {
  runs: Record<string, StoredRun>;
  observations: Record<string, RecordedObservation[]>;
  blocks: SignedChainBlock[];
  anchor_hmac: string | null;
  buckets: Record<string, StoredBucket>;
  outcomes: Record<string, Record<string, unknown>>;
}

function scanAndRedactValue(node: unknown): { clean: unknown; findings: string[] } {
  const secretPats: Array<[string, RegExp]> = [
    ["GUARD:API_KEY_SK", /\bsk-[A-Za-z0-9_-]{20,}\b/g],
    ["GUARD:API_KEY_GOOGLE", /\bAIza[0-9A-Za-z_-]{30,}\b/g],
    ["GUARD:GITHUB_PAT", /\bgh[pousr]_[A-Za-z0-9]{20,}\b/g],
    ["GUARD:AWS_ACCESS_KEY", /\bAKIA[0-9A-Z]{16}\b/g],
    ["GUARD:BEARER_SECRET", /Bearer\s+[A-Za-z0-9._-]{24,}/gi],
  ];
  const piiPats: Array<[string, RegExp]> = [
    ["GUARD:PII_SSN", /\b\d{3}-\d{2}-\d{4}\b/g],
    ["GUARD:PII_AADHAAR_SPACED", /\b\d{4}\s+\d{4}\s+\d{4}\b/g],
  ];
  const destructivePats: Array<[string, RegExp]> = [
    ["GUARD:DESTRUCTIVE_RM_RF", /(?:^|\s)rm\s+-[a-zA-Z]*r[a-zA-Z]*f\b/],
    ["GUARD:DESTRUCTIVE_DROP_SQL", /\bDROP\s+(?:TABLE|DATABASE)\b/i],
    ["GUARD:DESTRUCTIVE_FORCE_PUSH", /\bgit\s+push\s+(?:--force|-f)\b/i],
  ];
  const found = new Set<string>();
  const walk = (v: unknown): unknown => {
    if (typeof v === "string") {
      let s = v;
      for (const [id, pat] of secretPats) {
        if (pat.test(s)) {
          found.add(id);
          s = s.replace(pat, "[REDACTED:SECRET]");
        }
      }
      for (const [id, pat] of piiPats) {
        if (pat.test(s)) {
          found.add(id);
          s = s.replace(pat, "[REDACTED:PII]");
        }
      }
      for (const [id, pat] of destructivePats) {
        if (pat.test(s)) found.add(id);
      }
      return s;
    }
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") {
      return Object.fromEntries(Object.entries(v).map(([k, val]) => [k, walk(val)]));
    }
    return v;
  };
  return { clean: walk(node), findings: [...found] };
}

function clamp(v: number, lo = 0, hi = 1): number {
  return Math.max(lo, Math.min(hi, v));
}

function weightedMedian(pairs: Array<[number, number]>): number {
  const ordered = [...pairs].sort((a, b) => a[0] - b[0]);
  const total = ordered.reduce((acc, p) => acc + p[1], 0);
  if (total <= 0) return ordered[Math.floor(ordered.length / 2)][0];
  let cum = 0;
  for (const [val, w] of ordered) {
    cum += w;
    if (cum >= total / 2) return val;
  }
  return ordered[ordered.length - 1][0];
}

function normalizeValue(pack: DomainPack, field: string, value: unknown): number | null {
  if (value === null || value === undefined) return null;
  const spec = pack.normalizers?.[field];
  if (spec) {
    if (spec.type === "linear") {
      return clamp(Number(value) / (spec.max || 100));
    }
    if (spec.type === "token_map" && spec.map) {
      const token = String(value).trim().toLowerCase();
      if (token in spec.map) return clamp(spec.map[token]);
    }
  }
  if (typeof value === "boolean") return value ? 1 : 0;
  if (typeof value === "number") return clamp(value / 100);
  const s = String(value).trim().toLowerCase();
  if (["true", "yes", "passed", "ok", "success", "granted", "active"].includes(s)) return 1;
  if (["false", "no", "failed", "error", "denied", "inactive"].includes(s)) return 0;
  return null;
}

function withStoreLock<T>(lockPath: string, fn: () => T): T {
  const lockDeadlineMs = 10_000;
  const started = Date.now();
  for (;;) {
    try {
      const fd = openSync(lockPath, "wx");
      closeSync(fd);
      break;
    } catch (err) {
      const code = (err as NodeJS.ErrnoException).code;
      if (code !== "EEXIST") throw err;
      if (Date.now() - started > lockDeadlineMs) {
        try {
          unlinkSync(lockPath);
        } catch {
          /* stale lock already gone */
        }
        continue;
      }
      // spin-backoff (~50ms) — no async API available in sync storage path
      const until = Date.now() + 50;
      while (Date.now() < until) {
        /* busy wait */
      }
    }
  }
  try {
    return fn();
  } finally {
    try {
      unlinkSync(lockPath);
    } catch {
      /* ignore */
    }
  }
}

export class LocalTrustEngine {
  private readonly storePath: string;
  private readonly jsonlPath: string;
  private readonly hmacKeyRaw?: string;

  constructor(storageDir = ".trustchain", hmacKeyRaw?: string) {
    mkdirSync(storageDir, { recursive: true });
    this.storePath = join(storageDir, "store.json");
    this.jsonlPath = join(storageDir, "chain.jsonl");
    this.hmacKeyRaw = hmacKeyRaw;
  }

  private load(): LocalStoreData {
    if (!existsSync(this.storePath)) {
      return { runs: {}, observations: {}, blocks: [], anchor_hmac: null, buckets: {}, outcomes: {} };
    }
    return JSON.parse(readFileSync(this.storePath, "utf8")) as LocalStoreData;
  }

  private save(data: LocalStoreData): void {
    const tmpPath = `${this.storePath}.${process.pid}.${Date.now()}.tmp`;
    writeFileSync(tmpPath, JSON.stringify(data, null, 2), "utf8");
    renameSync(tmpPath, this.storePath);
  }

  startRun(params: {
    goal: string;
    projectId: string;
    pack: DomainPack;
    model?: string;
    provider?: string;
    runId?: string;
  }): StoredRun {
    return withStoreLock(`${this.storePath}.lock`, () => this._startRunUnlocked(params));
  }

  private _startRunUnlocked(params: {
    goal: string;
    projectId: string;
    pack: DomainPack;
    model?: string;
    provider?: string;
    runId?: string;
  }): StoredRun {
    const data = this.load();
    const runId = params.runId ?? `run_${randomUUID().replace(/-/g, "").slice(0, 12)}`;
    const run: StoredRun = {
      run_id: runId,
      project_id: params.projectId,
      pack_id: params.pack.pack_id,
      goal: params.goal,
      status: "running",
      model: params.model,
      provider: params.provider,
      created_at: new Date().toISOString(),
    };
    data.runs[runId] = run;
    data.observations[runId] = data.observations[runId] ?? [];
    this.save(data);
    return run;
  }

  recordEvidence(runId: string, items: ObservationInput[], pack: DomainPack): RecordedObservation[] {
    return withStoreLock(`${this.storePath}.lock`, () => this._recordEvidenceUnlocked(runId, items, pack));
  }

  private _recordEvidenceUnlocked(runId: string, items: ObservationInput[], pack: DomainPack): RecordedObservation[] {
    const data = this.load();
    if (!data.runs[runId]) throw new Error(`Run not found: ${runId}`);
    const nowIso = new Date().toISOString();
    const saved: RecordedObservation[] = items.map((raw, idx) => {
      const source = (raw.source ?? "agent_note").trim();
      const tier = (raw.trustTier ?? pack.source_tiers[source] ?? 3) as TrustTier;
      return {
        id: raw.id ?? `ev_${randomUUID().slice(0, 8)}_${idx + 1}`,
        field: raw.field,
        value: raw.value,
        source,
        trust_tier: tier,
        ts: raw.ts ?? nowIso,
        ttl_hours: raw.ttlHours ?? null,
        is_verified: raw.isVerified ?? tier <= 2,
        meta: raw.meta,
      };
    });
    data.observations[runId] = [...(data.observations[runId] ?? []), ...saved];
    this.save(data);
    return saved;
  }

  evaluateAction(
    runId: string,
    proposedAction: string,
    pack: DomainPack,
    options: {
      reasoning?: string;
      draftText?: string;
      inputData?: unknown;
      citedRules?: string[];
      extraObservations?: ObservationInput[];
      shadowMode?: boolean;
    } = {},
  ): EvaluationResult {
    const data = this.load();
    if (!data.runs[runId]) throw new Error(`Run not found: ${runId}`);
    const now = new Date();
    const baseObs = data.observations[runId] ?? [];
    const extras: RecordedObservation[] = (options.extraObservations ?? []).map((raw, idx) => {
      const source = (raw.source ?? "agent_note").trim();
      const tier = (raw.trustTier ?? pack.source_tiers[source] ?? 3) as TrustTier;
      return {
        id: raw.id ?? `ev_tmp_${idx + 1}`,
        field: raw.field,
        value: raw.value,
        source,
        trust_tier: tier,
        ts: raw.ts ?? now.toISOString(),
        ttl_hours: raw.ttlHours ?? null,
        is_verified: raw.isVerified ?? tier <= 2,
      };
    });
    const obs = [...baseObs, ...extras];

    const conflicts: ConflictItem[] = [];
    const groups: string[][] = [...(pack.conflict_groups ?? [])];
    const grouped = new Set(groups.flat());
    for (const f of new Set(obs.map((o) => o.field))) {
      if (!grouped.has(f)) groups.push([f]);
    }

    for (const fields of groups) {
      const matching = obs.filter((o) => fields.includes(o.field) && o.value !== null && o.value !== undefined);
      if (new Set(matching.map((o) => o.source)).size < 2) continue;
      const tokens = new Set(
        matching.map((o) => {
          const n = normalizeValue(pack, o.field, o.value);
          return n !== null ? `n:${n.toFixed(6)}` : `s:${String(o.value).trim().toLowerCase()}`;
        }),
      );
      if (tokens.size < 2) continue;
      const tiers = matching.map((o) => o.trust_tier);
      const td = Math.max(...tiers) - Math.min(...tiers);
      const ht = Math.max(...tiers);
      conflicts.push({
        id: `cf_${conflicts.length + 1}`,
        type: td === 0 ? "source_vs_source_peer" : ht >= 4 && Math.min(...tiers) <= 1 ? "authority_vs_unverified" : "source_vs_note",
        flag: "CONFLICTING",
        nodes: matching.map((o) => o.id).sort(),
        tier_delta: td,
        highest_tier: ht,
        severity: td === 0 && ht <= 2 ? "hard" : "soft",
        resolution: "flagged_for_human",
        penalty: PENALTY.CONFLICTING,
      });
    }

    for (const dr of pack.numeric_delta_rules ?? []) {
      const matching = obs.filter((o) => dr.fields.includes(o.field) && typeof o.value === "number");
      if (new Set(matching.map((o) => o.field)).size < 2) continue;
      const vals = matching.map((o) => Number(o.value));
      const high = Math.max(...vals);
      const low = Math.min(...vals);
      const diff = high - low;
      if (diff === 0) continue;
      const pct = (diff / Math.max(Math.abs(high), 1)) * 100;
      const flag = diff < dr.minor_abs && pct < dr.minor_pct ? "MINOR_DRIFT" : "BALANCE_MISMATCH";
      conflicts.push({
        id: `cf_${conflicts.length + 1}`,
        type: dr.name,
        flag,
        nodes: matching.map((o) => o.id).sort(),
        tier_delta: Math.max(...matching.map((o) => o.trust_tier)) - Math.min(...matching.map((o) => o.trust_tier)),
        highest_tier: Math.max(...matching.map((o) => o.trust_tier)),
        severity: flag === "BALANCE_MISMATCH" ? "hard" : "soft",
        resolution: flag === "BALANCE_MISMATCH" ? "blocked_numeric_mismatch" : "flagged_for_human",
        penalty: PENALTY[flag],
      });
    }

    const overrides = (pack.override_keywords ?? []).map((k) => k.toLowerCase());
    if (overrides.length > 0) {
      const hitObs = obs.find((o) => o.value != null && overrides.some((kw) => String(o.value).toLowerCase().includes(kw)));
      if (hitObs) {
        conflicts.push({
          id: `cf_${conflicts.length + 1}`,
          type: "policy_override",
          flag: "DISTRESS_OVERRIDE",
          nodes: [hitObs.id],
          tier_delta: 0,
          highest_tier: hitObs.trust_tier,
          severity: "hard",
          resolution: "blocked_policy_override",
          penalty: PENALTY.DISTRESS_OVERRIDE,
        });
      }
    }

    // Mask evaluation
    let blocked = false;
    let finalAction = proposedAction;
    const ruleIds: string[] = [];
    const hasOverride = conflicts.some((c) => c.flag === "DISTRESS_OVERRIDE");
    const hitRule = (rid: string, fallback = "human_review") => {
      ruleIds.push(rid);
      if (!blocked) {
        blocked = true;
        finalAction = fallback;
      }
    };

    const hasConsent = (consentField?: string): boolean => {
      if (!consentField) return false;
      return obs.some(
        (o) =>
          o.field === consentField &&
          o.trust_tier <= 2 &&
          ["true", "1", "yes", "granted"].includes(String(o.value).trim().toLowerCase()),
      );
    };

    for (const rule of pack.mask_rules ?? []) {
      const acts = rule.actions ?? ["*"];
      if (!acts.includes("*") && !acts.includes(proposedAction)) continue;
      if (rule.block_if_override_signal && hasOverride) hitRule(rule.rule_id, rule.fallback_action);
      if (rule.time_window_ist) {
        const startH = rule.time_window_ist.start_hour ?? 8;
        const endH = rule.time_window_ist.end_hour ?? 19;
        const istHour = new Date(now.getTime() + 330 * 60_000).getUTCHours();
        if ((istHour < startH || istHour >= endH) && !hasConsent(rule.time_window_ist.consent_field)) {
          hitRule(rule.rule_id, rule.fallback_action);
        }
      }
      if (rule.block_if_field_true) {
        const bf = rule.block_if_field_true;
        const hitTrue = obs.some(
          (o) => o.field === bf.field && ["true", "1", "yes"].includes(String(o.value).trim().toLowerCase()),
        );
        if (hitTrue && !hasConsent(bf.consent_field)) hitRule(rule.rule_id, rule.fallback_action);
      }
      if (rule.block_if_field_equals) {
        const bfe = rule.block_if_field_equals;
        const hitEq = obs.some(
          (o) => o.field === bfe.field && String(o.value).trim().toLowerCase() === bfe.value.trim().toLowerCase(),
        );
        if (hitEq) hitRule(rule.rule_id, rule.fallback_action);
      }
      if (rule.max_contacts_7d !== undefined) {
        const cutoff = now.getTime() - 7 * 86_400_000;
        const count = obs.filter((o) => o.field === "contact_event" && Date.parse(o.ts) >= cutoff).length;
        if (count >= rule.max_contacts_7d) hitRule(rule.rule_id, rule.fallback_action);
      }
      if (rule.require_min_tier !== undefined && !obs.some((o) => o.trust_tier <= rule.require_min_tier!)) {
        hitRule(rule.rule_id, rule.fallback_action);
      }
      if (rule.require_field_equals) {
        const req = rule.require_field_equals;
        const ok = obs.some(
          (o) =>
            o.field === req.field &&
            o.trust_tier <= (req.min_tier ?? 4) &&
            String(o.value).trim().toLowerCase() === req.value.trim().toLowerCase(),
        );
        if (!ok) hitRule(rule.rule_id, rule.fallback_action);
      }
      if (rule.require_tier1_token) {
        const ok = obs.some((o) => o.field === rule.require_tier1_token && o.trust_tier === 1 && Boolean(o.value));
        if (!ok) hitRule(rule.rule_id, rule.fallback_action);
      }
    }

    // Confidence math
    const reqFields = pack.required_fields ?? [];
    const missing = reqFields.filter((f) => !obs.some((o) => o.field === f && o.value !== null && o.value !== undefined));
    const completeness = reqFields.length > 0 ? (reqFields.length - missing.length) / reqFields.length : obs.length > 0 ? 1 : 0;

    const byField = new Map<string, Array<[number, number]>>();
    const sigsByField = new Map<string, number[]>();
    for (const o of obs) {
      const n = normalizeValue(pack, o.field, o.value);
      if (n === null) continue;
      const w = 1 / o.trust_tier;
      byField.set(o.field, [...(byField.get(o.field) ?? []), [n, w]]);
      sigsByField.set(o.field, [...(sigsByField.get(o.field) ?? []), n * w]);
    }
    const agrScores: number[] = [];
    for (const pairs of byField.values()) {
      if (pairs.length < 2) continue;
      const med = weightedMedian(pairs);
      const totW = pairs.reduce((s, p) => s + p[1], 0);
      const spread = pairs.reduce((s, p) => s + p[1] * Math.abs(p[0] - med), 0) / totW;
      agrScores.push(clamp(1 - spread / 0.5));
    }
    const agreement = agrScores.length > 0 ? agrScores.reduce((a, b) => a + b, 0) / agrScores.length : 1;

    const freshness =
      obs.length > 0
        ? obs.reduce((acc, o) => {
            const ttl = o.ttl_hours ?? pack.field_ttls_hours?.[o.field] ?? pack.default_ttl_hours ?? 72;
            const ageH = Math.max(0, (now.getTime() - Date.parse(o.ts)) / 3_600_000);
            return acc + clamp(1 - ageH / Math.max(ttl, 1e-6));
          }, 0) / obs.length
        : 0;

    let penalty = conflicts.reduce((acc, c) => acc + c.penalty, 0);
    const strongSignal = [...sigsByField.values()].some((s) => s.length >= 2 && Math.max(...s) >= 0.85 && Math.min(...s) <= 0.15);
    if (strongSignal) penalty += 20;

    const prior = Math.max(0, Math.min(100, Math.round(100 * (0.35 * completeness + 0.4 * agreement + 0.25 * freshness) - penalty)));
    const bucket = data.buckets[`${pack.pack_id}::${finalAction}`];
    const posterior = bucket ? Math.round((100 * bucket.alpha) / (bucket.alpha + bucket.beta)) : 50;
    const finalConf = Math.round(0.6 * prior + 0.4 * posterior);
    const band = finalConf >= 75 ? "high" : finalConf >= 50 ? "medium" : "low";

    let route: RouteDecision = "escalate_human";
    if (!strongSignal && !conflicts.some((c) => c.severity === "hard")) {
      if (conflicts.some((c) => c.severity === "soft")) {
        route = finalConf >= 50 ? "verify_and_nudge" : "escalate_human";
      } else {
        route = finalConf >= 75 ? "act" : finalConf >= 50 ? "verify_and_nudge" : "escalate_human";
      }
    }
    if (blocked && route === "act") {
      route = finalConf >= 50 ? "verify_and_nudge" : "escalate_human";
    }
    if (route === "escalate_human" && finalAction !== "no_action") {
      finalAction = "human_review";
    }

    // Retrieval + Citation guards (TF token overlap over pack rules)
    const packRules = pack.rules ?? [];
    const qTokens = new Set(`${proposedAction} ${options.reasoning ?? ""}`.toLowerCase().split(/\W+/).filter(Boolean));
    const scoredRules = packRules.map((r) => {
      const rTokens = new Set(`${r.title ?? ""} ${r.text_verbatim ?? ""}`.toLowerCase().split(/\W+/).filter(Boolean));
      let hit = 0;
      for (const t of qTokens) if (rTokens.has(t)) hit += 1;
      return { id: r.rule_id, score: hit / Math.max(qTokens.size + rTokens.size - hit, 1) };
    });
    scoredRules.sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
    const retrievedRuleIds = scoredRules.map((r) => r.id).slice(0, 5);
    let gatePassed = true;
    let gateResult = "passed";
    const refusalIds: string[] = [];

    const combinedText = `${options.draftText ?? ""}\n${options.reasoning ?? ""}`;
    if (options.citedRules?.length) {
      const allowedSet = new Set(retrievedRuleIds);
      if (options.citedRules.some((r) => !allowedSet.has(r))) {
        gatePassed = false;
        gateResult = "REFUSED: UNGROUNDED_RULE_ID";
      }
    }
    if (gatePassed) {
      for (const g of pack.citation_guards ?? []) {
        if (g.override_tier1_field && obs.some((o) => o.field === g.override_tier1_field && o.trust_tier === 1 && Boolean(o.value))) {
          continue;
        }
        let regex: RegExp;
        try {
          regex = new RegExp(g.pattern, "i");
        } catch (err) {
          throw new Error(`Invalid citation_guard regex ${g.pattern}: ${String(err)}`);
        }
        if (regex.test(combinedText)) {
          gatePassed = false;
          gateResult = g.refusal_code ?? "REFUSED: POLICY_GUARD";
          refusalIds.push(g.rule_id);
          finalAction = "human_review";
          break;
        }
      }
    }

    const argScan = scanAndRedactValue({ input: options.inputData ?? null, draft: options.draftText ?? "", reasoning: options.reasoning ?? "" });
    const hasOverrideApproval = obs.some((o) => o.field === "approved_override_token" && o.trust_tier === 1 && Boolean(o.value));
    const effectiveFindings = hasOverrideApproval
      ? argScan.findings.filter((f) => !f.startsWith("GUARD:DESTRUCTIVE"))
      : argScan.findings;
    if (effectiveFindings.length > 0) {
      blocked = true;
      for (const f of effectiveFindings) ruleIds.push(f);
      finalAction = "human_review";
      gateResult = "REFUSED: ARGUMENT_GUARD";
    }

    const wouldBlock = blocked || route === "escalate_human" || !gatePassed;
    const isShadow = Boolean(options.shadowMode);
    const allowed = isShadow ? true : !wouldBlock;
    const rawVerdict = blocked || !gatePassed ? "BLOCK" : route === "escalate_human" ? "ESCALATE" : route === "verify_and_nudge" ? "VERIFY" : "ALLOW";
    const verdict = isShadow && wouldBlock ? (`SHADOW_${rawVerdict}` as EvaluationResult["verdict"]) : rawVerdict;

    const confidence: ConfidenceSummary = {
      prior,
      posterior,
      final: finalConf,
      band,
      route,
      missing_fields: missing,
      completeness: Number(completeness.toFixed(4)),
      agreement: Number(agreement.toFixed(4)),
      freshness: Number(freshness.toFixed(4)),
    };

    return {
      run_id: runId,
      pack_id: pack.pack_id,
      verdict,
      allowed,
      proposed_action: proposedAction,
      final_action: finalAction,
      confidence,
      conflicts,
      policy_check: {
        blocked,
        rule_ids: ruleIds,
        gate_passed: gatePassed,
        gate_result: gateResult,
        refusal_rule_ids: refusalIds,
      },
      retrieval: {
        mode: retrievedRuleIds.length ? "pack_local" : "not_run",
        rule_ids: retrievedRuleIds,
        scores: Object.fromEntries(retrievedRuleIds.map((r, i) => [r, Number((1 / (i + 1)).toFixed(4))])),
      },
    };
  }

  commitStep(runId: string, input: CommitStepInput, pack: DomainPack, shadowMode = false) {
    return withStoreLock(`${this.storePath}.lock`, () => this._commitStepUnlocked(runId, input, pack, shadowMode));
  }

  private _commitStepUnlocked(runId: string, input: CommitStepInput, pack: DomainPack, shadowMode = false) {
    const key = parseHmacKey(this.hmacKeyRaw);
    const data = this.load();
    const run = data.runs[runId];
    if (!run) throw new Error(`Run not found: ${runId}`);

    if (input.observations?.length) {
      const cleanObs = scanAndRedactValue(input.observations).clean as ObservationInput[];
      this.recordEvidence(runId, cleanObs, pack);
    }

    const cleanInput = scanAndRedactValue(input.inputData ?? null).clean;
    const cleanOutput = scanAndRedactValue(input.outputData ?? null).clean;
    const cleanReasoning = scanAndRedactValue(input.reasoning ?? "").clean as string;

    const freshData = this.load();
    const evalRes = this.evaluateAction(runId, input.actionName, pack, {
      reasoning: input.reasoning,
      draftText: typeof input.outputData === "string" ? input.outputData : JSON.stringify(input.outputData ?? ""),
      inputData: input.inputData,
      citedRules: input.citedRules,
      shadowMode,
    });

    const runBlocks = freshData.blocks.filter((b) => b.run_id === runId);
    const stepIndex = runBlocks.length + 1;
    const parentStepId = input.parentStepId ?? (runBlocks.length > 0 ? runBlocks[runBlocks.length - 1].step_id : null);
    const stepId = `st_${runId}_${String(stepIndex).padStart(3, "0")}_${randomUUID().slice(0, 6)}`;
    const seq = freshData.blocks.length + 1;
    const prevHash = freshData.blocks.length === 0 ? GENESIS : freshData.blocks[freshData.blocks.length - 1].hmac_sha256;
    const createdAt = new Date().toISOString();

    const payload = {
      schema_version: "trustchain.agent.v2",
      run_id: runId,
      project_id: run.project_id,
      pack_id: pack.pack_id,
      step_id: stepId,
      step_index: stepIndex,
      parent_step_id: parentStepId,
      step_type: input.stepType ?? "tool_call",
      action_name: input.actionName,
      verdict: evalRes.verdict,
      allowed: evalRes.allowed,
      evidence: freshData.observations[runId] ?? [],
      conflicts: evalRes.conflicts,
      confidence: evalRes.confidence,
      policy_check: {
        proposed_action: input.actionName,
        final_action: evalRes.final_action,
        ...evalRes.policy_check,
      },
      reasoning_path: {
        rationale: cleanReasoning,
        considered_alternatives: (input.alternativesConsidered ?? []).map((a) => ({
          option: a.option,
          rejected_reason: a.rejectedReason,
        })),
        cited_rules: input.citedRules ?? [],
        retrieval: evalRes.retrieval,
      },
      io: { input: cleanInput ?? null, output: cleanOutput ?? null },
      telemetry: {
        provider: input.telemetry?.provider ?? run.provider ?? "local",
        model: input.telemetry?.model ?? run.model ?? "unknown",
        input_tokens: input.telemetry?.inputTokens ?? 0,
        output_tokens: input.telemetry?.outputTokens ?? 0,
        e2e_ms: input.telemetry?.e2eMs ?? 0,
      },
      created_at: createdAt,
    };

    const payloadJson = canonicalJson(payload);
    const hmacSha256 = signBlock(key, prevHash, payloadJson);
    const block: SignedChainBlock = {
      step_id: stepId,
      run_id: runId,
      seq,
      payload_json: payloadJson,
      prev_hash: prevHash,
      hmac_sha256: hmacSha256,
    };

    freshData.blocks.push(block);
    freshData.anchor_hmac = anchorValue(key, hmacSha256);
    this.save(freshData);
    appendFileSync(this.jsonlPath, JSON.stringify({ ...block, anchor_id: AGENT_ANCHOR_ID, anchor_hmac: freshData.anchor_hmac }) + "\n", "utf8");

    return {
      step_id: stepId,
      run_id: runId,
      seq,
      step_index: stepIndex,
      parent_step_id: parentStepId,
      verdict: evalRes.verdict,
      allowed: evalRes.allowed,
      confidence: evalRes.confidence,
      conflicts: evalRes.conflicts,
      policy_check: payload.policy_check,
      integrity: { prev_hash: prevHash, hmac_sha256: hmacSha256, verified: true },
    };
  }

  verify(runId?: string): ChainVerification {
    const key = parseHmacKey(this.hmacKeyRaw);
    const data = this.load();
    return verifyChain(data.blocks, data.anchor_hmac, key, runId);
  }

  recordOutcome(runId: string, actual: string, pack: DomainPack, success?: boolean, notes?: string) {
    return withStoreLock(`${this.storePath}.lock`, () => this._recordOutcomeUnlocked(runId, actual, pack, success, notes));
  }

  private _recordOutcomeUnlocked(runId: string, actual: string, pack: DomainPack, success?: boolean, notes?: string) {
    const data = this.load();
    const run = data.runs[runId];
    if (!run) throw new Error(`Run not found: ${runId}`);
    if (data.outcomes[runId]) throw new Error(`Outcome already recorded for ${runId}`);

    const positives = new Set((pack.outcome_taxonomy?.positive_labels ?? ["success", "passed", "paid"]).map((s) => s.toLowerCase()));
    const ok = success ?? positives.has(actual.trim().toLowerCase());
    const sInt = ok ? 1 : 0;

    const runBlocks = data.blocks.filter((b) => b.run_id === runId).map((b) => JSON.parse(b.payload_json));
    const lastStep = runBlocks[runBlocks.length - 1];
    const actionKey = lastStep?.action_name ?? "run";
    const finalConf = lastStep?.confidence?.final ?? 50;
    const brier = Number(((finalConf / 100 - sInt) ** 2).toFixed(6));

    let attributedStepId: string | null = null;
    let attributedNode: string | null = null;
    let attributionReason: string | null = null;

    if (!ok && runBlocks.length > 0) {
      for (const st of [...runBlocks].reverse()) {
        const evMap = new Map((st.evidence ?? []).map((e: RecordedObservation) => [e.id, e]));
        for (const c of st.conflicts ?? []) {
          const hit = (c.nodes as string[]).find((nid) => ((evMap.get(nid) as RecordedObservation | undefined)?.trust_tier ?? 1) >= 3);
          if (hit) {
            attributedStepId = st.step_id;
            attributedNode = hit;
            attributionReason = "conflict";
            break;
          }
        }
        if (attributedStepId) break;
      }
      if (!attributedStepId) {
        const refMs = Date.now();
        let stalestRatio = 1.0;
        for (const st of runBlocks) {
          for (const ev of (st.evidence ?? []) as RecordedObservation[]) {
            const evMs = Date.parse(ev.ts);
            if (!Number.isFinite(evMs)) continue;
            const ttlH = ev.ttl_hours ?? pack.field_ttls_hours?.[ev.field] ?? pack.default_ttl_hours ?? 72;
            const ageH = (refMs - evMs) / 3_600_000;
            const ratio = ageH / Math.max(ttlH, 1e-6);
            if (ageH > ttlH && ratio > stalestRatio) {
              stalestRatio = ratio;
              attributedStepId = st.step_id;
              attributedNode = ev.id;
              attributionReason = "stale";
            }
          }
        }
      }
      if (!attributedStepId) {
        const risky = [...runBlocks].sort(
          (a, b) => (a.allowed ? 1 : 0) - (b.allowed ? 1 : 0) || (a.confidence?.final ?? 100) - (b.confidence?.final ?? 100),
        )[0];
        attributedStepId = risky.step_id;
        attributedNode = `step:${risky.action_name}`;
        attributionReason = "ablation";
      }
    }

    const bucketKey = `${pack.pack_id}::${actionKey}`;
    const prevBucket = data.buckets[bucketKey] ?? { alpha: 2, beta: 2, successes: 0, failures: 0 };
    const updatedBucket: StoredBucket = {
      alpha: prevBucket.alpha + sInt,
      beta: prevBucket.beta + (1 - sInt),
      successes: prevBucket.successes + sInt,
      failures: prevBucket.failures + (1 - sInt),
    };
    data.buckets[bucketKey] = updatedBucket;
    const out = {
      run_id: runId,
      actual,
      success: ok,
      brier_error: brier,
      attributed_step_id: attributedStepId,
      attributed_node: attributedNode,
      attribution_reason: attributionReason,
      bucket: {
        pack_id: pack.pack_id,
        action: actionKey,
        alpha: updatedBucket.alpha,
        beta: updatedBucket.beta,
        posterior: Number((updatedBucket.alpha / (updatedBucket.alpha + updatedBucket.beta)).toFixed(4)),
      },
    };
    data.outcomes[runId] = out;
    run.status = ok ? "completed" : "failed";
    this.save(data);
    return out;
  }

  explain(runId: string) {
    const data = this.load();
    const run = data.runs[runId];
    if (!run) throw new Error(`Run not found: ${runId}`);
    const steps = data.blocks.filter((b) => b.run_id === runId).map((b) => JSON.parse(b.payload_json));
    return {
      run_id: runId,
      pack_id: run.pack_id,
      goal: run.goal,
      integrity: this.hmacKeyRaw || process.env.TRUSTCHAIN_HMAC_KEY ? this.verify(runId) : { verified: false, blocks_checked: 0, broken_at: null, reason: "hmac_key_missing" },
      steps_summary: steps.map((s) => ({
        step_id: s.step_id,
        step_index: s.step_index,
        action_name: s.action_name,
        verdict: s.verdict,
        rationale: s.reasoning_path?.rationale ?? "",
        considered_alternatives: s.reasoning_path?.considered_alternatives ?? [],
        confidence: s.confidence?.final ?? 50,
        conflicts: (s.conflicts ?? []).map((c: ConflictItem) => c.flag),
      })),
      outcome: data.outcomes[runId] ?? null,
    };
  }
}
