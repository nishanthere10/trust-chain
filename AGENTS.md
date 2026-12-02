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
