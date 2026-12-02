# TrustChain AI — Agent Context Pack (read in this order)

Give your coding agent the repository root; this context pack lives in `requirements/`. Read the files in numbered order.

## Start here — every phase

Before any implementation phase, read:

1. **`../current-update.md`** — the live phase state, open decisions, evidence log, and the Forge/Graphify/UI protocol. Operational, not normative.
2. **`../graphify-out/GRAPH_REPORT.md`** — the current code/doc graph. Refresh it with `graphify update .` after changes.
3. **`../AGENTS.md`** — the agent operating rules that enforce the two files above.

Then read the normative files below. If `current-update.md` and a normative file disagree, the normative file wins.

## Priority — if two files disagree, the earlier one wins

1. **`01-prd.md`** — the PRD. The authority. Every decision, feature, formula, rule ID, and deadline. If anything else contradicts it, the PRD wins.
2. **`02-agent-prompt.md`** — the executable instructions for the agent (what to build, in what order, day by day).
3. **`03-fresh-slate-approach.md`** — the deep dive behind the PRD (why each call was made).
4. **`04-deep-research.md`** — the original deep research. Reference only. It is the source of the architecture, BUT it contains three things the PRD overrules — do not follow them:
   - It cites `454Y(1)` for the 9 PM call block. Wrong. The rule is **`454Y(4)`**.
   - It assumes a LightGBM scorer. Wrong for this build. The scorer is **rule-based** (training on synthetic data would be fake ML).
   - It assumes llama.cpp + GBNF + HMAC. The LLM is **Ollama JSON mode first** (llama.cpp is only a fallback); the chain is HMAC-SHA256 as the research says.
5. **`05-rbi-guidelines.json`** — the ONLY rule corpus. 26 verified RBI rules, verbatim. The RAG system reads this file and nothing else. Never invent a rule ID.
6. **`06-snh-exact-rules.md`** — submission format, PPT format, AI checklist, originality rule §08.
7. **`07-snh-problem-statements.md`** — the exact problem statement text (SNH-AI-05).

## What is NOT in this pack (do not add these)

- `trustchain-build-spec-2026-12-02.md` — SUPERSEDED. It tells the agent to clone RecoverIQ. RecoverIQ was dropped; the build is from a fresh slate.
- Any RecoverIQ file (its README, its current-update, product.md, strategy report) — the codebase is not the base. Do not read them for architecture.
- `snh-ai05-trustchain-deep-dive-2026-12-01.md`, `snh-trustchain-architecture-deep-dive-2026-12-01.md`, `snh-ai05-trustchain-research-context-2026-12-02.md` — earlier research rounds, superseded by the PRD.

## One-line instruction to give the agent with this folder

"Build TrustChain AI from a fresh slate exactly as specified in 01-prd.md, following 02-agent-prompt.md step by step. 04-deep-research.md is background only — where it conflicts with the PRD, the PRD wins. The only rule corpus is 05-rbi-guidelines.json."
