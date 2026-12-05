# Phase 5 — Viewer UI (Functional Timeline; Run the 11-Check UI Loop to Green)

**Goal:** The single static `viewer.html` becomes the full decision-investigation screen: hero + 8-step timeline + calibration panel. A judge follows the Meera story without explanation. All 11 UI checks in `../current-update.md §5` pass against the real served page.

**Deadline:** 4–5 Dec 2026
**Estimated effort:** 5–6 hours (largest single-file task; do hero+evidence+conflicts+confidence first, trace+outcome+calibration second, states/responsive last).

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

**UI Loop rule:** change → run the 11 checks (§3 below) → record evidence → any failure = fix and repeat. **Do not close this phase with a failing check.**

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` (especially **§5 UI loop**) + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` (expect Phase 4 commit). `uv run pytest -q` before editing.
3. Server up with seeded DB: `uv run python scripts/seed.py && uv run uvicorn app.main:app --port 8000`.
4. Copy stage checklist into `.forge/plan.md`; tick as you go.

---

## 1. Orient

| File | Sections |
|---|---|
| `../docs/frontend-design.md` | **Normative.** §2 tokens (colours/contrast/type/shape), §3 page composition, §4 state semantics, §5 component behaviours, §6 responsive, §7 a11y, §8 the 9-point judge test, §9 deviations from DESIGN.md |
| `../docs/DESIGN.md` | Visual reference only — do NOT copy white-on-pink (fails AA; see frontend-design §2.2 hard rule) |
| `../current-update.md §5` | The 11 UI checks (inlined in §3 below) |
| `../docs/api-design.md` | Endpoint contracts the viewer calls; §1 error envelope shape for error rendering |
| `../trustchain-ai/phases/phase-4-trace-api-tamper.md` | Response shapes (run/export/verify/outcome/calibration) |

---

## 2. Plan — Build Order with Time Estimates

### Task 5.1 — Design tokens + base CSS (30 min)
Paste `frontend-design.md §2` verbatim into `:root` (canvas, surfaces, ink/body/muted, 7 brand colours, hairline). Type scale §2.3; radii/space §2.4. **Contrast hard rule (§2.2):** body text = `ink` on pink/coral/peach/ochre/lavender/mint; `white` only on `brand-teal`. Pink display headings ≥24px bold MAY use white (3.14 ≥ 3.0 large-text) — ink preferred.

Base stylesheet:
- `body { background: var(--canvas); color: var(--ink); font: 16px/1.55 Inter, -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0; }`
- `.card { background: var(--surface-card); border: 1px solid var(--hairline); border-radius: 12px; padding: 24px; }`
- `:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }`
- `.skip-link` (visually hidden until focus), `@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }`
- Buttons: 44px min height; primary = ink fill/white text; secondary = canvas/ink/hairline; hover = `--surface-strong` background only (no transform/shadow — frontend-design §9 F6).

### Task 5.2 — Header + case selector (20 min)
- Wordmark + tagline + `SYNTHETIC DATA` pill (`role="status"`) — always visible.
- 5 demo buttons (C-0001..C-0005) with `data-case-id`; `aria-pressed` on the active one.
- Health dot: `● ok / ● degraded / ● error` — **text label always**, colour secondary; `aria-live="polite"`; poll `GET /api/v1/health` every 10 s + immediately on load.

### Task 5.3 — Decision hero (30 min)
Renders from the **run response** (`POST /decisions/run`):
- Left: `policy.final_action` in 32 px; route pill (ACT teal/white · VERIFY ochre/ink · ESCALATE pink/ink) with icon ✓/◐/↑.
- Right: `confidence.final`% large, band pill, `conflict_count`.
- Blocked ⇒ full-width BLOCKED band (coral, ink text) with the exact rule id(s) from `policy.rule_ids`.
- One-line plain-English sentence, e.g. built from: blocked? → "21:00 call blocked by RBI contact-hours rule; compliant 09:00 WhatsApp scheduled." else route text.

### Task 5.4 — Fetch/render engine (45 min)

```javascript
const state = { caseId: null, case: null, traceId: null, trace: null, verify: null, calibration: null };

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let problem; try { problem = await res.json(); } catch {}
    throw Object.assign(new Error(problem?.detail || res.statusText),
                        { code: problem?.code || 'HTTP_' + res.status, status: res.status });
  }
  return res.json();
}

async function loadCase(id) {           // GET /api/v1/cases/{id} → render steps 2 (evidence) only
  state.caseId = id; state.case = await api(`/api/v1/clients-noop`); // placeholder — real path below
}
// Real flows:
async function runDecision(id, action, contextTimeISO) {
  setBusy(true);
  state.case   = await api(`/api/v1/cases/${id}`);                 // step 2 evidence
  const run    = await api('/api/v1/decisions/run', { method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ case_id:id, proposed_action:action, context_time:contextTimeISO }) });
  state.traceId = run.trace_id;
  state.trace   = await api(`/api/v1/trace/${run.trace_id}.json`); // steps 1,3–7
  renderHero(run); renderTimeline(state);
  setBusy(false);
}
async function verifyChain() { state.verify = await api(`/api/v1/trace/${state.traceId}/verify`); renderVerify(); }
async function recordOutcome(actual) {
  await api('/api/v1/outcomes', { method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ trace_id: state.traceId, actual }) });
  state.trace = await api(`/api/v1/trace/${state.traceId}.json`);
  await loadCalibration(); renderOutcome(); renderCalibration();
}
async function loadCalibration() { state.calibration = await api('/api/v1/calibration'); }
```

**Demo context times (hardcoded per button):** C-0001→`2026-12-02T10:00:00+05:30` outbound_call · C-0002→`2026-12-02T14:00:00+05:30` outbound_call · C-0003→`2026-12-02T21:00:00+05:30` outbound_call · C-0004→`2026-12-02T10:00:00+05:30` demand_notice · C-0005→`2026-12-02T10:00:00+05:30` whatsapp_message.

**G9 (api-design):** the viewer MAY POST /decisions/run from demo buttons — that's the design. `demo.sh` remains the authoritative CLI path.

### Task 5.5 — The 8 timeline steps (90 min) — one `<section id="step-…">` each

| # | id | Renders from | Must show |
|---|----|--------------|-----------|
| 1 | `step-decision` | run response | route pill, final_action, blocked?, trace_id (mono, copyable) |
| 2 | `step-evidence` | `trace.evidence[]` | table: Field, Value, Source, Tier badge (T1 teal/white, T2 lavender/ink, T3 peach/ink, T4 card/ink), Timestamp (IST); unverified T3/T4 dashed left border; missing fields row with `—` + `missing` label (from `confidence.missing_fields`) |
| 3 | `step-conflicts` | `trace.conflicts[]` | per conflict: flag pill (soft=peach/ink `!`, hard=coral/ink `✕`), plain-English sentence (see mapping below), node ids as chips, tier_delta, resolution, penalty |
| 4 | `step-confidence` | `trace.confidence` | meter (`role="meter"` aria-valuenow/min/max) with 3 zones coral/ochre/mint, marker at `final`, label `62% — medium`; prior & posterior as mono labels beneath; missing fields chips |
| 5 | `step-policy` | `trace.policy_check` | one row per rule: id (mono), plain-English title, PASS/BLOCK badge; **blocking rule first, exact id `454Y(4)`, never paraphrase alone**; `citation_gate_passed` row too |
| 6 | `step-reasoning` | `trace.reasoning_path` | scorer reason codes as chips; llm_summary; cited_rules (mono); gate_result pill (passed mint / REFUSED coral); refusal_rule_ids; retrieval mode + reranked_top (collapsible `<details>`) |
| 7 | `step-trace` | full trace JSON | `<details>` collapsed; `<summary>` "View machine-readable trace (11 keys)"; `<pre>` mono on surface-strong; Copy button (navigator.clipboard, localhost OK); **Verify chain button** → inline green "✓ Chain intact" / red "✕ Broken at block N (reason)" |
| 8 | `step-outcome` | `trace.outcome` + verify | predicted vs actual side-by-side (actual `—` when null); Brier to 4 dp when present; attributed node chip; `<select>` paid/no_response/promise_broken/dispute_upheld + Record button |

**Plain-English conflict sentence mapping (hardcode these):**
- `CONFLICTING` + `ledger_vs_note`: "Payment gateway/ledger and the agent note disagree."
- `CONFLICTING` + `ledger_vs_borrower`: "The ledger and the borrower's own claim disagree."
- `PENDING_SETTLEMENT`: "Payment claimed within the last 4 hours — ledger may not have settled yet."
- `MINOR_DRIFT`: "Balance difference is under ₹10 and under 1% — minor drift."
- `BALANCE_MISMATCH`: "Balance difference is ₹10 or more (or over 1%) — automated demand blocked."
- `DISTRESS_OVERRIDE`: "Agent note reports distress while CRM shows active follow-up — outreach blocked."

### Task 5.6 — Calibration panel (30 min)
Below step 8, collapsible `<details open>`:
- 3-bin table: Band / Range / n / Mean predicted / Observed / Brier — from `GET /api/v1/calibration`.
- **Empty state (n=0):** "No outcomes recorded yet — calibration is empty." Never fake zeros in rate columns (render `—`).
- Persona bucket cards: `persona × action`, α, β, posterior %, n; highlight the current case's persona.

### Task 5.7 — Async states everywhere (45 min)
Every async surface (hero, each step, calibration) implements all four:
- **Loading:** skeleton block `aria-busy="true"` (CSS pulse via opacity — killed by reduced-motion).
- **Empty:** explicit empty text (calibration before outcomes; no trace yet: "Run a decision to see the timeline").
- **Error:** coral inline banner with `code` + plain detail + Retry button; **no stack traces**.
- **Success:** normal render.
- **Offline Ollama:** if `telemetry.model === 'deterministic_template'` → amber banner in step 6: "LLM unavailable — deterministic template in use. The decision still stands." Decision still renders fully.

### Task 5.8 — Responsive + a11y pass (30 min)
- Breakpoints per `frontend-design.md §6` (<768 single col, hero 32→28px; 768–1024; 1024–1440 12-col grid timeline 8/ calibration 4; >1440 max 1280 centered).
- 320 px: **no horizontal scroll**; evidence table becomes stacked definition list (`<dl>`).
- Headings: one `<h1>`; sections `<h2>`; cards `<h3>`. Tables: `<th scope="col">`.
- `<details>`/`<summary>` and all buttons keyboard-operable; skip link → `#main`; focus-visible everywhere; `aria-live="polite"` on hero + verify + outcome results.

### Task 5.9 — `scripts/check_contrast.py` (20 min)

The 11-check #5 says "contrast measured". Measure it instead of asserting it:

```python
"""WCAG 2.2 contrast for every token pair the viewer uses. Exit 1 on any failure."""
# 1. parse :root custom properties out of app/static/viewer.html (regex on --name: #hex;)
# 2. for each pair in PAIRS, compute relative luminance + (L1+0.05)/(L2+0.05)
# 3. thresholds: 4.5 for body text, 3.0 for large text (>=24px bold / >=18.66px)
# 4. print a table; exit 1 if any pair fails
PAIRS = [("ink on canvas", "--ink", "--canvas", 4.5),
         ("body on canvas", "--body", "--canvas", 4.5),
         ("muted on canvas", "--muted", "--canvas", 4.5),
         ("white on teal", "#ffffff", "--teal", 4.5),
         ("ink on pink", "--ink", "--pink", 4.5),
         ("ink on coral", "--ink", "--coral", 4.5),
         ("ink on ochre", "--ink", "--ochre", 4.5),
         ("ink on mint", "--ink", "--mint", 4.5)]
```

Reading the tokens from the HTML means a CSS change cannot silently invalidate the check. Run it, fix any failing pair by changing the token (never the threshold), and paste the output into `.forge/plan.md`.

---

## 3. The 11 UI Checks (inlined from `current-update.md §5`) — exit gate

Verify **against the real served page** (`http://127.0.0.1:8000/`), record each as PASS/FAIL with evidence:

- [ ] 1. All four async states exist and are visible: **loading / error / empty / success**.
- [ ] 2. Responsive at **320, 768, 1440 px**; no horizontal scroll; timeline and trace JSON readable.
- [ ] 3. Keyboard-only path works; focus visible; no keyboard trap; skip link reaches main content.
- [ ] 4. Colour is never the only signal; every state has text or an icon.
- [ ] 5. Contrast measured and passes WCAG 2.2 AA — `scripts/check_contrast.py` exits 0 and its table is pasted in `.forge/plan.md`.
- [ ] 6. Touch targets ≥ 44×44 px.
- [ ] 7. Motion respects `prefers-reduced-motion`; no autoplay; no layout shift.
- [ ] 8. Browser console has **no errors**; Network panel shows **no 4xx/5xx** during the demo path (5 buttons + verify + outcome + calibration).
- [ ] 9. The five demo case IDs load without a list endpoint; a missing case shows the error state, not a blank page (test `C-9999` via console fetch or temporarily).
- [ ] 10. `SYNTHETIC` visible on every screen that shows case data.
- [ ] 11. The nine-point judge test (`frontend-design.md §8`) passes:
  1. whose case + SYNTHETIC · 2. 21:00 blocked + exact `454Y(4)` · 3. conflict visible + human flagged · 4. 62%/medium + prior vs posterior · 5. evidence sources+tiers · 6. open trace + verify · 7. record "paid" → bucket moves · 8. tamper check shows red at exact block · 9. all on phone width.

---

## 4. Acceptance Criteria (checkable)

```bash
cd trustchain-ai
uv run python scripts/seed.py && uv run uvicorn app.main:app --port 8000 &
sleep 2

# page serves with no external requests
curl -sf http://127.0.0.1:8000/ | grep -q 'TrustChain AI'
curl -sf http://127.0.0.1:8000/ | python -c "
import sys,re
html=sys.stdin.read()
assert not re.search(r'(https?:)?//[a-z0-9.-]+\.(com|net|org|io|dev|js|css)', html) or '127.0.0.1' in html, 'external asset found'
assert 'SYNTHETIC' in html and 'C-0003' in html and 'skip' in html.lower()
print('viewer shell OK')"

# if Playwright installed (optional this phase):
uv run pytest tests/test_viewer.py -v
kill %1
```

**Manual evidence (required):** screenshots at 320/768/1440 of the Meera run; console+network clean; keyboard walkthrough (Tab order list); reduced-motion check.

---

## 5. Test Requirements

`tests/test_viewer.py` (Playwright if available — else mark manual):
| Test | Then |
|---|---|
| `test_page_loads_no_console_errors` | console error list empty |
| `test_five_demo_buttons` | data-case-id C-0001..C-0005 present |
| `test_meera_run_shows_blocked_and_rule` | click C-0003 → hero BLOCKED, text contains `454Y(4)` |
| `test_conflict_card_renders` | C-0002 → conflict flag CONFLICTING + sentence |
| `test_confidence_prior_posterior_visible` | both labels present |
| `test_trace_details_and_verify` | open details → click Verify → "Chain intact" |
| `test_record_outcome_updates_calibration` | select paid → bucket posterior changes / bin n ≥ 1 |
| `test_320px_no_horizontal_scroll` | `document.documentElement.scrollWidth <= 320` |
| `test_skip_link_and_focus_visible` | Tab → skip link first; focus ring on buttons |

Without Playwright: run the same 9 as a **manual checklist** and paste results into `.forge/plan.md` evidence. Do not skip them.

---

## 6. Constraints

- Single file `app/static/viewer.html`; vanilla JS; **zero external assets** (fonts, CDN, images)
- Tokens only from `frontend-design.md §2`; never white body text on pink/coral/peach/ochre/lavender/mint
- Colour never sole signal — icon + text on every state pill/badge
- Hardcoded demo IDs (D11); no `/cases` list endpoint
- All rendering from API responses — no duplicated business logic in JS (route/final already computed server-side; viewer never recomputes confidence)
- No `innerHTML` with unescaped API data for rule IDs / names — escape text nodes (borrower display_name etc.) to avoid XSS from seeded strings

---

## 7. Verification Steps

1. Full demo path in browser: C-0003 run → verify green → outcome paid → calibration updates → C-0005 run → gate refusal card.
2. The 11 checks (§3) each recorded PASS with evidence.
3. Tamper: `sqlite3` edit → Verify button shows red + broken_at (check 11.8).
4. Kill Ollama → C-0001 → amber template banner + decision renders.
5. `git commit -m "feat: phase 5 viewer timeline (hero, 8 steps, calibration, states, a11y)"`.

---

## 8. Review Checklist

- [ ] Tokens match frontend-design §2 exactly; contrast pairs as measured
- [ ] 9-point judge test passes with no verbal explanation
- [ ] 11 checks all PASS (recorded)
- [ ] All four async states on every async surface
- [ ] Keyboard parity; skip link; focus-visible; aria-live; meter role
- [ ] `SYNTHETIC` badge persistent
- [ ] No external requests (Network tab)
- [ ] Rule IDs shown exactly (mono), never paraphrased alone
- [ ] Empty calibration renders empty state, not fake zeros
- [ ] HTML escaping on all interpolated API strings

---

## 9. Rollback

```bash
git checkout app/static/viewer.html   # back to Phase 1 shell
```

---

## 10. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — confirm viewer.html changes reflected.

---

## 11. Update `../current-update.md` §8

Evidence rows: 11-check results (11/11 PASS), screenshots taken, judge-test run. Flip §7 Phase 5 → **DONE**.

---

## 12. Next Phase

**Phase 6 - Seed replay (20 outcomes), benchmarks (3 scenarios measured), golden retrieval eval, full pytest suite, full `demo.sh`.**