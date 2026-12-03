# Standout Hackathon Plan — Executable Specs (M1–M3)

Source: `C:\Users\kirti\.gemini\antigravity\brain\8ef0b2c1-780c-4d53-a336-c76ab55c5732\standout_hackathon_plan.md`
Converted: 3 Dec 2026 · Repo: trustchain-agent-context-pack (working dir).

## How to use this folder

Work exactly in this order, one milestone at a time. Each spec has its own
acceptance criteria that are command-checkable. Do not start the next
milestone until the previous one's acceptance criteria pass AND the commit is
pushed to `origin/main`.

| File | Milestone | Owner |
|---|---|---|
| `01-milestone-1-hardening.md` | Core hardening + live LLM benchmarks + doc sync | Security/learning |
| `02-milestone-2-policy-simulator.md` | Standout #1: counterfactual policy simulator | Evals + UI |
| `03-milestone-3-mcp-proxy.md` | Standout #2: trustchain-mcp proxy + live firewall demo | MCP + UI |

## Scope guardrail (from the source plan, verbatim intent)

Build only what maximizes **Technical (25%)**, **Innovation (20%)**,
**Impact (20%)**, and **Demo Impact (10%)** without destabilizing V1
(`C-0001`–`C-0009`) or delaying submission artifacts. Every design decision in
these specs is graded against that: security hardening and the two standout
features are in; V1 rewrites and packaging experiments are out.

## Verified baseline (what the agent confirmed on 3 Dec 2026)

Everything below was read from source, not assumed from the plan file.

| Plan claim | Verdict | Location |
|---|---|---|
| `approve_run` injects 3 blanket Tier-1 tokens | TRUE | `trustchain-ai/app/domain/agent_trace.py` L982–993 |
| `RunApproveRequest` has only decision/reviewer/notes | TRUE | `trustchain-ai/app/api/routes.py` L886–890 |
| `_check_admin_token` loopback check uses `Host` header | TRUE | `trustchain-ai/app/api/routes.py` L57–69 |
| `_mcp_asgi_mount` has no auth | TRUE | `trustchain-ai/app/main.py` L92–101 |
| MCP `_ensure_db` re-inits on every call | TRUE | `trustchain-ai/app/mcp/server.py` L74–91 |
| Provider `post_json` is synchronous (blocks event loop) | TRUE | `trustchain-ai/app/ai/providers.py` L51–72; `full_pipeline.py` L129–131 |
| `guards.py` already has bearer/SSN/Aadhaar patterns | TRUE | `trustchain-ai/app/domain/guards.py` L14, L18–19 |
| TS `localEngine.ts` is missing bearer/PII patterns + lockfile | TRUE | `packages/sdk-ts/src/engine/localEngine.ts` L62–96 |
| Pack eval helpers exist (`_load_eval_cases`, `_compute_ece`) | TRUE | `trustchain-ai/app/evals/pack_evals.py` L167, L196 |
| `evaluate_observations` has no `pack_override`/threshold override | TRUE | `trustchain-ai/app/domain/generic_eval.py` L402–539 |
| Viewer has `#view-analytics` (L635), `#view-runs` (L577), `#run-detail-body` (L619), approve btn (L1938/2030) | TRUE | `trustchain-ai/app/static/viewer.html` |
| `record_run_outcome` uses `steps[-1]` for action/bucket key | TRUE | `trustchain-ai/app/domain/agent_trace.py` L798–802 |
| Test fixtures: session-scoped `seeded_db` + `rag_index` | TRUE | `trustchain-ai/tests/conftest.py` |

NOT verified (must be measured at milestone start, never assumed):
- Baseline commit `f79757d` and "107 Python / 7 TS tests" counts. Run
  `uv run pytest -v` and `npm test` FIRST and record the real numbers in
  `current-update.md` before touching code.
- Whether any existing test asserts the `Host` header bypass or
  `human_approve` bucket action. Grep `tests/` for `approve` and `human_approve`
  before changing behavior; keep those behaviours or update the tests
  ONLY via the repo's normal test-change process (never weaken a test).

## Global constraints (apply to every milestone)

1. Read `current-update.md`, `graphify-out/GRAPH_REPORT.md`, and the relevant
   normative doc before each phase (AGENTS.md §1).
2. Load the `forge` skill and keep `.forge/plan.md` current; never silently
   drop a stage.
3. Write changes to disk; never answer with code in chat.
4. Never edit or weaken existing tests to make a phase pass.
5. Run `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` after every
   code/doc change; read the refreshed `GRAPH_REPORT.md`.
6. Commit at the end of every milestone + meaningful sub-step; conventional
   commits, imperative, no AI co-author footer; push to `origin/main` after
   each commit; never rewrite pushed history.
7. Never commit `data/*.db*`, `.cache/`, `.env`, real keys,
   `benchmark.json`/`rag_eval.json` outputs.
8. All data stays synthetic; never imply real bank/borrower data; say
   "compliance-by-design", never "guaranteed compliant"; say "the only one of
   the five surveyed that closes the loop", never "world's first".
9. Keep the 6 Dec 2026 deadline and noon-IST submission visible.
10. `TRUSTCHAIN_HMAC_KEY` comes from env/cwd `.env`/`.trustchain/hmac.key`;
    never print or commit a key.

## Global gotchas (anti-hallucination)

- Windows shell quoting for graphify:
  `& "$env:USERPROFILE\.local\bin\graphify.exe" update .`
- `uv run pytest` must run from `trustchain-ai/`; `npm test` must run from
  `packages/sdk-ts/`. Wrong cwd = false failures.
- Starlette TestClient sets `request.client.host == "testclient"`. Any new
  loopback logic MUST treat `"testclient"` as loopback when
  `PYTEST_CURRENT_TEST` is set, or every existing API test that touches admin
  routes will 401.
- `get_conn()` reads `DB_PATH` at call time; tests monkeypatch
  `app.db.DB_PATH`. New tests must follow the `conftest.py` patterns
  (`seeded_db` session fixture, `monkeypatch` on `app.db.DB_PATH`).
- `evaluate_observations` has keyword-only params after `*`; new params must
  be added AFTER the `*` and always passed by keyword.
- HMAC canonical bytes (trace.py `canonical()`) are exactly the stored
  `payload_json` text — never re-serialise for signing/verification.
- `begin_immediate` is the only sanctioned way to serialize chain appends;
  the `commit_agent_step` 4-attempt retry loop must stay intact.
- `memory` may be stale: after any schema or pack change, recreate the
  seeded DB with `uv run python scripts/seed.py` before running tests.

## Timeline (deadline: Sun 6 Dec noon IST)

| Window | Work |
|---|---|
| Thu 3 Dec (rest of day) | M1 (hardening) + M1 tests + commit/push |
| Fri 4 Dec morning | M2 (simulator) backend + tests |
| Fri 4 Dec afternoon/evening | M2 UI + live Chrome check + commit/push |
| Sat 5 Dec morning/afternoon | M3 (proxy) runtime + CLI + demo |
| Sat 5 Dec evening | M3 UI + live Chrome + freeze checklist + commit/push |
| Sat 5 Dec night | Freeze tag, fresh-clone dry run, docs sync |
| Sun 6 Dec morning | Submission artifacts (PPT/video) + submit by noon IST |

Cut order if behind (never cut security or the trace chain): M3 stretch
(Ed25519 receipts) → M3 UI live-poll polish → M2 UI polish → M3 proxy demo
script extras → M1 live LLM benchmark polish.
