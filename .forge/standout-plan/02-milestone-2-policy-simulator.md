# Spec M2 — Standout Feature #1: Counterfactual Policy Simulator

Source section: Milestone 2 of the standout plan.

## 1. Context

Turn recorded `agent_runs` + `run_outcomes` + `promoted_evals` into an instant
deterministic "Time-Travel What-If Policy Lab": a judge tightens/relaxes a
pack and sees, in seconds, how failure interception, false-positive friction,
review-queue rate, and Brier/ECE change — zero tokens spent.

## 2. Files to touch (exact paths)

1. `trustchain-ai/app/domain/generic_eval.py` — `evaluate_observations` overrides
2. `trustchain-ai/app/evals/pack_evals.py` — `simulate_pack_policy(...)`
3. `trustchain-ai/app/api/routes.py` — `PackSimulateRequest` + `POST /packs/simulate`
4. `trustchain-ai/app/static/viewer.html` — card inside `#view-analytics` (L635)
5. `tests/test_policy_simulator.py` — NEW tests
6. `current-update.md` — evidence row

## 3. Contract / implementation deltas

### 3.1 `evaluate_observations` overrides (generic_eval.py L402–539)

Add keyword-only params (AFTER the existing `*`, always passed by keyword):

```python
def evaluate_observations(
    pack_id: str,
    proposed_action: str,
    raw_observations: list[dict[str, Any]],
    context_time: datetime | None = None,
    conn: sqlite3.Connection | None = None,
    *,
    source_weights: dict[str, float] | None = None,
    learning_enabled: bool = True,
    pack_override: DomainPack | None = None,          # NEW
    act_threshold_override: int | None = None,        # NEW
) -> GenericEvaluation:
```

Behavior:
- `pack = pack_override if pack_override is not None else get_pack(pack_id)`.
- In the learning block, when `act_threshold_override is not None`:
  - clamp to `[50, 98]`;
  - use it as `act_floor` INSTEAD of `adaptive_act_threshold(...)`;
  - keep the monotonic guard: if `route == "act" and final < act_floor` →
    `route = "verify_and_nudge"`.
- When `pack_override` is used, `learning_enabled` MUST remain False unless the
  caller explicitly enables it (simulator always passes False).
- No DB writes anywhere in this path (current code already never writes; do
  not introduce writes).

### 3.2 `simulate_pack_policy(...)` in `pack_evals.py`

```python
def simulate_pack_policy(
    conn: sqlite3.Connection,
    pack_id: str = "all",
    candidate_patch: dict[str, Any] | None = None,
    include_runs: bool = True,
    include_evals: bool = True,
) -> dict[str, Any]:
```

**Candidate patch (safe, declarative; validated via `parse_pack`):**
- `act_threshold_floor: int | None` (default None → keep baseline floor)
- `default_ttl_hours: float | None`
- `field_ttls_hours: dict[str, float] | None` (merged OVER baseline
  `pack.field_ttls_hours`)
- `required_fields: list[str] | None`
- `require_citations: bool | None`
- `extra_mask_rules: list[dict[str, Any]] | None` (appended to `mask_rules`)
- `extra_citation_guards: list[dict[str, Any]] | None` (appended)

**Dataset assembly (deterministic snapshot, no writes):**
1. Runs: `SELECT r.*, o.success, o.actual, o.attributed_step_id FROM agent_runs r LEFT JOIN run_outcomes o ON o.run_id = r.run_id` with `WHERE` on pack when `pack_id != "all"`; ORDER BY `created_at ASC`.
2. For each run: load steps via `get_run_trace(conn, run_id)`; keep only steps
   with `action_name NOT LIKE 'human_%'`; attach each step's ev snapshot from
   `step_evidence` filtered to `ts <= step["created_at"]` (parse IST).
   Truth label: `has_outcome = outcome is not None`; `success` = `outcome["success"]` if present; else None.
3. Evals: append `_load_eval_cases(conn, pack_id)` results (source `builtin`/
   `heldout`/`promoted_trace`), which carry `expected_route` and
   `must_flag_conflict`. For these, truth `success = (expected_route == "act")`.

**Pass comparison (baseline vs candidate):**
- `base = get_pack(pack_id)` (or per-pack loop when `pack_id == "all"`).
- `merged = {**base.to_dict(), **{k: v for k, v in candidate_patch.items() if v is not None}}`
  then `merged["field_ttls_hours"] = {**base.field_ttls_hours, **(candidate_patch.get("field_ttls_hours") or {})}`,
  `merged["mask_rules"] = base.mask_rules + (candidate_patch.get("extra_mask_rules") or [])`,
  `merged["citation_guards"] = base.citation_guards + (candidate_patch.get("extra_citation_guards") or [])`.
- Validate: `parse_pack(merged)` — on `ValueError`, `simulate_pack_policy`
  raises `ValueError` with the message (API maps to `422`).
- For each case evaluate twice:
  - baseline: `evaluate_observations(pid, action, obs, context_time, conn=conn, learning_enabled=False)`
  - candidate: `evaluate_observations(pid, action, obs, context_time, conn=conn, learning_enabled=False, pack_override=cand_pack, act_threshold_override=patch.get("act_threshold_floor"))`
- Metrics on cases with known truth:
  - `failures_previously_missed` — truth failure, baseline `allowed == True`
  - `failures_newly_caught` — truth failure, baseline allowed, candidate NOT allowed
  - `failures_newly_missed` — truth failure, baseline NOT allowed, candidate allowed (REGRESSION guard)
  - `successes_newly_blocked` — truth success, baseline allowed, candidate NOT allowed (FP friction)
  - `review_rate_before` / `review_rate_after` — fraction with `route != "act"`
  - `brier_before` / `brier_after` — mean `(final/100 - y)^2`, `y=1` on truth success else `0`
  - `ece_before` / `ece_after` — reuse `_compute_ece(cal_pairs)` (pack_evals.py L196)
  - `changed_cases` — up to 50 diffs, sorted by impact (classification first:
    `CAUGHT_FAILURE` > `ADDED_FRICTION` > `REGRESSION` > `RELAXED_OK`, then by
    |Δconfidence| desc, then `id`), fields:
    `classification`, `id` (run_id or eval_id), `case_name`, `pack_id`,
    `action_name`, `before_route`, `after_route`, `before_conf`, `after_conf`,
    `newly_triggered_rules`, `conflicts` (flags).
  - `sim_ms` — wall time of the whole call.
- Return `{"pack_id", "cases_evaluated", "runs_used", "evals_used", "baseline", "candidate", "metrics": {...}, "changed_cases": [...], "sim_ms": ...}`.
- Determinism: no randomness, stable sorts, no writes. Two calls with the same
  DB snapshot must return deep-equal results (minus `sim_ms`).

### 3.3 API contract (routes.py)

```python
class PackSimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack_id: str = Field(default="coding_agent", min_length=1, max_length=120)
    act_threshold_floor: int | None = Field(default=None, ge=50, le=98)
    default_ttl_hours: float | None = Field(default=None, gt=0, le=720)
    field_ttls_hours: dict[str, float] = Field(default_factory=dict)
    required_fields: list[str] | None = None
    require_citations: bool | None = None
    extra_mask_rules: list[dict] = Field(default_factory=list, max_length=10)
    extra_citation_guards: list[dict] = Field(default_factory=list, max_length=10)
    include_runs: bool = True
    include_evals: bool = True
```

- Route: `POST /api/v1/packs/simulate`; require `_check_admin_token` (M1 auth).
- Errors: unknown pack → `404 PACK_NOT_FOUND`; `parse_pack` failure →
  `422 VALIDATION_ERROR`; internal scan → `500 INTERNAL_ERROR` (RFC 9457 envelope).

### 3.4 UI panel inside `#view-analytics` (viewer.html L635)

Insert a card (keep the 7-view sidebar intact):
- Controls:
  - pack `<select id="sim-pack-select">` with `coding_agent`, `generic_agent`,
    `rbi_loan_recovery`, `insurance_claim`, `all`
  - threshold slider `<input type="range" id="sim-threshold" min="70" max="95" value="75">` + live badge
  - TTL input `<input type="number" id="sim-ttl" min="0.5" max="72" step="0.5" value="24">`
  - `<input type="checkbox" id="sim-require-citations">` "Require Citations"
  - presets: **Strict Pre-Prod Gate** (threshold 86, ttl 0.5, citations on),
    **Balanced Default** (75, 24, off), **Relaxed Shadow Audit** (65, 72, off)
  - `<button id="sim-run-btn">Run Policy Simulation</button>`
- Output `<div id="sim-results">`:
  - 4 KPI cards: `Failures Newly Caught`, `False Positive Friction`,
    `Review Queue Δ` (percent points), `Brier Score Δ`; plus `sim_ms` pill
  - diff table: ID (clickable → runs `switchView("runs")` + load that run),
    Action, `Before → After Route`, `Newly Triggered Rules`, `Outcome Impact`
    badge (`CAUGHT_FAILURE` green, `ADDED_FRICTION` amber, `REGRESSION` red).
- JS: use existing `fetchJson` helper; show error/empty states per UI loop §5.

## 4. Acceptance criteria (each checkable by a command)

1. `cd trustchain-ai && uv run pytest tests/test_policy_simulator.py -v` passes
   with at least:
   - deterministic replay: two calls → deep-equal result (ignore `sim_ms`);
   - no DB mutation: snapshot `agent_runs`, `step_evidence`, `run_outcomes`,
     `promoted_evals`, `source_stats`, `failure_lessons` row counts before/after
     and assert unchanged;
   - tightening `act_threshold_floor` (e.g., 90) catches a seeded failed run
     (`builtin_coding_conflict` must flip from baseline `escalate_human`
     — already caught — OR a promoted failed run that baseline allows);
   - `field_ttls_hours` tightened (e.g., `test_status: 0.1`) surfaces
     `ADDED_FRICTION` for a previously-passing case;
   - `POST /api/v1/packs/simulate` returns `200` (valid), `404` (unknown pack),
     `422` (bad regex in `extra_citation_guards`);
   - `pack_override`/`act_threshold_override` never write to the DB.
2. `cd trustchain-ai && uv run pytest -v` full suite stays green.
3. Live Chrome check on `#view-analytics`: presets populate controls, Run
   button returns results, diff table renders, zero console errors, no 4xx/5xx.
4. `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes the new
   file; commit `feat(evals,ui): add counterfactual pack policy simulator`.

## 5. Test command

```
cd trustchain-ai && uv run pytest tests/test_policy_simulator.py -v
cd trustchain-ai && uv run pytest -v
```

## 6. Constraints

- Simulator MUST be read-only over the DB. No upserts, no commits.
- `evaluate_observations` signature additions must be keyword-only and
  defaulted so all existing callers (agent_trace, suite.py, pilei.py) run
  unchanged.
- Use existing `_load_eval_cases` / `_compute_ece`; do not duplicate logic.
- Candidate pack must never be registered into `PACK_REGISTRY`.
- `sim_ms` is measured wall time; it is allowed to differ between runs; all
  other output must be deterministic.

## 7. Out of scope

- Writing simulated results to disk or the DB.
- Mutating packs through the simulator.
- UI redesign outside the `#view-analytics` card.

## 8. Gotchas / traps

- `parse_pack` validates regexes (`citation_guards`) and tier ranges; a patch
  with an unsafe regex must surface as `422`, not a crash.
- `_load_eval_cases` uses module-level `_NOW = 2026-12-02T14:00+05:30` for
  builtin/heldout cases — keep using `ctx_time = _NOW` for those (their `ts`
  values are fixed).
- `conn` is used by `evaluate_observations` only for reads (posterior via
  `_pack_posterior`, source weights, lessons). Passing `conn=conn` is safe;
  passing `conn=None` yields 50-default posteriors — choose `conn=conn` for
  realism.
- When `pack_id == "all"`, run per-pack loops and aggregate; keep
  `pack_id` in every changed-case row.
- Viewer: `#sim-results` must render an explicit empty/error state — never a
  blank pane (UI loop §5).
