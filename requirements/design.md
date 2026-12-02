# TrustChain AI — Behaviour Design (partial)

**Status:** partial. **D2, D19, D20 locked** on 2 Dec 2026. **D9 locked** 2 Dec 2026 (below). No other behaviour constants are pending — the build may start.
**Authority:** subordinate to `01-prd.md`; this file is the source for pipeline, scoring, mask, and retrieval behaviour. (`feats.md` is retired — the feature acceptance matrix is `../docs/verification.md`.) If this file disagrees with `docs/*`, this file wins and the docs are updated in the same change.
**PRD note:** §6.4 says “any conflict → escalate”. D2 keeps that for hard conflicts and makes soft conflicts human-visible at `verify_and_nudge`, because the same PRD requires the Meera conflict case at ~62 % to nudge. This is an explicit, signed-off interpretation, not a silent override.

---

## 0. D9 — Insurance domain mapping (locked)

The second-domain proof (`domain = 'insurance_claim'`) reuses the same 6 tables, same pipeline, same viewer. Mapping:

| Loan-recovery concept | Insurance mapping |
|---|---|
| Case `domain` | `'insurance_claim'` |
| `policy_document` (Tier 1 source) | plays the role of `core_ledger` — authoritative facts: `claim_amount_paise`, `policy_status` |
| `claims_adjuster_note` (Tier 3 source) | plays the role of `agent_crm_note` — adjuster's assessment: `assessed_amount_paise`, `fraud_suspected` |
| `claimant_statement` (Tier 4 source) | plays the role of `borrower_self_report` — claimant's claim: `claimed_amount_paise`, `incident_description` |
| `payment_gateway` (Tier 1) | `claims_system` (Tier 1) — `payment_status` |
| `balance_delta` check | compares `claim_amount_paise` (policy doc) vs `assessed_amount_paise` (adjuster) with the same ₹10 / 1 % thresholds |
| Source-authority check | `claim_amount_paise` from `policy_document` vs `claimed_amount_paise` from `claimant_statement` |
| Distress cross-check | `fraud_suspected` on adjuster note vs `policy_status = ACTIVE` → `DISTRESS_OVERRIDE`-equivalent (same flag enum, resolution `blocked_outreach`) |
| Policy mask | **no-op** — returns `blocked=False`, `final_action=proposed_action`, `rule_ids=[]` (no RBI rules apply) |
| Scorer inputs | `missed_emis→0`, `dpd→0`, exposure = `claim_amount_paise`; reason codes: `claim_amount_mismatch`, `fraud_flag`, `high_value_claim` |
| Retrieval query | built from field names + values, same builder as loan domain |
| Rule citations | none (mask no-op); `cited_rules` may be empty; citation-gate subset check passes trivially when nothing is cited |

**Seed case:** `C-0004` insurance claim — policy doc says ₹50,000 claim approved, adjuster assessed ₹35,000, claimant states ₹50,000. Expected: one `balance_delta` conflict (`BALANCE_MISMATCH` → hard → `escalate_human`, `human_review`).

**Implementation:** `cases.domain` drives a small `DomainConfig` dataclass in `evidence.py` (field names, sources, mask on/off). No new tables, no second codebase.

---

## 1. D2 — Conflict severity and routing

### 1.1 Severity predicate

For each conflict, compute:

- `tier_delta` — absolute difference between the highest and lowest `trust_tier` among the conflicting evidence nodes.
- `highest_tier` — the highest `trust_tier` among those nodes.

A conflict is **hard** if any of these is true:

1. `flag = BALANCE_MISMATCH`
2. `flag = DISTRESS_OVERRIDE`
3. `flag = CONFLICTING`, `tier_delta = 0`, and `highest_tier <= 2`

Otherwise it is **soft**.

`PENDING_SETTLEMENT` and `MINOR_DRIFT` are always soft, regardless of tier. `BALANCE_MISMATCH` and `DISTRESS_OVERRIDE` are always hard.

### 1.2 Routing

**Hard conflict**

- `route = escalate_human`
- `final_action` is `human_review` or `no_action`
- `resolution`:
  - `BALANCE_MISMATCH` → `blocked_automated_demand`
  - `DISTRESS_OVERRIDE` → `blocked_outreach`
  - same-tier Tier 1/2 `CONFLICTING` → `flagged_for_human`

**Soft conflict**

- `route` follows the confidence band, but **never `act`**:
  - `C_final >= 75` → `verify_and_nudge`
  - `50 <= C_final < 75` → `verify_and_nudge`
  - `C_final < 50` → `escalate_human`
- `resolution`:
  - `CONFLICTING` → `flagged_for_human`
  - `PENDING_SETTLEMENT` → `soft_pause_4h`
  - `MINOR_DRIFT` → `flagged_for_human`

**No conflict**

- `C_final >= 75` → `act`
- `50 <= C_final < 75` → `verify_and_nudge`
- `C_final < 50` → `escalate_human`

### 1.3 Trace invariants

- Any conflict → `route != act`.
- `route = escalate_human` → `final_action` is `human_review` or `no_action`.
- `policy_check.blocked = true` → `route != act`.
- `resolution` describes the conflict disposition; it is **not** a second route. `route` is authoritative for routing.
- `conflict.severity` is stored in the trace for audit.

### 1.4 Meera fixture

Meera’s conflict is a Tier 1 ledger vs a Tier 3 CRM note:

- `flag = CONFLICTING`
- `tier_delta = 2`
- `highest_tier = 3`
- therefore **soft**
- `C_final = 62` → `verify_and_nudge`
- `resolution = flagged_for_human`
- `final_action = whatsapp_message`

This is the only reading that satisfies both the PRD’s “any conflict → escalate” sentence and the PRD’s Meera acceptance at ~62 %.

### 1.5 Acceptance tests

1. Meera fixture → soft → `verify_and_nudge`, `final_action = whatsapp_message`.
2. Tier 1 vs Tier 1 `CONFLICTING` → hard → `escalate_human`, `final_action = human_review`.
3. `BALANCE_MISMATCH` at 90 % → hard → `escalate_human`, no automated demand.
4. `DISTRESS_OVERRIDE` at 90 % → hard → `escalate_human`, no outreach.
5. `PENDING_SETTLEMENT` at 90 % → soft → `verify_and_nudge`, `soft_pause_4h`.
6. `MINOR_DRIFT` at 90 % → soft → `verify_and_nudge`, `flagged_for_human`.
7. No conflict at 76 % → `act`.
8. Any conflict → `route != act`.

---

## 3. D19 — Confidence Components (Locked)

### 3.1 Completeness
Required fields (7): `missed_emis`, `dpd`, `outstanding_paise`, `payment_status`, `balance_paise`, `after_hours_consent`, `distress_note`.
`Completeness = present_count / 7`. Missing `after_hours_consent` or `distress_note` counts as absent.

### 3.2 Agreement
For each field with ≥2 evidence nodes: compute tier-weighted disagreement.

**Per-field value normalization to [0, 1] (exact):**

| Field | Type | Normalization |
|---|---|---|
| `missed_emis` | numeric | `value / 6`, clamped [0,1] |
| `dpd` | numeric | `value / 180`, clamped [0,1] |
| `outstanding_paise` | numeric | `value / 10000000` (₹1 lakh = 10,000,000 paise), clamped [0,1] |
| `balance_paise` | numeric | `value / 10000000`, clamped [0,1] |
| `payment_status` | categorical | `paid = 1.0`, `unpaid = 0.0`, `pending = 0.5`, anything else = 0.0 |
| `payment_claim` | boolean | `true = 1.0`, `false = 0.0` |
| `after_hours_consent` | boolean | `granted = 1.0`, `refused/null = 0.0` |
| `distress_note` | boolean | `present = 1.0`, `absent = 0.0` |
| any other field | numeric fallback | `value / 100`, clamped [0,1]; non-numeric → excluded from Agreement |

**Weights:** `weight(node) = 1.0 / trust_tier` (T1=1.0, T2=0.5, T3=1/3, T4=0.25).

**Per-field agreement:**
```
median    = weighted median of normalized values (fallback: simple median)
spread    = sum(w_i * |v_i - median|) / sum(w_i)
max_spread = 0.5   # two nodes at 0.0 and 1.0 → spread 0.5 worst case
field_agreement = clamp(1 - spread / max_spread, 0, 1)
```
`Agreement = mean(field_agreement)` across multi-node fields. Single-node fields = 1.0. Fields with all-equal values = 1.0.

### 3.3 Freshness
Per node: `freshness = max(0, 1 - age_hours / ttl_hours)` where `age_hours = (context_time − node.ts)` in hours.

**TTL by field (exact):**
| Field(s) | TTL |
|---|---|
| `balance_paise`, `outstanding_paise`, `payment_status` | 24 h |
| `after_hours_consent`, consent-derived fields | 720 h (30 d) |
| `contact_event` | 168 h (7 d) |
| everything else (generic evidence) | 72 h |

`Freshness = mean(freshness)` across all evidence nodes. Missing `ts` → freshness 0.

### 3.4 Disagreement Penalty
Two sources, summed:

1. **Conflict penalties (D16):** sum of `penalty` over all conflicts on this decision (`CONFLICTING 18`, `PENDING_SETTLEMENT 0`, `MINOR_DRIFT 5`, `BALANCE_MISMATCH 20`, `DISTRESS_OVERRIDE 25`).
2. **Strong-signal rule:** if any field has two nodes with `signal_strength ≥ 0.85` and `≤ 0.15` simultaneously → **+20 and force `route = escalate_human`** (this holds even if the sum of conflict penalties would not).

`signal_strength = value_normalized(field) × trust_weight(node)` using the tables in §3.2 and §3.2 weights.

`Disagreement_Penalty = sum(conflict penalties) + (20 if strong-signal fired else 0)`.

### 3.5 Prior Formula
`C_prior = round(100 * (0.35 * Completeness + 0.40 * Agreement + 0.25 * Freshness) - Disagreement_Penalty)`, clamped [0, 100].

### 3.6 Posterior (Beta-Binomial)
Bucket key = `persona × final_action`.
`α₀ = β₀ = 2`.
`posterior = (α₀ + successes) / (α₀ + β₀ + total_outcomes)`.
`C_posterior = round(100 * posterior)`.

### 3.7 Final
`C_final = round(0.60 * C_prior + 0.40 * C_posterior)`.
Routing: ≥75 act; 50-74 verify_and_nudge; <50 escalate_human; any conflict → never act (D2).

---

## 4. Retrieval, reranking, and evaluation

**Status:** locked 2 Dec 2026. This is the only retrieval contract; code must not substitute a vector database or an agent framework.

### 4.1 Hybrid retrieval pipeline (Phase A — Hackathon)

1. **Normalise** the query: lowercase text for matching, but preserve rule IDs such as `454Y(8)` as single tokens.
2. **Sparse retrieval:** `bm25s.BM25` over the 26 rule texts; keep top 10.
3. **Dense retrieval:** FastEmbed `BAAI/bge-small-en-v1.5`, L2-normalised NumPy cosine; keep top 10.
4. **Fusion:** reciprocal rank fusion over the two ranked lists:
   `RRF(d) = Σ 1 / (60 + rank_i(d))`, ties broken by ascending rule ID.
5. **Output:** top 5 rule IDs from fused list (by RRF score) to the prompt and citation gate.

> **V2 Deferred (Phase B):** FlashRank neural reranker (`ms-marco-TinyBERT-L-2-v2`) and deterministic policy reranker (exact_id, clause_family, domain, modal_obligation, generic_only weights) are specified in `trustchain-ai-updated-tech-stack.md` for post-hackathon integration. Phase A ships with RRF-only ranking; the citation gate validates against the RRF top-5.

### 4.2 Fallbacks (Phase A)

- Dense model download fails → keep `bm25s` top-10 as candidates; log `rag_mode = "bm25_only"`.
- Both model downloads fail → keyword-overlap scoring; log `rag_mode = "keyword_only"`.
- The citation gate operates identically regardless of retrieval mode.

### 4.3 Trace metadata

`reasoning_path.retrieval` is an **optional additive** subkey:

```json
{
  "mode": "hybrid_rrf",
  "sparse_top": ["..."],
  "dense_top": ["..."],
  "fused_top": ["..."],
  "reranked_top": ["..."],
  "scores": {"...": 0.83}
}
```

It is signed with the rest of `reasoning_path`. It never changes routing.

### 4.4 Evaluation

- **Golden set:** 20 synthetic queries with expected rule IDs from `requirements/05-rbi-guidelines.json`.
- **Deterministic release gate (Phase A):** every expected rule ID appears in the top 5 from RRF; report recall@5 and MRR.
- **RAGAS:** dev-only, imported only by `scripts/eval_rag.py`. Report `ContextPrecision`, `ContextRecall`, and `Faithfulness` using a local Ollama judge. If the local judge is unreliable, leave the RAGAS columns blank and report deterministic metrics only.
- Retrieval scores rank candidates; they never override the citation gate.
