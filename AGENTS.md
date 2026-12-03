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

## 3. Graphify (owner opt-in)

Do not run Graphify after each code or document change. Refresh it only when the owner explicitly asks. When asked, use the Windows binary below and read the refreshed report:

```powershell
& "$env:USERPROFILE\.local\bin\graphify.exe" update .
```

Never hand-edit `graphify-out/`. A stale report is not a blocker unless the owner requested a refresh for the current task.

## 4. UI loop

Load `ui-ux-architect`, `frontend-ui-engineering`, `web-design-guidelines`, and `impeccable` for UI work. Loop until every check in `current-update.md §5` passes against the real `viewer.html`. Do not close a UI phase with a failing check.

## 5. Non-negotiables

- `requirements/05-rbi-guidelines.json` is the only rule corpus. Never invent a rule ID.
- All demo, fixture, and example data is synthetic; never use or imply real bank/borrower data. Generic SDK traces may contain developer application metadata, so default to metadata-only, redact known secrets before persistence, and require explicit opt-in for content capture.
- Never commit a real secret. `TRUSTCHAIN_HMAC_KEY` comes from the environment.
- The LLM writes text only; it never decides, blocks, approves, or scores.
- Every demo number must be measured, never modelled.
- Say “compliance-by-design”, never “guaranteed compliant”.
- Say “the only one of the five surveyed that closes the loop”, never “world’s first”.
- Keep the 6 Dec 2026 deadline and the noon-IST submission target visible.

## 6. Git protocol (owner opt-in)

Do not commit or push unless the owner explicitly asks. When asked, use Conventional Commits: `<type>(<scope>): <subject>` — imperative mood, lowercase, ≤50 chars, no trailing period, no AI co-author footers. Keep one coherent change per commit and never push unless explicitly requested. Never commit `data/*.db*`, `.cache/`, `.env`, real keys, `benchmark.json`/`rag_eval.json` outputs; `uv.lock` is committed when a commit is requested. Never rewrite pushed history after submission artifacts reference SHAs.
