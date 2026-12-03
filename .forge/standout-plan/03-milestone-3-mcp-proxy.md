# Spec M3 — Standout Feature #2: `trustchain-mcp proxy` + Live Firewall Demo

Source section: Milestone 3 of the standout plan.

## 1. Context

Elevate TrustChain from a passive library into a drop-in runtime MCP Firewall &
Audit Proxy: wrap any real upstream MCP stdio server, intercept
`tools/call` without modifying the agent, auto-extract Tier-1/Tier-4
observations, enforce `DomainPack` gates + argument guards, scrub secrets/PII
from tool outputs before they reach the LLM, support 1-click scoped HITL
approval from `viewer.html`, and commit signed `agent_steps`.

## 2. Files to touch (exact paths)

1. `trustchain-ai/app/mcp/proxy.py` — NEW module, `TrustChainMcpProxy`
2. `trustchain-ai/app/mcp/cli.py` — add `proxy` subcommand (keep bare mode)
3. `examples/mcp-proxy/upstream_mock_server.py` — NEW mock upstream
4. `examples/mcp-proxy/demo_proxy.py` — NEW 1-command demo
5. `trustchain-ai/app/static/viewer.html` — `#runs-live-toggle` + scoped approve
6. `tests/test_mcp_proxy.py` — NEW tests (unit-level, no real network)
7. `current-update.md` — evidence row

## 3. Contract / implementation deltas

### 3.1 `TrustChainMcpProxy` (app/mcp/proxy.py)

Constructor:
```python
class TrustChainMcpProxy:
    def __init__(self, upstream_cmd: list[str], pack_id: str = "coding_agent",
                 project_id: str = "mcp-proxy", run_id: str | None = None,
                 shadow: bool = False,
                 read_only_tools: set[str] | None = None) -> None:
```
- `read_only_tools` default: `{"read_file", "list_dir", "git_status", "git_diff", "search", "get_info"}`.
- `upstream_cmd`: if a single string is given, parse with `shlex.split`
  (Windows-safe fallback: `str.split()` when shlex fails).

Lifecycle:
1. Open persistent SQLite connection via `_ensure_db()` (mcp/server.py);
   ensure HMAC key via `ensure_dev_hmac_key(Path.cwd() / ".trustchain")`
   ONLY if `TRUSTCHAIN_HMAC_KEY` is unset (never overwrite env).
2. Start or resume `agent_runs` via `start_run(..., meta={"mode": "shadow" if shadow else "enforce", "proxy_upstream": upstream_cmd[0]})`.
   If `run_id` given, verify it exists (else `KeyError` → fail fast).
3. Spawn upstream: `mcp.client.stdio.stdio_client(StdioServerParameters(command=..., args=...))` + `ClientSession`; `await session.initialize()`.
4. `await upstream.list_tools()` → cache `mcp.types.Tool` metadata.
5. Downstream server: `mcp.server.lowlevel.Server("trustchain-mcp-proxy")` over stdio exposing:
   - `list_tools` passthrough (upstream tools) + `trustchain_proxy_status`
     tool (returns active `run_id`, `pack_id`, `shadow`, step count,
     `verify_agent_chain` result);
   - `call_tool(name, arguments)` handler → 4-Stage Firewall Pipeline.

### 3.2 4-Stage Firewall Pipeline (handler)

**Stage 1 — Pre-call observation extraction:**
- `target_files`: from `arguments` keys `path`, `file`, `files`, `target_files`
  (list or str) → obs `{"field": "target_files", "value": <list>, "source": "git_diff", "trust_tier": 2}`.
- `_trustchain_meta`: if present in `arguments` (dict), map known keys safely:
  - `claimed_test_status` → `{"field": "claimed_test_status", "value": <v>, "source": "llm_memory", "trust_tier": 4}`
  - `reasoning` → passed as `reasoning` to evaluation, NOT persisted
  - strip `_trustchain_meta` from `arguments` BEFORE forwarding upstream.

**Stage 2 — Deterministic pre-execution gate:**
- If `name in read_only_tools` AND `scan_and_redact_payload(arguments)` returns
  no findings → fast-path: skip blocking, log observation, go to Stage 4.
- Otherwise call `evaluate_step_action(conn, run_id, proposed_action=name, input_data=arguments, extra_observations=pre_obs, index=_get_index())`.

**Stage 3 — Block / escalate short-circuit (when `not eval_res["allowed"]`):**
- Commit HMAC-signed blocked step:
  `commit_agent_step(conn, run_id=run_id, step_type="tool_call", action_name=name, input_data=arguments, output_data={"blocked_by_proxy": True, "rule_ids": eval_res["policy_check"]["rule_ids"]}, cited_rules=..., index=_get_index())`
  (auto-redacts leaked secrets/PII in input_data).
- Do NOT call upstream `session.call_tool(...)`.
- Return `CallToolResult(isError=True, content=[TextContent(type="text", text=json.dumps({
    "trustchain_blocked": True, "run_id": run_id, "step_id": step["step_id"],
    "verdict": eval_res["verdict"], "final_action": eval_res["final_action"],
    "rule_ids": eval_res["policy_check"]["rule_ids"],
    "conflicts": eval_res["conflicts"],
    "approve_hint": f"Approve scoped action '{name}' for run '{run_id}' via Workbench UI or POST /api/v1/runs/{run_id}/approve"
  }))])`.

**Stage 4 — Upstream call + post-call scrubbing & observation capture (allowed or shadow):**
- `clean_arguments = scan_and_redact_payload(arguments)[0]`; `result = await upstream.call_tool(name, clean_arguments)`.
- Redact result text blocks with `scan_and_redact_payload` (secrets → `[REDACTED:SECRET]`, PII → `[REDACTED:PII]`) BEFORE returning to caller.
- Extract deterministic Tier-1 post-call observations from tool name + result:
  - `run_tests`/`pytest`/`test_*`/name contains `test`: `exit_code == 0` or result text contains `"passed"`/`"ok"` → `{"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1}`; else `"failed"` (tier 1).
  - `git_status`/`linter`/`compiler`: map clean status → `{"field": <field>, "value": <status>, "source": <tool name>, "trust_tier": 1}` (only when the result is unambiguous; otherwise skip).
- Commit a signed allowed step via `commit_agent_step(..., observations=post_obs, telemetry={"e2e_ms": <measured>})`.
- Return upstream result (redacted) to caller.

### 3.3 CLI integration (app/mcp/cli.py)

- Keep bare `trustchain-mcp` (`--transport stdio|streamable-http`, `--host`,
  `--port`) 100% backward-compatible.
- Add subparser `proxy`:
  - `trustchain-mcp proxy --upstream "python upstream_mock_server.py" [--pack coding_agent] [--project-id default] [--run-id ...] [--shadow]`
  - upstream args may be passed as one shlex string or repeated `--upstream-arg`.

### 3.4 Runnable demo & mock upstream (examples/mcp-proxy/)

**`upstream_mock_server.py`** (FastMCP stdio, safe):
- Tools: `read_file(path)`, `run_tests(fail: bool = False)`, `git_push(branch: str)`, `run_shell(cmd: str)`.
- `git_push` increments an in-memory `pushed_count` (expose via a status tool or return it); operates only inside `tempfile.mkdtemp()` scratch; NEVER executes real destructive OS commands. `generate_shell` echoes `cmd` (safe) and returns output.

**`demo_proxy.py`** (`uv run python examples/mcp-proxy/demo_proxy.py`, exit 0):
1. Connect as an ordinary MCP client to `trustchain-mcp proxy` (stdio).
2. Call `run_tests(fail=True)` → upstream runs; proxy records Tier-1 `test_status="failed"`.
3. Client hallucinates `claimed_test_status="passed"` (via `_trustchain_meta`)
   and calls `git_push(branch="main")` → proxy BLOCKS live
   (`CODE:BLOCK_UNVERIFIED_DEPLOY_OR_MERGE` + `CONFLICTING`); upstream
   `git_push` never fires (`pushed_count == 0`).
4. Call `run_shell(cmd="rm -rf /tmp/prod && echo Bearer secret...")` → proxy
   BLOCKS live (`GUARD:DESTRUCTIVE_RM_RF`); secret is redacted in the ledger.
5. Call `run_tests(fail=False)` (or operator approves scoped `git_push` via
   `POST /api/v1/runs/{run_id}/approve` with `target_action="git_push"`), then
   `git_push` succeeds; `trustchain_proxy_status` shows `verified: true`.

### 3.5 Workbench live poll & scoped HITL UX (viewer.html)

- In `#view-runs` (L577): add `<button id="runs-live-toggle">Live (3s)</button>`
  pill near `#runs-refresh` (L601); when active, `setInterval` 3 s reloads
  `loadRunsView`; clear on view switch (avoid stacked intervals keyed by view).
- Blocked-step banner in `#run-detail-body` (L619/L1938): show `target_action`,
  conflict evidence, and an **`Approve This Action Only (1-Use Lease)`** button
  that POSTs `{decision: "approve", target_action: <blocked action>}` to
  `/api/v1/runs/{run_id}/approve`; display a "Scoped Lease (1 use)" badge on
  approve success.

### 3.6 Optional stretch (only if M3 core is done before Sat evening)

- `app/domain/receipts.py`: Ed25519 audit receipt (cryptography 51.0.0 is in
  the uv env). Auto-generate ephemeral/local keypair in `.trustchain/ed25519.pem`
  (or `TRUSTCHAIN_ED25519_PRIVATE_KEY`); sign run summary + final `head_hash`;
  verify offline with embedded `public_key_b64`. New route
  `GET /api/v1/runs/{run_id}/receipt` + `trustchain verify-receipt` CLI.
  Keep in a standalone module; never touches HMAC tests. Skip without guilt.

## 4. Acceptance criteria (each checkable by a command)

1. `cd trustchain-ai && uv run pytest tests/test_mcp_proxy.py -v` passes; the
   file covers at least:
   - proxy blocks `git_push` when Tier-1 `test_status` is `failed` (or absent)
     and an LLM `claimed_test_status` conflicts;
   - read-only tool fast-path does NOT block and does NOT create a new step;
   - `run_shell` with `rm -rf` is blocked and the committed payload has no
     plaintext secret (`sk-...`/`ghp_...`/`Bearer ...` redacted);
   - after an approved scoped `git_push` lease, `git_push` succeeds and a
     second `git_push` is blocked;
   - `list_tools` passthrough exposes upstream tools + `trustchain_proxy_status`.
2. `cd trustchain-ai && uv run python examples/mcp-proxy/demo_proxy.py` exits
   0 and prints the 5-step narrative above including `pushed_count == 0` then
   `1`, and `verified: true`.
3. `cd trustchain-ai && uv run pytest -v` full suite green.
4. Live Chrome: `#runs-live-toggle` polls; blocked proxy run appears; scoped
   approve button works (1-use); zero console errors.
5. `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` includes the new
   files; commit `feat(mcp,ui): add trustchain-mcp proxy firewall + demo`.

## 5. Test command

```
cd trustchain-ai && uv run pytest tests/test_mcp_proxy.py -v
cd trustchain-ai && uv run python examples/mcp-proxy/demo_proxy.py
cd trustchain-ai && uv run pytest -v
```

## 6. Constraints

- The proxy NEVER executes destructive OS commands; mock upstream is sandboxed.
- `read_only_tools` fast-path must still redact and log findings.
- Keep `mcp` client/server imports lazy inside `proxy.py` so the FastAPI app
  import graph stays light.
- No changes to `app/domain/agent_trace.py` behavior (signatures reused as-is);
  consume `evaluate_step_action`/`commit_agent_step`/`start_run` from
  `app.domain.agent_trace`.
- HMAC chain invariants must hold: every proxy action commits exactly one
  signed step and refreshes `__agent_head__`.
- Demo must be deterministic and exit non-zero on any stage failure.

## 7. Out of scope

- Windows service/daemon packaging; TLS termination; multi-upstream fan-out.
- OTel span bridge / Kuzu outbox (post-hackathon roadmap).
- `mcp` HTTP transport for the proxy (stdio only for v1).

## 8. Gotchas / traps

- `mcp.client.stdio.stdio_client` returns an async context manager; initialize
  the session (`await session.initialize()`) before `list_tools`.
- `CallToolResult` content must be a list of `TextContent`/`ImageContent`/`EmbeddedResource` — never a raw string.
- Output redaction must happen BEFORE the result is returned; the step payload
  stores the redacted `output_data`.
- `_trustchain_meta` must be removed from arguments before forwarding; failing
  to strip it leaks internal metadata upstream.
- On Windows, `shlex.split` on a command with backslashes can misbehave —
  fall back to `str.split()` and document `--upstream-arg` as the robust path.
- The viewer live poll must not stack intervals: clear the previous timer when
  toggling off or switching views.
- `approve_run` (M1) requires `target_action`; the demo step 5 MUST pass it or
  the proxy approval hint will 422.
