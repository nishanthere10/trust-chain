# TrustChain AI — Agent Operating Rules

These rules apply to every agent working in this repository.

## 1. Read before every phase

1. `current-update.md` — the live phase state, open decisions, evidence log.
2. `graphify-out/GRAPH_REPORT.md` — the current code/doc graph.
3. `requirements/01-prd.md` — authoritative requirements.
4. `docs/README.md` — source-of-truth hierarchy and doc index.

If `current-update.md` and a normative doc disagree, the normative doc wins; fix `current-update.md` in the same change.

## 2. Run Forge end to end

Load the `forge` skill for every phase. Use this flow unless the task is genuinely tiny:

`plan → build → test → check → verify → review → polish`

- Write the phase checklist to `.forge/plan.md`.
- Do not silently drop a stage. Keep it in the plan and write the reason.
- Write changes to disk; never answer with code in chat.
- Each phase ends with tests, a real-artifact verification, a code review, and an updated `current-update.md`.
- Never edit or weaken tests to make a phase pass.

## 3. Keep Graphify current

After every code or document change:

```bash
graphify update .
```

On this Windows machine, the `graphify` on `PATH` is an older package; use:

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```

Then read the refreshed `graphify-out/GRAPH_REPORT.md`. A stale report is a blocker. Never hand-edit `graphify-out/`.

## 4. UI loop

Load `ui-ux-architect`, `frontend-ui-engineering`, `web-design-guidelines`, and `impeccable` for UI work. Loop until every check in `current-update.md §5` passes against the real `viewer.html`. Do not close a UI phase with a failing check.

## 5. Non-negotiables

- `requirements/05-rbi-guidelines.json` is the only rule corpus. Never invent a rule ID.
- All data is synthetic. Never use or imply real bank/borrower data.
- Never commit a real secret. `TRUSTCHAIN_HMAC_KEY` comes from the environment.
- The LLM writes text only; it never decides, blocks, approves, or scores.
- Every demo number must be measured, never modelled.
- Say “compliance-by-design”, never “guaranteed compliant”.
- Say “the only one of the five surveyed that closes the loop”, never “world’s first”.
- Keep the 6 Dec 2026 deadline and the noon-IST submission target visible.

## 6. Git protocol (mandatory)

Remote: `origin` → `https://github.com/nishanthere10/trust-chain.git`, branch `main`.

- Commit **at the end of every phase**, and after any meaningful sub-step (schema change, module complete, tests green, docs milestone). Do not let work pile up uncommitted.
- Conventional Commits: `<type>(<scope>): <subject>` — imperative mood, lowercase, ≤50 chars, no trailing period, **no AI co-author footers**.
- Types: `feat`, `fix`, `refactor`, `perf`, `docs`, `style`, `test`, `build`, `ci`, `chore`, `revert`.
- Subject says *what*; body (hard-wrapped at 72 chars) says *why*. Skip the body when the subject is enough.
- One commit = one coherent change. Never mix a phase's code with its doc updates in unrelated commits.
- Push after every commit: `git push` (main tracks `origin/main`). A phase is not done until its commit is on the remote.
- Never commit: `data/*.db*`, `.cache/`, `.env`, real keys, `benchmark.json`/`rag_eval.json` outputs. `uv.lock` **is** committed.
- Never rewrite pushed history (`--force`, `--amend` on pushed commits) once submission artefacts reference SHAs.
- Keep `current-update.md §8` evidence row in the same commit as the phase it evidences.
