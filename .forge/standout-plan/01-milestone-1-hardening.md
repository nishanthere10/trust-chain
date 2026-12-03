# Spec M1 — Core Hardening, Live LLM Benchmarks & Repo/Doc Sync

Source section: Milestone 1 of the standout plan.

## 1. Context

Eliminate every technical flaw a judge reading the code or the PPT AI
Checklist will catch: blanket override tokens from `approve_run`, `human_*`
bucket pollution, spoofable `Host` header auth bypass, per-call MCP DB init,
blocking LLM calls on the FastAPI event loop, TS PII-regex drift, and stale
benchmark/doc numbers. No new dependencies.

## 2. Files to touch (exact paths)

1. `trustchain-ai/app/domain/agent_trace.py` — approval leases, bucket fix, source filtering
2. `trustchain-ai/app/domain/generic_eval.py` — lease-aware mask/citation-guard checks
3. `trustchain-ai/app/domain/trace_learning.py` — (no change required; see 4.2.3)
4. `trustchain-ai/app/api/routes.py` — `RunApproveRequest` + `_check_admin_token` + `_mcp_asgi_mount` guard wiring
5. `trustchain-ai/app/main.py` — `_mcp_asgi_mount` auth guard + `_check_admin_token` import
6. `trustchain-ai/app/mcp/server.py` — `_ensure_db` once-per-path init
7. `trustchain-ai/app/ai/full_pipeline.py` — offload sync provider calls to thread
8. `packages/sdk-ts/src/engine/localEngine.ts` — regex parity + lockfile
9. `packages/sdk-ts/src/client.ts` — lock scope around local mutations
10. `trustchain-ai/app/static/viewer.html` — approve button passes `target_action`; lease badge
11. `tests/test_milestone1_hardening.py` — NEW tests (created by the agent)
12. `packages/sdk-ts/tests/` — add redaction-parity + lock-safety tests (existing `npm test` convention)
13. `docs/benchmark.md`, `current-update.md` — sync measured numbers/status

## 3. Contract / implementation deltas

### 3.1 Scoped single-use approval leases

Current verified state:
- `approve_run` (agent_trace.py L968–1014) emits `approved_override_token`,
  `approved_test_waiver`, `approved_destructive_token` unconditionally on approve.
- `evaluate_step_action` (agent_trace.py L235–242) suppresses destructive
  findings when ANY `approved_override_token` tier-1 obs exists.
- `apply_pack_mask` (generic_eval.py L385–393) honors `require_tier1_token`
  by raw field presence.
- `check_pack_citation_guards` (generic_eval.py L559–566) honors
  `override_tier1_field` by raw field presence.
- `commit_agent_step` (agent_trace.py L363–533) signs one step per call.

Required changes:

**(a) New helpers in `agent_trace.py` (module level):**
- `_latest_blocked_step(conn, run_id) -> dict | None`
  `SELECT payload_json FROM agent_steps WHERE run_id=? AND step_id != '__agent_head__' ORDER BY step_index DESC LIMIT 1`;
  parse JSON; return it only if `verdict in ("BLOCK", "ESCALATE")`; else None.
- `_approval_lease_expired(value: dict, now: datetime) -> bool`
  parse `value["expires_at"]` with `datetime.fromisoformat` (ensure tz-aware;
  naive → assume IST); expired if `expires_at <= now`.
- `_active_approval_leases(observations, proposed_action, now) -> list[dict]`
  returns obs where `obs.field == "approved_action_lease"`, `obs.trust_tier == 1`,
  `value` is dict, `value.get("action_name") in (proposed_action, "*")`,
  not expired, and `value["approval_id"]` not in the set of
  `approval_id` values of any obs with `field == "consumed_approval_lease"`.
- `_lease_allows_observation(obs, leases) -> bool`
  `meta`/`value` has no `approval_id` (legacy fixture) OR its `approval_id`
  is in `{l.approval_id for l in leases}`.

**(b) `approve_run` signature (agent_trace.py L968; routes.py L886–890):**
- Add params `target_action: str | None = None`, `lease_ttl_minutes: int = 30`.
- Compute `scoped_action`:
  - if `target_action` given → use it;
  - elif `_latest_blocked_step` returns payload → use its `action_name`;
  - else → raise `ValueError("target_action required: no blocked step found")`
    UNLESS `target_action == "*"` was explicitly passed.
- Compute `expires_at = (now + timedelta(minutes=lease_ttl_minutes)).isoformat(timespec="seconds")`.
- Emit (replacing the 3 blanket obs):
  - always: `{"field": "approved_action_lease", "value": {"approval_id": approval_id, "action_name": scoped_action, "expires_at": expires_iso, "uses": 1}, "source": "human_reviewer", "trust_tier": 1, "is_verified": True, "meta": {"scoped_action": scoped_action}}`
  - only if `scoped_action` requires it (derive from `get_pack(run["pack_id"])`):
    - for each mask rule whose `actions` contain `scoped_action` and which sets
      `require_tier1_token` → emit `{"field": <that token field>, "value": approval_id, "source": "human_reviewer", "trust_tier": 1, "is_verified": True, "meta": {"approval_id": approval_id, "scoped_action": scoped_action}}`
    - for each citation guard whose `override_tier1_field` is set AND whose
      refusal code would apply → emit that `override_tier1_field` token with the
      same `meta`.
    - if the blocked step's `policy_check.guard_findings` contained a
      `destructive` finding → emit `approved_override_token` with the same `meta`.
  - Never emit more than one non-lease token per approval.
- Keep `human_<decision>` step commit flow unchanged except observations list.

**(c) Lease-aware checks:**
- `evaluate_step_action` (agent_trace.py L235–242): compute `leases` once;
  replace `has_override_approval` with a check that uses
  `_lease_allows_observation` for `approved_override_token`.
- `apply_pack_mask` (generic_eval.py L385–393): add optional keyword param
  `approval_leases: list[dict] | None = None`; for `require_tier1_token`,
  accept the token obs only if `_lease_allows_observation(obs, leases)`.
  (Callers that don't pass leases preserve legacy behavior.)
- `check_pack_citation_guards` (generic_eval.py L542–568): add optional keyword
  param `approval_leases`; apply the same `_lease_allows_observation` filter to
  `override_tier1_field` observations.

**(d) Consumption in `commit_agent_step` (agent_trace.py L363–533):**
- After `evaluation = evaluate_step_action(...)` and BEFORE inserting the step
  row, in the same `begin_immediate` transaction:
  - if `not action_name.startswith("human_")` and `evaluation["allowed"]`:
    - `leases = _active_approval_leases(all_obs, action_name, ts_now)`
    - if `leases` is non-empty → insert one `step_evidence` row:
      `field="consumed_approval_lease"`, `value={"approval_id": <id of the single lease used>, "consumed_by_step_id": step_id, "action_name": action_name}`,
      `source="trustchain_engine"`, `trust_tier=1`, `is_verified=1`,
      `ts=ts_now.isoformat(...)`, `meta_json='{}'`.
    - `step_id` must be computed BEFORE this insert (order: compute `step_id` →
      evaluate → insert consumed lease → insert step row → anchor → commit).
- This makes the *second* invocation of the same (or any) dangerous action
  blocked again because the lease is now consumed.

### 3.2 Outcome bucket attribution & learning precision

- `record_run_outcome` (agent_trace.py L777–965):
  - Replace `last_step = steps[-1]` with:
    `domain_steps = [s for s in steps if not str(s.get("action_name","")).startswith("human_")]`
    `target_step = domain_steps[-1] if domain_steps else (steps[-1] if steps else None)`
  - Use `target_step["action_name"]` for `action_key`; `prior`/`posterior`
    from `target_step["confidence"]`.
  - Keep `blamed_step_obj` logic for lessons (still the attributed step).
  - When calling `update_source_stats(...)`, build `sources` from `target_step`
    evidence filtered to: `trust_tier <= 3` OR tier-4 observations whose field
    also has a tier ≤ 3 observation on the same step (corroborated).
    Do NOT change `update_source_stats` itself; filtering happens here.
- `trace_learning.py`: NO code change required for M1. Do NOT add
  `caution_delta` decay unless you can prove `tests/test_trace_learning.py`
  stays 100% green; the default mandate is: keep `caution_delta` monotonic
  (the plan marks decay optional — treat as out of scope).

### 3.3 Auth & loopback hardening

- `_check_admin_token` (routes.py L57–69):
  - Replace `host_hdr` with `client_host = (request.client.host if request.client else "").strip().lower()`.
  - Loopback = `client_host in ("127.0.0.1", "::1", "localhost")` OR
    (`client_host == "testclient"` AND `"PYTEST_CURRENT_TEST" in os.environ`).
  - Keep `"testserver"` accepted as loopback for compat with existing tests.
  - When `TRUSTCHAIN_API_TOKEN` is set → require `Bearer <token>` verified with
    `hmac.compare_digest` (unchanged logic).
  - When NOT set → allow only if loopback (per above); else `401 UNAUTHORIZED`.
- Extend the same check to run/learning mutation routes; `POST /runs`,
  `POST /runs/{run_id}/evidence`, `POST /runs/{run_id}/steps`,
  `POST /runs/{run_id}/outcome`, `POST /runs/{run_id}/approve`,
  `POST /learning/lessons/{lesson_id}/dismiss`, `POST /evals/promote/{run_id}`,
  `POST /packs/simulate` (M2), plus existing admin routes (`/graph/query`,
  `/rules/ingest`, `POST /packs`).
- `_mcp_asgi_mount` (main.py L92–101): call the SAME `_check_admin_token`
  logic before forwarding to the MCP ASGI app; on `HTTP /mcp` only (stdio is
  inherently local). Import `_check_admin_token` from `app.api.routes` in
  `main.py` (no circular import: routes.py does not import main.py).

### 3.4 MCP one-time init + async LLM + TS parity

- `mcp/server.py` `_ensure_db` (L74–91):
  - module-level `_INITIALIZED_DB_PATHS: set[str] = set()`
  - resolve `db_path = str(app.db.DB_PATH.resolve())`; run
    `ensure_dev_hmac_key` + local pack registration + `init_db()` only once per
    resolved path; still return a fresh `get_conn()` every call.
- `full_pipeline.py` (L129–131): wrap `_default_draft`'s blocking calls with
  `await anyio.to_thread.run_sync(draft_with_cloud, prompt)` (and the Ollama
  branch) so the event loop stays free. `anyio` is already available via the
  FastAPI stack — verify it imports in the pinned env; if not, use
  `asyncio.to_thread` (stdlib, zero dependency).
- `localEngine.ts` `scanAndRedactValue` (L62–96): add
  - `["GUARD:BEARER_SECRET", /Bearer\s+[A-Za-z0-9._-]{24,}/gi]` → `[REDACTED:SECRET]`
  - `["GUARD:PII_SSN", /\b\d{3}-\d{2}-\d{4}\b/g]` → `[REDACTED:PII]`
  - `["GUARD:PII_AADHAAR_SPACED", /\b\d{4}\s+\d{4}\s+\d{4}\b/g]` → `[REDACTED:PII]`
  - matches `guards.py` L14/L18–19 exactly.
- Lock safety: add a small exclusive lockfile helper in `localEngine.ts`
  (e.g., `withStoreLock(storePath, fn)` using `openSync(lockPath, "wx")`,
  short spin-backoff ~50 ms, stale-lock recovery after >10 s — unlink and
  retry) and wrap `startRun`, `recordEvidence`, `commitStep`, `recordOutcome`
  load→mutate→save bodies with it.

### 3.5 Live measured LLM benchmark & doc sync

- Check `available_providers()` (via `app.ai.providers`) using the existing
  `trustchain-ai/.env`; never print or modify keys.
- If a cloud key or local Ollama daemon responds:
  1. `cd trustchain-ai`
  2. `uv run python scripts/seed.py`
  3. `uv run uvicorn app.main:app --port 8129` in one shell
  4. `uv run python scripts/bench_scenarios.py` (writes `data/benchmark.json`)
  5. `uv run python scripts/eval_rag.py` (writes `data/rag_eval.json`)
  6. Update `docs/benchmark.md` with script outputs only (p50/p95, tokens, RSS,
     RAG metrics). Never estimate.
- If no provider is configured: do NOT fabricate numbers; leave benchmark
  numbers unchanged, add a line in `docs/benchmark.md` "measured without a live
  provider on 3 Dec 2026", and keep moving.
- Fix `current-update.md`: remove the `COMPLETE` vs `IN PROGRESS` contradiction
  in the summary; reflect the REAL test counts after the M1 runs.

## 4. Acceptance criteria (each checkable by a command)

1. `cd trustchain-ai && uv run pytest tests/test_milestone1_hardening.py -v`
   passes. The new test file MUST contain at least:
   - spoofed `Host: localhost` header from a non-loopback client host → `401`;
   - `approve_run` scoped to `git_push` unblocks `git_push` ONCE
     (`allowed == True` on first evaluate, `allowed == False` on a second
     evaluate after the first commit consumed the lease);
   - `force_push` / `run_destructive_shell` remain blocked even while a
     `git_push` lease is active (unless the destructive token was explicitly
     issued);
   - `record_run_outcome` after an approval buckets under the domain action and
     NEVER under `"human_approve"`;
   - once-per-path MCP init: call `_ensure_db()` twice with the same DB path
     and assert `ensure_dev_hmac_key` side effects / pack registration happen
     once (use a counter or monkeypatch);
   - `/mcp` HTTP mount returns `401` on a non-loopback client host when token
     is set.
2. `cd trustchain-ai && uv run pytest -v` passes with 0 failures (existing 107+
   plus new tests). No existing test weakened.
3. `cd packages/sdk-ts && npm test` passes (`7+` existing + new redaction
   parity + lock-safety tests).
4. `cd trustchain-ai && uv run python -m compileall -q app scripts tests` exits 0.
5. `cd trustchain-ai && uv run python scripts/validate_seed.py` exits 0.
6. `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` completes; the new
   files appear in `graphify-out/GRAPH_REPORT.md`.
7. `git status` shows no `data/*.db*`, `.env`, `.cache/`, or real keys staged.
8. Commit `fix(security,learning): scope approval leases and harden auth`
   (one commit covering M1 code + its tests; doc/benchmark sync in a separate
   `docs` commit per AGENTS.md §6) and push to `origin/main`.

## 5. Test command (full gate)

```
cd trustchain-ai && uv run pytest -v
cd packages/sdk-ts && npm test
cd trustchain-ai && uv run python -m compileall -q app scripts tests
cd trustchain-ai && uv run python scripts/validate_seed.py
```

## 6. Constraints

- No new runtime dependencies (stdlib `asyncio.to_thread` counts as allowed).
- Do not change `update_source_stats` semantics; filter at the caller.
- Do not weaken `tests/test_trace_learning.py` monotonic assertions.
- Keep `commit_agent_step`'s 4-attempt retry + `begin_immediate` pattern.
- Never print/commit `TRUSTCHAIN_HMAC_KEY` or cloud keys.
- Keep `AGENTS.md` §6 commit protocol (one commit = one coherent change; push
  after each commit).

## 7. Out of scope

- V1→V2 DomainPack engine rewrite; viewer.html split into Vite bundles;
  cross-step AST taint; OTel GenAI bridge; Kuzu outbox refactor; optional
  dependency group splitting (all documented as future roadmap).
- `caution_delta` decay (leave monotonic).
- Any change to `requirements/05-rbi-guidelines.json`.

## 8. Gotchas / traps

- If `request.client.host` is None (some proxies), treat as non-loopback →
  `401` when token set; when no token configured and client host is None,
  reject as non-loopback (fail closed).
- `Step` / `pad` `value` JSON may contain ISO strings with `+05:30`; always
  normalize via `datetime.fromisoformat` and compare in IST.
- The consumed-lease insert must use a fresh `uuid`-prefixed id and run inside
  the same `begin_immediate` transaction as the step insert — a leaked insert
  outside the transaction would leave the chain valid but the lease state
  inconsistent.
- `evaluate_step_action` is also called by the MCP proxy (M3); any signature
  change MUST default new params so existing callers are unaffected.
- Existing tests may call admin endpoints without a token; the `"testclient"`
  + `PYTEST_CURRENT_TEST` exemption is REQUIRED or the suite will red.
- `bench_scenarios.py` targets `http://127.0.0.1:8129` — start uvicorn on
  exactly `:8129`, not `:8000`.
