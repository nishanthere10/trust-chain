# TrustChain AI — Documentation Index

**Last reviewed:** 2 Dec 2026.
**Read order for a new agent:** `../current-update.md` → `../graphify-out/GRAPH_REPORT.md` → `../requirements/00-index.md` → `../requirements/01-prd.md` → this folder.
**Operating rules:** `../AGENTS.md` and `../current-update.md` define the Forge, Graphify, and UI loops.

---

## 1. Source-of-truth hierarchy

1. **`../requirements/01-prd.md`** — the PRD. If anything here disagrees, the PRD wins.
2. **`../requirements/design.md`** — behaviour: D2 routing, D9 insurance mapping, D19 confidence, D20 retrieval. (`feats.md` is retired; acceptance lives in `verification.md`.)
3. **`techstack.md`** — stack, dependencies, model config, env, budgets.
4. **`schema.md`** — tables, DDL, hash-chain contract.
5. **`api-design.md`** — HTTP contract, enums, errors, endpoint map.
6. **`frontend-design.md`** — viewer adaptation of the visual system.
7. **`DESIGN.md`** — visual language (Clay analysis). **Not** a behaviour spec.

> **Naming gotcha:** `DESIGN.md` (uppercase) is the **visual** design system. `../requirements/design.md` (lowercase, **D2, D9, D19, D20 locked**) is **behaviour**. Do not treat them as the same file.

### 1.1 Operational docs (not normative)

| File | Role |
|---|---|
| `../current-update.md` | Live phase state, open decisions, evidence log, Forge/Graphify/UI protocol |
| `../AGENTS.md` | Agent operating rules; read before every phase |
| `../graphify-out/GRAPH_REPORT.md` | Current code/doc graph summary; refresh with `graphify update .` |
| `../requirements/` | Numbered context pack: PRD, build prompt, research, RBI corpus, submission rules |

These files describe **how work is done**, not **what the product must do**. The PRD and the numbered docs above remain normative.

---

## 2. Files in this folder

| File | Status | Normative for |
|---|---|---|
| `techstack.md` | final (Phase A locked) | runtime, deps, AI config, env, performance, reproducibility |
| `schema.md` | final | 6-table SQLite schema, hash chain, seed counts |
| `api-design.md` | final | 8 routes, request/response, enums, errors, gaps |
| `frontend-design.md` | final | viewer tokens, timeline, states, accessibility |
| `DESIGN.md` | reference | visual language only; not a behaviour spec |
| `rubric-coverage.md` | audit | rubric mapping, feature matrix, AI checklist, risk register |
| `benchmark.md` | template | measured runtime and RAG metrics; blank until measured |
| `submission-checklist.md` | final | 11 form fields, PPT/video format, pre-submit tests, blockers |
| `trustchain-ai-updated-tech-stack.md` | V2 reference | post-hackathon migration target |
| `README.md` | this file | index and hierarchy |

---

## 3. The one-paragraph architecture

Deterministic-first: evidence graph → 4 conflict checks → confidence (rule prior + Beta-Binomial) → RBI policy mask → RAG (bm25s + FastEmbed + RRF) + Ollama draft behind a citation gate → HMAC-SHA256 trace with a `__head__` anchor. The LLM writes text only; it never decides, blocks, approves, or scores. SQLite is the only store; the viewer is one static HTML file. FlashRank, policy reranker, LangGraph, PostgreSQL, Qdrant, Next.js, Langfuse are **V2 (post-hackathon)**.

---

## 4. Decisions and locked defaults

| ID | Decision | Default in the docs |
|---|---|---|
| G5 / D2 | Soft conflict routing | **Locked:** hard = `BALANCE_MISMATCH`, `DISTRESS_OVERRIDE`, or `CONFLICTING` at the same tier within Tier 1–2 (1/1 or 2/2); soft = all else; any conflict blocks `act`; soft caps at `verify_and_nudge` |
| G8 / D10 | Calibration endpoint | Add `GET /api/v1/calibration` as route 8 (empty until outcomes) |
| G1 / D11 | Case discovery | Viewer hardcodes the 3 demo IDs; no list route |
| D9 | Insurance domain | **Locked** in `../requirements/design.md §0`: source-role mapping, mask no-op, seed C-0004 |
| T9 | Clay design usage | Tokens only; no brand/assets/mascots |
| G11 / D15 | Predicted label | `pay_within_48h` for automated contact; `no_prediction` for human review |
| G12 / D16 | Conflict penalties | 18 / 0 / 5 / 20 / 25 by flag (proposed) |
| G13 / D17 | TTLs + weekly cap | 24 h / 30 d / 7 d; cap 3 per 7 days (proposed) |
| G14 / D18 | Balance-delta operator | Minor only when both below; mismatch when either at/above |
| G15 / D19 | Confidence components | **Locked** in `../requirements/design.md` §3: Completeness, Agreement, Freshness, 0.85-vs-0.15 |
| G16 / D20 | Retrieval stack | **Phase A locked:** `bm25s` + FastEmbed + RRF (k=60) top-5; **V2 adds** FlashRank + policy reranker after benchmark; RAGAS dev-only |
| — | Demo shell | `demo.sh` via Git Bash or WSL |

---

## 5. What is not here yet

Measured numbers in `benchmark.md`; `ppt-outline.md`; `video-script.md`; `verification.md`; `threat-model.md`; `qa.md`; `provenance.md`. See `rubric-coverage.md` §8 for the owner of each. The submission form itself is covered by `submission-checklist.md`.

---

## 6. Before any code

0. Read `../current-update.md` and `../graphify-out/GRAPH_REPORT.md`; confirm the graph includes the current docs and a new/renamed/deleted file would trigger a rebuild.
1. Read `../requirements/01-prd.md` §6 (12 features), §7 (architecture), §14 (timeline).
2. Read `rubric-coverage.md` §2 and §6.
3. All decisions are locked (D2, D9–D11, D15–D24); see `../current-update.md` §6. No sign-off remains before the skeleton.
4. Only then start the skeleton (`app/main.py`, `schema.sql`, `seed.py`), running the Forge flow in `../AGENTS.md`.