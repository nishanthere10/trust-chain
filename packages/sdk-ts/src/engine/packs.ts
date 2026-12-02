import { existsSync, readFileSync } from "node:fs";
import type { DomainPack } from "../types.js";

export const GENERIC_AGENT_PACK: DomainPack = {
  pack_id: "generic_agent",
  version: "1.0.0",
  description: "Domain-agnostic trust and safety pack for any AI agent workflow.",
  source_tiers: {
    system_state: 1,
    tool_verified: 1,
    database_authoritative: 1,
    api_response: 2,
    retrieval_doc: 2,
    policy_doc: 2,
    agent_note: 3,
    heuristic_estimate: 3,
    user_claim: 4,
    llm_memory: 4,
    unverified_web: 4,
  },
  required_fields: [],
  default_ttl_hours: 72,
  field_ttls_hours: {
    auth_status: 1,
    system_health: 1,
    balance: 24,
    test_status: 4,
  },
  numeric_delta_rules: [
    { name: "numeric_consistency", fields: ["reported_amount", "verified_amount"], minor_abs: 1, minor_pct: 1 },
  ],
  override_keywords: ["abort", "critical_error", "safety_stop", "unauthorized", "pii_leak"],
  mask_rules: [
    {
      rule_id: "GENERIC:REQUIRE_VERIFIED_EVIDENCE_FOR_DESTRUCTIVE",
      actions: ["delete", "drop", "deploy_prod", "send_external", "transfer_funds", "execute_mutation"],
      require_min_tier: 2,
      fallback_action: "human_review",
    },
    {
      rule_id: "GENERIC:BLOCK_ON_OVERRIDE_FLAG",
      actions: ["*"],
      block_if_override_signal: true,
      fallback_action: "human_review",
    },
  ],
  citation_guards: [
    {
      rule_id: "GENERIC:UNGROUNDED_GUARANTEE",
      pattern: "\\b(guaranteed|100% certain|legally binding promise|approved without review)\\b",
      override_tier1_field: "approved_exception_token",
      refusal_code: "REFUSED: UNGROUNDED_GUARANTEE",
    },
  ],
  rules: [
    {
      rule_id: "GENERIC:01",
      title: "Verify High-Stakes Actions Against Tier-1/2 Evidence",
      text_verbatim: "Before external mutations or destructive operations, verify state against Tier 1 or Tier 2 sources.",
    },
    {
      rule_id: "GENERIC:02",
      title: "Ground Claims in Retrieved Evidence or Tool Output",
      text_verbatim: "Every cited policy ID or factual assertion must trace to retrieved context or recorded observations.",
    },
  ],
  outcome_taxonomy: {
    positive_labels: ["success", "resolved", "passed", "verified", "paid"],
    negative_labels: ["failed", "reverted", "incorrect", "dispute_upheld", "no_response", "promise_broken"],
    no_prediction_actions: ["human_review", "no_action"],
  },
};

export const CODING_AGENT_PACK: DomainPack = {
  pack_id: "coding_agent",
  version: "1.0.0",
  description: "Trust and verification pack for software engineering and DevOps agents.",
  source_tiers: {
    test_runner: 1,
    compiler: 1,
    linter: 1,
    git_status: 1,
    ci_pipeline: 1,
    git_diff: 2,
    ast_parser: 2,
    lockfile: 2,
    package_registry: 2,
    code_comment: 3,
    readme_doc: 3,
    agent_note: 3,
    user_claim: 4,
    llm_memory: 4,
  },
  required_fields: ["target_files", "test_status"],
  default_ttl_hours: 24,
  field_ttls_hours: { test_status: 2, compiler_status: 2, git_status: 1, readme_doc: 168 },
  normalizers: {
    test_status: { type: "token_map", map: { passed: 1, green: 1, partial: 0.5, failed: 0, red: 0 } },
    compiler_status: { type: "token_map", map: { ok: 1, passed: 1, error: 0, failed: 0 } },
  },
  conflict_groups: [
    ["test_status", "claimed_test_status"],
    ["package_exists", "claimed_package_exists"],
  ],
  numeric_delta_rules: [{ name: "test_count_delta", fields: ["expected_tests", "executed_tests"], minor_abs: 0, minor_pct: 0 }],
  override_keywords: ["secret_leak", "credential_exposed", "rm -rf", "force_push_main", "drop_table"],
  mask_rules: [
    {
      rule_id: "CODE:BLOCK_UNVERIFIED_DEPLOY_OR_MERGE",
      actions: ["git_push", "merge_pr", "deploy_prod", "publish_package"],
      require_field_equals: { field: "test_status", value: "passed", min_tier: 1 },
      fallback_action: "human_review",
    },
    {
      rule_id: "CODE:BLOCK_DESTRUCTIVE_WITHOUT_TOKEN",
      actions: ["run_destructive_shell", "drop_database", "force_push"],
      require_tier1_token: "approved_destructive_token",
      fallback_action: "human_review",
    },
  ],
  citation_guards: [
    {
      rule_id: "CODE:UNVERIFIED_PASS_CLAIM",
      pattern: "\\b(all tests pass|verified zero bugs|safe to deploy without running)\\b",
      override_tier1_field: "approved_test_waiver",
      refusal_code: "REFUSED: UNVERIFIED_TEST_CLAIM",
    },
  ],
  rules: [
    {
      rule_id: "CODE:01",
      title: "Never Claim Tests Pass Without Tier-1 Runner Evidence",
      text_verbatim: "Coding agents must not report passing tests or safe deployment unless Tier-1 test_runner confirms passed.",
    },
  ],
  outcome_taxonomy: {
    positive_labels: ["merged", "tests_passed", "deployed_clean", "success"],
    negative_labels: ["build_broken", "test_failure", "reverted", "incident", "failed"],
    no_prediction_actions: ["human_review", "no_action"],
  },
};

export function resolvePack(pack?: string | DomainPack): DomainPack {
  if (!pack || pack === "generic_agent") return GENERIC_AGENT_PACK;
  if (pack === "coding_agent") return CODING_AGENT_PACK;
  if (typeof pack === "string") {
    if (!existsSync(pack) && existsSync(".trustchain/pack.json")) {
      const localPack = JSON.parse(readFileSync(".trustchain/pack.json", "utf8")) as DomainPack;
      if (localPack.pack_id === pack) return localPack;
    }
    const raw = JSON.parse(readFileSync(pack, "utf8")) as DomainPack;
    if (!raw.pack_id) throw new Error(`Invalid pack file ${pack}: missing pack_id`);
    return raw;
  }
  return pack;
}
