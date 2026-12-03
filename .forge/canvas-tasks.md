# Live Canvas — Hyper-Focused Task Breakdown (from plan-canvas.md)

**Source plan:** `C:\Users\kirti\.opencode\plan\plan-canvas.md` (16 sections).
**Target:** `trustchain-ai/app/static/viewer.html` only (+ new `tests/test_viewer_canvas.py`, + docs).
**Deadline guard:** 6 Dec 2026 noon IST freeze checklist stays the critical path; canvas work is additive.

## Ground truth anchors (verified 3 Dec 2026)

| Anchor | Location | What it is |
|---|---|---|
| `#panel-graph` / `#tab-graph` | viewer.html ~706–713 | Provenance SVG tab — **the tab to upgrade in place** (plan §0/§3.1) |
| `renderGraphTab(trace)` | viewer.html ~1430 | writes the evidence bipartite SVG + evidence table into `#panel-graph`; bipartite **replaced** by the flow canvas; table may stay below |
| `loadExplainTab(traceId)` | viewer.html ~1259 | Causal DAG tab — **untouched** |
| `renderWorkbench(d, trace, caseInfo)` | viewer.html ~1194 | calls `renderGraphTab(trace)`; spans are `d.spans[]` |
| `renderRunSvg(dag)` | viewer.html ~2237 | runs graph renderer (dagre w/ layered fallback); `.dag-node` string |
| `selectRun(runId)` | viewer.html ~2296 | run detail; `steps[]`, `run`, `trace.integrity`; click handlers at ~2407–2416 |
| `ensureDagre()` | viewer.html ~944 | lazy dagre loader (keep) |
| `.dag-node` CSS | viewer.html ~529–531 | cursor, rect transition, focus-visible/selected stroke |
| `staggerIn`, `esc`, `$`, `$$`, `fetchJson`, `fmtDate` | existing helpers | reuse, do not duplicate |
| `tests/test_agent_runs.py` | tests/ | existing viewer assertions (44px, ETag) |
| `scripts/check_viewer_js.py` | scripts/ | `node --check` on inline JS (run after every task) |

## Build-order / commit map

| Commit | Tasks | Subject (conventional) |
|---|---|---|
| 1 | B0+B1+B2 | `feat(ui): add live flow canvas renderer with metric badges` |
| 2 | B3+B4 | `feat(ui): add node detail card and path-ignition motion` |
| 3 | B5+B6+B7 | `feat(ui): add fullscreen focus mode with pan/zoom` |
| 4 | B8 | `feat(ui): render agent-run flows on the live canvas` |
| 5 | B9+B10 | `feat(ui): finalize live canvas responsive + verification` + docs commit |

Order is fixed: each task's DoD gates the next.

---

## B0 — Baseline + red contract test (no behavior change)

**Plan ref:** §10 tests, §12.2
**Goal:** a failing test that pins the canvas contracts, plus a recorded baseline.

1. Record baseline: `cd trustchain-ai && uv run pytest -q` (expect 127 passed / 3 skipped); `uv run python scripts/check_viewer_js.py` rc 0; `uv run python scripts/e2e_live.py` 45/45.
2. Create `tests/test_viewer_canvas.py` (new file) with these **contract assertions on `viewer.html` source** (red now, green after B1–B7):
   - contains `renderFlowCanvas` and `data-node-id` and `routeEscape` and `flow-focus-btn`;
   - flow-pulse keyframe is inside the `@media (prefers-reduced-motion: reduce)` guard (string-level: `flowPulse` token does not appear in any unguarded rule);
   - focus-mode chrome includes a `SYNTHETIC` pill inside the canvas-focus markup;
   - node `aria-label` composition includes a status word (assert the label template contains a status token, not color-only).
3. Do NOT weaken existing tests. Run `pytest -q tests/test_viewer_canvas.py` → expect failures (red).
4. Commit nothing yet (B0 rides with commit 1).

**DoD:** new test file exists and is red; baseline recorded; `git status` clean except the new test file.

---

## B1 — Shared flow renderer + data builders (visual parity)

**Plan ref:** §5.1 state, §6.1/6.2 schemas, §10 JS inventory, §11 step 1
**Goal:** introduce `flowState`, `buildTraceFlow`, `buildRunFlow`, `renderFlowCanvas` and rewire both call sites to render **identically to today** (parity first; visual upgrade is B2+).

1. Add CSS scaffolding (near `.dag-node` block ~519): `.flow-canvas`, `.flow-pane`, `.flow-toolbar`, `.flow-legend`, `.flow-legend-chip`, `.flow-node`, `.flow-edge` — token-only, no hardcoded hex.
2. `buildTraceFlow(trace, spans)` → `{nodes, edges}`:
   - Nodes: 1:1 with the 9 spans (plan §6.1: `evidence_load → risk_scorer → conflict_checks → d19_confidence → policy_mask → hybrid_rag → llm_draft → citation_gate → hmac_sign`); each node carries `{id, kind, label, status, metrics:{duration_ms, e2e_ms, tokens_in, tokens_out}, summary, links:{evidence, rules, conflicts, hmac}, jump:{spanId}}`.
   - Status mapping: span.status (`ok|warn|blocked|skipped`) → node.status; skipped spans keep `skipped`, never `0`.
   - Edges: main chain sequential + influence edges (dashed): `evidence_load⇢hybrid_rag`, `conflict_checks⇢policy_mask`, `d19_confidence⇢llm_draft`, `policy_mask⇢citation_gate`.
   - `links.evidence` from `trace.evidence[]` (id, source, trust_tier, is_verified, field); `links.rules` from `trace.policy_check.rule_ids`; `links.conflicts` from `trace.conflicts[]` (flag, severity, tier_delta); `links.hmac` from `trace.integrity` (block id, verified).
3. `buildRunFlow(run, steps)` → `{nodes, edges}`:
   - Nodes = `steps[]`: `id = "step"+step_index`, kind = action_name slug, status from verdict (BLOCK/ESCALATE→blocked, VERIFY→warn, else ok), metrics from `step.telemetry` (e2e_ms, input_tokens+output_tokens), `links.rules` from `step.policy_check.rule_ids`, `links.conflicts` from `step.conflicts`, `links.hmac` from `step.integrity.hmac_sha256`, `jump:{spanId: step_id}`.
   - Edges sequential; if steps > 40, collapse the oldest into one node `…N earlier steps` (skip-ok, canned label, status from aggregate).
4. `renderFlowCanvas(container, flow, opts)`:
   - If `window.dagre` → dagre `rankdir:"LR"`, nodesep 22, ranksep 48, marginx/marginy 18 (reuse run-detail constants); else layered-columns fallback (reuse `kindCol` buckets approach).
   - Emits SVG with `.flow-node` groups carrying `data-node-id`, `tabindex="0"`, `role="button"`, `aria-label` composed as `"Step {i}: {label}. {Status}. {duration} milliseconds."` (status word included — satisfies the B0 aria-label contract).
   - Node geometry **kept identical to today for parity** (`204×52` runs / `142×42` trace-equivalent) — B2 changes it.
   - Returns `{svg, nodeMap}`; wires click + Enter/Space via a **shared handler** `onFlowNodePick(container, id)` (B3 fills it).
5. Rewire `renderGraphTab(trace)` to: build flow → `renderFlowCanvas($("#panel-graph")-appended svg holder, flow, {kind:"trace"})` → keep the evidence table below. Bipartite SVG removed (its data remains reachable via node cards, B3).
6. Rewire `selectRun`: render run canvas into a new `#run-flow-canvas` div above `#run-detail-body`'s waterfall (keep the step waterfall list below).
7. Parity check: headless screenshots of both views before/after — the **shape and layout of nodes must match today's render** (only markup internals differ). `node --check` rc 0.

**DoD:** `check_viewer_js.py` rc 0; parity screenshots match; `pytest -q tests/test_viewer_canvas.py` still red only on the B0 markers that B2+ adds (renderFlowCanvas marker now green).

---

## B2 — Node anatomy upgrade + legend chips

**Plan ref:** §3.2, §3.1 toolbar, §8, §7 touch/contrast
**Goal:** the premium node: 168×56, kind eyebrow, label, metric badge row (icon + ms + tokens), status strokes, hover/select/focus states.

1. Node box `168×56`, `rx=8`, `fill: var(--bg)`, stroke = status token (`--data-teal`/`--ochre`/`--coral`/`--muted`), `stroke-width:1.7` (selected/focus `2.8`).
2. Inside each `.flow-node` group:
   - eyebrow text: kind uppercase, 9px 700, `letter-spacing:.07em`, `fill: var(--muted)`; cap 14 chars.
   - label text: 11px 700 `--ink`, ellipsis 22 chars.
   - badge row: inline SVG status icon (16px: check-circle / alert-triangle / ban / minus-dash — **icon + text, never color alone**), duration `<span class="mono tnum">` 10px, token total 10px `--muted`; skipped → `skipped` text.
3. CSS: `.flow-node` transition stroke-width 140ms `--ease-out`; `@media (hover:hover) and (pointer:fine)` only for hover stroke bump to 2.2; `:focus-visible` ring reuses existing `--ring` halo.
4. Toolbar row in `#panel-graph` (above canvas): left legend chips (dot+icon+label ok/warn/blocked/skipped, `aria-hidden` icons + visible text); right `Focus mode` button `#flow-focus-btn` (inline expand icon + label, class `btn-secondary`). Zoom controls appear only in focus mode (B5).
5. Entrance: reuse `.stagger` — nodes `opacity`+`translateY(6px)`, stagger 24ms cap 12 children, edges fade +80ms. Runs once per render; **never** on conditional re-render or 3s poll.
6. Update `check_viewer_js.py` counts if the interactive-controls list changes (it counts bound `#flow-focus-btn` after B5; for B2 just ensure rc 0).
7. Verify: screenshots light+dark; contrast spot-checks per plan §7 (coral dark 3.6:1 boundary OK); `node --check` rc 0.

**DoD:** screenshot shows the new geometry + badges in both themes, 0 horizontal overflow at 1440; keyboard Tab reaches nodes; `pytest` still 127 passed / 3 skipped (canvas test red items now 3).

---

## B3 — Node detail card + selection state

**Plan ref:** §3.4, §5.1/5.3, §7, §12.4
**Goal:** click/Enter a node → popover (desktop) / bottom sheet (≤640px) card with exact measured metrics, evidence, rules, conflicts, HMAC; Esc/X closes and returns focus.

1. `flowState.selectedId`; `selectFlowNode(id)` / `clearFlowSelection()` toggle `.selected` class only (no innerHTML rebuild).
2. `openFlowCard(node, anchorEl)`:
   - Desktop (≥641px): absolute-positioned `#flow-card`, `max-width:340px`, `min-width:260px`, `--bg-panel`, `border:1px solid var(--border)`, `--r-md`, `--shadow-pop`; flip to opposite side when < 12px from viewport edge; clamp 12px.
   - Mobile (≤640px): bottom sheet, `width: calc(100% - 16px)`, `max-height:60vh` scroll, radius `var(--r-lg) var(--r-lg) 0 0`.
   - Markup: header (h3 `#flow-card-title` + status pill), metrics strip (Duration · E2E · Tokens in/out, mono tnum, hairline dividers `color-mix(currentColor 18%)`), summary, Evidence chips (tier `t1..t4`, source, freshness), Triggered rules chips (+ "Cited in draft" pill when `cited`), Conflicts (flag + severity + tier delta or "None detected"), Integrity (HMAC block id mono + verified ✓/✗), footer buttons `Jump to span ↓` + `Open Audit & JSON`, close X (40px, `aria-label="Close node details"`).
   - Focus: move focus into card on open; `role="dialog" aria-modal="false" aria-labelledby="flow-card-title"`; Esc / X / backdrop click → `closeFlowCard()` and restore focus to the node.
3. `jump to span` (trace): `scrollIntoView({behavior:"smooth"})` on `[data-span="…"]` row + 600ms ring fade (`box-shadow` class). For runs: scroll to the matching `#step-...` gantt row.
4. `Open Audit & JSON`: `switchTab("audit")` (trace) / expand that step's `<details>` (runs).
5. Live region: `#flow-status` (`.sr-only`, `role="status" aria-live="polite"`) announces `"Selected {label}, {status}, {duration} ms"`.
6. Card values must equal the API JSON **byte-for-byte** (CDP assertion, B10).

**DoD:** CDP on live server: open a node → every metric in the card equals `POST /api/v1/decisions/run` JSON; Esc/backdrop closes and restores focus; no console errors.

---

## B4 — Path ignition + flow pulse + reduced-motion

**Plan ref:** §4 (#4, #5, #11), §9
**Goal:** selecting a node lights its inbound causal path; the rest dims; pulse runs only on the selected path; reduced-motion preserves meaning without movement.

1. Ignition draw-in: each selected-path edge gets `stroke-dasharray = pathLength` and animates `stroke-dashoffset: pathLength → 0` (320ms, `cubic-bezier(.16,1,.3,1)`); use `getTotalLength()` once at render (cache on the shape).
2. Dim: non-selected edges → `opacity:.35` (160ms `--ease-out`); restore on `clearFlowSelection()`.
3. Flow pulse: `.flow-edge.ignited` runs `flowPulse` keyframe (dashoffset loop, 1.6s linear infinite, opacity ≤ .8). Enabled only while a node is selected AND tab visible; pause on `document.hidden` (extend the existing `visibilitychange` hook). Add/remove `will-change: stroke-dashoffset` only while animating.
4. Reduced-motion (inside the existing `@media (prefers-reduced-motion: reduce)` block):
   - entrance → instant (no stagger);
   - ignition → static 2.8px path + dim, no dash animation;
   - pulse → `animation: none`;
   - card/overlay → opacity-only ≤100ms;
   - scroll behaviors → `auto`.
5. Ensure `.flow-edge` text labels (small edge labels) remain legible at dim (label opacity stays ≥ .6).

**DoD:** CDP with `Emulation.setEmulatedMedia` prefers-reduced-motion:reduce → pulse `animation-name: none`, dim still present; without reduced-motion → path draws in and pulses; pulse stops when tab hidden.

---

## B5 — Focus mode (fullscreen + fallback)

**Plan ref:** §3.5, §7, §12.4
**Goal:** `#flow-focus-btn` toggles a fullscreen canvas with pinned chrome; works even when the Fullscreen API is denied.

1. `enterFocusMode()`:
   - Wrap canvas in `#flow-canvas-wrap`; call `requestFullscreen()` on it; if rejected/unsupported → add class `.canvas-focus-fallback` (`position:fixed; inset:0; z-index:150; background:var(--bg)`).
   - Inject pinned chrome: top-left `SYNTHETIC` pill (`.syn-pill`) + case id + trace id; top-right exit button (44px, `aria-label="Exit focus mode"`); bottom-left zoom controls `− 100% + Reset` (40px buttons); bottom-right mono hint `scroll · drag · Esc`.
   - Overlay `role="dialog" aria-modal="true"` + focus trap (reuse the command-palette trap pattern); restore focus to `#flow-focus-btn` on exit.
   - Entrance feel: overlay fade 200ms + canvas `scale(.97→1)` 240ms `--ease-drawer`; exit 180ms.
2. `exitFocusMode()`: `document.exitFullscreen()` if fullscreen else remove fallback class; restore focus; clear ignition? (keep selection, but stop pulse if hidden).
3. Keyboard in focus mode: `+`/`−`/`0` zoom (B6), arrows pan (B6).

**DoD:** CDP toggles overlay/fallback; `SYNTHETIC` + case id visible in every focus-mode variant; Esc exits; focus restored to opener.

---

## B6 — Pan/zoom engine (viewBox math)

**Plan ref:** §3.5, §5.3, §9
**Goal:** crisp zoom (viewBox-based, never CSS scale), wheel-to-cursor, drag pan, buttons, clamps, rAF throttle.

1. `flowState.view = {x, y, w, h}`; `applyViewBox(tween)` sets `svg.setAttribute("viewBox", …)`.
2. Wheel (focus mode): zoom to cursor, factor 1.1/notch, clamp scale 0.5×–3× (mobile 0.75×–2×). Direct manipulation: **no animation** (plan §4 #8).
3. Drag pan: pointer capture on empty canvas area; suppress click after >4px drag; rAF-throttled; `cancelAnimationFrame` on pointerup.
4. Buttons: `+`/`−` zoom 1.25×, `Reset` → initial viewBox; button action tweens 180ms `--ease-out`.
5. Arrows pan 48px when canvas (or focus overlay) has focus.
6. Fit-to-width on render and on ≤640px (initial viewBox centered on the graph bounds).

**DoD:** CDP wheel changes `viewBox` + clamp holds; drag pans; Reset restores; text crisp at 200% (viewBox attr, not transform scale).

---

## B7 — `routeEscape()` refactor

**Plan ref:** §5.2, §13
**Goal:** one Esc router with documented precedence: card → focus mode → palette → drawer. Existing palette/drawer behavior must not regress.

1. Extract single `routeEscape()` from the existing keydown handler(s); route in order:
   1. `flowState.cardOpen` → close card (restore focus to node);
   2. `flowState.focus` → exit focus mode;
   3. palette open → close palette (existing behavior);
   4. drawer open → close drawer (existing behavior).
2. Keep node-level Esc behavior (close card) working identically.
3. Regression: CDP verifies palette Esc still closes + restores focus; drawer Esc still closes; canvas card Esc closes.

**DoD:** CDP keyboard matrix passes for all four layers; `node --check` rc 0.

---

## B8 — Runs canvas integration (final wiring)

**Plan ref:** §6.2, §11 step 6
**Goal:** `#run-flow-canvas` renders `buildRunFlow` output; same card/selection/focus behavior works inside runs at the step level.

1. In `selectRun`, after rendering detail, mount the flow canvas into `#run-flow-canvas` with `{kind:"run"}`.
2. Node pick → detail card with step data (metrics from telemetry, rule chips from `policy_check.rule_ids`, conflicts from `step.conflicts`, HMAC from `step.integrity`, "Jump to step" scrolls the gantt row).
3. Legacy `renderRunSvg` fallback stays only when dagre AND steps are absent (keep for older traces); otherwise canvas wins.
4. Keep the inspector list + waterfall below (single data source, two views).
5. >40-step collapse node renders "…N earlier steps" (selectable, shows aggregate counts).

**DoD:** CDP: run with 9 steps renders 9 nodes + card opens with step telemetry; collapse node appears on a synthetic 45-step run; `pytest` full suite still green (incl. existing run tests).

---

## B9 — Responsive + dark sweep

**Plan ref:** §8, §12.4 (CDP matrix)
**Goal:** zero overflow / zero console errors across `360/390/768/1024/1440` × light/dark for all 7 views.

1. ≤640px: toolbar wraps to 2 rows; canvas min-height 320px; viewBox fit-to-width; detail card = bottom sheet (B3 already); focus mode works.
2. ≤480px: legend chips collapse to icon + sr-only label; recommend Focus mode.
3. Dark theme pass: confirm every new canvas color resolves from tokens (no hardcoded hex in new CSS; grep for `#[0-9a-fA-F]` inside new blocks as a check).
4. Run the CDP matrix; record 0 overflow / 0 console errors.

**DoD:** matrix green; `node --check` rc 0.

---

## B10 — Full verification + docs + ship

**Plan ref:** §11 step 8, §12, §16 definition of done
1. Make B0's contract tests green; run `uv run pytest -q` (expect 127 + new, 0 failures), `scripts/check_viewer_js.py`, `scripts/e2e_live.py` 45/45.
2. Consolidated CDP checklist (extend `.forge-verify` style script) asserting every §12.4 item: card values == API JSON, Esc/focus-return order, focus-mode fallback + SYNTHETIC pinned, wheel/pan/Reset clamps, keyboard chain walk, reduced-motion pulse off, overflow matrix, runs canvas node count.
3. `& "$env:USERPROFILE\.local\bin\graphify.exe" update .`; read `GRAPH_REPORT.md` (stale = blocker).
4. Docs: `current-update.md` §8 evidence row (same commit), `.forge/plan.md` Live Canvas section, `docs/e2e-report.md` §8 note.
5. Commits per the commit map (5 conventional commits), each pushed; verify `main == origin/main`.

**DoD:** all checks green; evidence logged; all commits pushed; SYNTHETIC + case id visible in every mode including fullscreen.

---

## Procedural rules (apply to every B)

- Never edit or weaken existing tests to make a phase pass (AGENTS §2).
- `node --check` after every edit to `viewer.html`; quick headless screenshot after every task.
- Commit at meaningful sub-steps (AGENTS §6) — at minimum the 5 commit points above.
- No new dependencies, no new endpoints, no `app/domain` / `app/api` changes.
- Only measured numbers on screen (trace JSON values), never modelled.
- `SYNTHETIC` badge + case id visible in every mode including fullscreen.
- Say "compliance-by-design"; never real bank/borrower data.
- Graphify refresh after any code/doc change; never hand-edit `graphify-out/`.
