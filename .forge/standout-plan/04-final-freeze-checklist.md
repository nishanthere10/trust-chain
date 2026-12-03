# Spec M-FIN — Verification & Final Freeze Checklist (post-M3)

Source section: "Verification & Final Freeze Checklist" of the standout plan.

## 1. Context

After M1–M3 land, run this in order before the freeze tag. Every gate must be
verified with a command; nothing is "expected to work".

## 2. Gate 1 — Automated suites

```
cd trustchain-ai && uv run python -m compileall -q app scripts tests
cd trustchain-ai && uv run python scripts/validate_seed.py
cd trustchain-ai && uv run pytest -v
cd packages/sdk-ts && npm test
```

- Exit 0 on all.
- Record exact counts in `current-update.md` §8 (baseline was 107 Python / 7
  TS per the plan — record what actually passes now, including M1–M3 tests).

## 3. Gate 2 — Live end-to-end verification

1. MCP proxy demo:
   `cd trustchain-ai && uv run python examples/mcp-proxy/demo_proxy.py` → exit 0.
2. FastAPI live:
   - `cd trustchain-ai && uv run uvicorn app.main:app --port 8080`
   - headless Chrome against `http://127.0.0.1:8080/?view=analytics`:
     Policy Simulator preset + diff table render; zero console errors.
   - `?view=runs`: live poll shows blocked proxy run; 1-click Scoped Lease
     approval works; no 4xx/5xx on valid flows.
3. Fresh-clone dry run in a temp directory:
   `git clone <repo> /tmp/fresh && cd /tmp/fresh/trustchain-ai && uv sync && uv run python scripts/seed.py && bash demo.sh && uv run pytest -q`.

## 4. Gate 3 — Graph & repo submission hygiene (AGENTS.md §3 & §6)

1. `& "$env:USERPROFILE\.local\bin\graphify.exe" update .` → read `graphify-out/GRAPH_REPORT.md`; confirm new code files appear and corpus counts are current.
2. `git status` clean except intended docs; no `data/*.db*`, `.env`, `.cache/`, `.pem`, `.key`, real secrets.
3. `git log --all -p` secret scan (per Phase 0.8 evidence): key/token/private-key patterns and `.env`/`.pem`/`.key`/`id_rsa` names → zero matches.
4. Push to `origin/main`; never `--force` / `--amend` on pushed commits.

## 5. Gate 4 — Submission artifacts (Sun 6 Dec noon IST)

- `docs/benchmark.md` — only measured numbers (script outputs), no blanks where
  a measurement exists, no modelled numbers.
- `docs/ppt-outline.md` — 12 slides, 3 min; includes the two standout demos
  (simulator + proxy firewall) with measured numbers.
- `docs/video-script.md` — 3:00 script, 3 beats + proof, order per PRD §9.
- `current-update.md` — status reflects real test counts, live Chrome E2E
  evidence (`f79757d` baseline + new commits), and removes the COMPLETE/IN
  PROGRESS contradiction.
- Submission checklist (`docs/submission-checklist.md`) re-run item by item.

## 6. Constraints

- No new features after M3 except the M-FIN fixes; bug fixes only from freeze.
- Every claim in the PPT/video must be measured or sourced from a test run.
- The repo flips public only after the freeze tag (D24), followed by a
  logged-out clone proof.

## 7. Out of scope

- Post-hackathon roadmap items (V1→V2 rewrite, Vite split, OTel bridge,
  outbox refactor, dependency groups) — they belong in PPT Section 05 only.

## 8. Gotchas / traps

- `bench_scenarios.py` targets `:8129`; run uvicorn on that exact port.
- Never run `pytest` from the repo root — `uv run` in `trustchain-ai/`.
- `npm test` requires `packages/sdk-ts/` as cwd.
- If a graphify rebuild is triggered by new files, wait for it to finish
  before reading `GRAPH_REPORT.md`; a stale report is a blocker.
