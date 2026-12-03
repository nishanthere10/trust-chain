# TrustChain AI — Documentation Index

**Last reviewed:** 2 Dec 2026.
**Read order for a new agent:** `../current-update.md` → `../graphify-out/GRAPH_REPORT.md` → `../requirements/00-index.md` → `../requirements/01-prd.md` → this folder.
**Operating rules:** `../AGENTS.md` and `../current-update.md` define the Forge, Graphify, and UI loops.

---

## 1. Source-of-truth hierarchy

1. **`../requirements/01-prd.md`** — product scope and acceptance; it wins on conflict.
2. **`../requirements/design.md`** — legacy decision-engine behavior: D2 routing, D9 mapping, D19 confidence, D20 retrieval.
3. **`adr/`** — approved cross-cutting decisions, including the generic trace contract; ADRs must not contradict the PRD.
4. **`techstack.md`** — stack, dependencies, model config, env, budgets.
5. **`schema.md`** — legacy and additive tables, DDL, hash-chain contracts.
6. **`api-design.md`** — legacy and generic HTTP contracts, errors, endpoint map.
7. **`frontend-design.md`** — viewer adaptation of the visual system.
8. **`DESIGN.md`** — visual language (Clay analysis). **Not** a behaviour spec.

> **Naming gotcha:** `DESIGN.md` (uppercase) is the **visual** design system. `../requirements/design.md` (lowercase, **D2, D9, D19, D20 locked**) is **behaviour**. Do not treat them as the same file.

### 1.1 Operational docs (not normative)

| File | Role |
|---|---|
| `../current-update.md` | Live phase state, open decisions, evidence log, Forge/Graphify/UI protocol |
| `../AGENTS.md` | Agent operating rules; read before every phase |
| `../graphify-out/GRAPH_REPORT.md` | Existing code/doc graph summary; refresh only when the owner asks |
| `../requirements/` | Numbered context pack: PRD, build prompt, research, RBI corpus, submission rules |

These files describe **how work is done**, not **what the product must do**. The PRD is authoritative; the behavior, ADR, and implementation docs provide scoped detail.

---

## 2. Files in this folder

| File | Status | Normative for |
|---|---|---|
| `techstack.md` | final for legacy engine; generic trace addendum active | runtime, deps, AI config, env, performance, reproducibility |
| `schema.md` | final for legacy contracts; generic trace schema added | SQLite tables, DDL, hash chains, seed counts |
| `api-design.md` | final legacy API plus generic trace routes | request/response, enums, errors, endpoint map |
| `adr/0001-domain-agnostic-debug-traces.md` | accepted | generic trace schema, API, privacy, auth, limits, integrity, retention |
| `trace-debugger-acceptance.md` | active | feature acceptance evidence and release status |
| `frontend-design.md` | final | viewer tokens, timeline, states, accessibility |
| `DESIGN.md` | reference | visual language only; not a behaviour spec |
| `rubric-coverage.md` | audit | rubric mapping, feature matrix, AI checklist, risk register |
| `benchmark.md` | template | measured runtime and RAG metrics; blank until measured |
| `submission-checklist.md` | final | 11 form fields, PPT/video format, pre-submit tests, blockers |
| `trustchain-ai-updated-tech-stack.md` | V2 reference | post-hackathon migration target |
| `README.md` | this file | index and hierarchy |

---

## 3. The one-paragraph architecture

Core product path: TypeScript/Python passive spans → local/self-hosted SQLite generic trace storage (`trustchain.debug.v1`) → paginated inspection and read-only playback → integrity verification. Metadata-only capture and secret redaction are defaults; there are no automatic provider calls. The existing deterministic loan-recovery decision pipeline remains a separate synthetic example with its own decision and agent-run HMAC chains; its routes, SDK gates, MCP, CLI, and viewer URLs are compatibility contracts. Optional narration is a later consented, separately derived text artifact.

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