# TrustChain AI — Viewer Design (adaptation of `DESIGN.md`)

**Status:** normative for the trace viewer's visual/interaction layer.
**Visual source of truth:** `DESIGN.md` (Clay.com design analysis — cream canvas, saturated cards, rounded display type).
**Behaviour source:** `../requirements/design.md` (D2/D9/D19/D20 locked; `feats.md` retired). **HTTP:** `api-design.md`. **Stack:** `techstack.md`.
**Rule:** we borrow the *system*, not Clay's brand. No Clay name, logo, mascots, or commissioned 3D claymation assets. No flat-vector imitation of them.

---

## 1. What we take, what we leave

| Take | Leave |
|---|---|
| Cream canvas `#fffaf0`, ink type, warm surfaces | Clay logo/wordmark, marketing copy, mascots |
| Saturated single-colour cards (pink/teal/lavender/peach/ochre/mint) | Commissioned 3D claymation illustrations (licensed, unavailable) |
| Rounded display type with negative tracking (Inter 500 substitute) | Plain Black (licensed, unavailable) |
| 12/16/24 px radii, 4 px spacing base, 44 px targets | Marketing 96 px section rhythm (viewer uses 48 px) |
| Flat depth: colour contrast, hairline borders, no heavy shadows | Dark footer (viewer has no footer) |
| Product-surface honesty: show the real artifact | Fake product mockups |

---

## 2. Tokens (exact)

### 2.1 Colour

| Token | Value | Use in viewer |
|---|---|---|
| `canvas` | `#fffaf0` | Page floor |
| `surface-soft` | `#faf5e8` | Header strip, metadata bands |
| `surface-card` | `#f5f0e0` | Neutral cards, table zebra |
| `surface-strong` | `#ebe6d6` | Hover/selected neutral |
| `ink` | `#0a0a0a` | Headings, primary text, primary button fill |
| `body` | `#3a3a3a` | Running text |
| `muted` | `#6a6a6a` | Labels, captions |
| `hairline` | `#e5e5e5` | 1 px borders |
| `brand-teal` | `#1a3a3a` | ACT / verified chain / primary decision card |
| `brand-pink` | `#ff4d8b` | Blocked / escalate emphasis |
| `brand-coral` | `#ff6b5a` | Citation refused / tamper alert |
| `brand-peach` | `#ffb084` | Conflict card |
| `brand-ochre` | `#e8b94a` | VERIFY / medium confidence |
| `brand-lavender` | `#b8a4ed` | Reasoning / informational |
| `brand-mint` | `#a4d4c5` | Success / paid outcome |
| `success` | `#22c55e` | Positive deltas only |
| `warning` | `#f59e0b` | Soft-pause / pending settlement |
| `error` | `#ef4444` | Hard errors, failed verification |

### 2.2 Contrast (measured, WCAG 2.2)

| Pair | Ratio | Verdict | Rule |
|---|---|---|---|
| ink on canvas | 19.03 | AA/AAA | default |
| body on canvas | 10.93 | AA/AAA | default |
| muted on canvas | 5.20 | AA | labels only |
| ink on surface-card | 17.37 | AA/AAA | default |
| **white on pink** | **3.14** | **large text only** | **do not use for body** |
| **ink on pink** | **6.30** | **AA** | **use this for pink body** |
| white on teal | 12.28 | AA/AAA | use white |
| ink on teal | 1.61 | fail | never |
| ink on lavender | 9.02 | AA | use ink |
| white on lavender | 2.19 | fail | never |
| ink on peach | 11.12 | AA | use ink |
| ink on ochre | 10.81 | AA | use ink |
| ink on mint | 12.07 | AA | use ink |
| **white on coral** | **2.80** | **fail** | **use ink on coral** |
| ink on coral | 7.07 | AA | use ink |

**Hard rule:** body text is `ink` on pink/coral/peach/ochre/lavender/mint; `white` only on `brand-teal`. Pink display headings ≥ 24 px bold may use white (3.14 ≥ 3.0 for large text), but ink is preferred. This deliberately overrides `DESIGN.md`'s white-on-pink feature-card text because the measured ratio fails AA for body copy.

### 2.3 Type

| Role | Size / weight / tracking | Family |
|---|---|---|
| Page title | 40 px / 500 / −1 px | Inter (fallback system sans) |
| Section head | 32 px / 500 / −0.5 px | Inter |
| Card title | 18 px / 600 / 0 | Inter |
| Body | 16 px / 400 / 0, line-height 1.55 | Inter |
| Small body | 14 px / 400 / 0, line-height 1.55 | Inter |
| Label (uppercase) | 12 px / 600 / +1.5 px | Inter |
| Button | 14 px / 600 / 0 | Inter |
| Mono (trace JSON, IDs) | 13 px / 400, line-height 1.5 | `ui-monospace, SFMono-Regular, Consolas, monospace` |

`Plain Black` is licensed and unavailable; `DESIGN.md` itself names Inter 500 with negative tracking as the substitute. No CDN: use `Inter, -apple-system, "Segoe UI", Roboto, sans-serif`. Optional: vendor Inter (SIL OFL) as a local `.woff2` — still zero network calls.

### 2.4 Shape and space

| Token | Value |
|---|---|
| radii | 6 / 8 / 12 / 16 / 24 / 9999 px |
| space | 4 / 8 / 12 / 16 / 24 / 32 / 48 px (96 px only between major page bands, if used) |
| max width | 1280 px, centred |
| card padding | 24 px (32 px for the hero decision card) |
| target size | minimum 44 × 44 px |
| border | 1 px `hairline`; no heavy shadows |

---

## 3. Page composition

Single page, top-to-bottom. No tabs, no SPA router.

### 3.1 Header (sticky, 64 px, `canvas`)

- Wordmark “TrustChain AI” (Inter 600, 18 px) + tagline “Self-auditing decision engine”.
- Badge `SYNTHETIC DATA` (pill, `surface-card`, ink) — always visible.
- Case selector: three demo cases (`Clean`, `Conflict`, `21:00 block`). No `GET /cases` list (api G1).
- Health dot: green `ok` / amber `degraded` / red `error`, with text label (not colour alone).

### 3.2 Decision hero (32 px padding, 24 px radius)

One card that answers “what happened?” in one glance:

- Left: `final_action` in 32 px, route pills (`ACT` / `VERIFY` / `ESCALATE`).
- Right: confidence number `62%`, band pill, conflict count.
- If blocked: a full-width `BLOCKED` band with the rule ID (e.g. `RBI/2026-27/223:454Y(4)`).
- Card fill: `brand-teal` for ACT (white text), `brand-ochre` for VERIFY (ink), `brand-pink`/`brand-coral` for ESCALATE/BLOCKED (ink text).
- A one-line plain-English sentence under the action: “21:00 call blocked by RBI contact-hours rule; compliant 09:00 WhatsApp scheduled.”

### 3.3 Timeline (8 steps, numbered)

Vertical rail with a 2 px `hairline` line and numbered dots. Each step is a card; completed steps are `surface-card`, the active step is `surface-soft`, a failed step is `brand-coral`.

| # | Step | Component | Key content |
|---|---|---|---|
| 1 | Decision | `decision-card` | route, action, blocked, trace id |
| 2 | Evidence | `evidence-table` | 4+ rows: field, value, source, tier badge, timestamp |
| 3 | Conflicts | `conflict-card` | flag, type, nodes, resolution, penalty |
| 4 | Confidence | `confidence-meter` | prior, posterior, final, band, missing fields |
| 5 | Policy | `policy-checklist` | each rule, pass/block, rule ID |
| 6 | Reasoning | `reasoning-card` | scorer reason codes, LLM summary, cited rules |
| 7 | Trace | `trace-json` | collapsible canonical JSON + copy button + verify button |
| 8 | Outcome | `outcome-card` | predicted vs actual, Brier, attributed node, “record outcome” control |

Below step 8: `calibration-panel` (collapsible) from `GET /api/v1/calibration` — 3-bin table + persona buckets, with the Meera bucket highlighted.

### 3.4 Footer

None. The page ends on the calibration panel. `DESIGN.md` forbids a dark footer; no footer also avoids inventing one.

---

## 4. State semantics (colour is never the only signal)

| State | Fill | Text | Icon/label |
|---|---|---|---|
| ACT | `brand-teal` | white | ✓ “Act” |
| VERIFY / NUDGE | `brand-ochre` | ink | ◐ “Verify” |
| ESCALATE HUMAN | `brand-pink` | ink | ↑ “Escalate” |
| BLOCKED | `brand-coral` | ink | ✕ “Blocked” |
| Soft conflict | `brand-peach` | ink | ! `CONFLICTING` / `PENDING_SETTLEMENT` |
| Hard conflict | `brand-coral` | ink | ✕ `BALANCE_MISMATCH` / `DISTRESS_OVERRIDE` |
| Citation refused | `brand-coral` | ink | ✕ `CITATION_GATE_REFUSED` |
| Evidence tier 1 | `brand-teal` | white | `T1` |
| Evidence tier 2 | `brand-lavender` | ink | `T2` |
| Evidence tier 3 | `brand-peach` | ink | `T3` |
| Evidence tier 4 | `surface-card` + hairline | ink | `T4` |
| Chain verified | `brand-mint` | ink | ✓ “Chain intact” |
| Chain broken | `brand-coral` | ink | ✕ “Broken at block N” |
| Paid outcome | `brand-mint` | ink | ✓ “Paid” |
| Failed outcome | `brand-coral` | ink | ✕ actual label |

---

## 5. Components (behaviour)

### 5.1 Buttons
- Primary: ink fill, white text, 12 px radius, 44 px height, 12×20 px padding.
- Secondary: canvas fill, ink text, 1 px hairline.
- On-colour: white fill, ink text (only on teal).
- Text link: ink, underline on focus.
- No hover decoration beyond a `surface-strong` background change; no transform/shadow.

### 5.2 Confidence meter
- Horizontal 12 px track with three zones: low `brand-coral`, medium `brand-ochre`, high `brand-mint`.
- Marker at `final`, numeric label `62% - medium`.
- `aria-valuenow` / `aria-valuemin` / `aria-valuemax` on a `role="meter"`.
- Show `prior` and `posterior` as two small mono labels beneath; never hide the formula.

### 5.3 Evidence table
- Columns: Field, Value, Source, Tier, Timestamp.
- Tier badge per row; unverified tier-3/4 rows get a `hairline` dashed left border.
- Missing fields appear as a row with value `—` and label `missing`, not omitted.
- Long values wrap; no horizontal scroll at 1280 px.

### 5.4 Conflict card
- Header: flag pill + plain-English sentence (“Payment gateway says no receipt; agent note says ‘promised Friday’.”).
- Body: node IDs as chips, tier delta, resolution, penalty.
- Hard conflicts get a `blocked automated demand` line.

### 5.5 Policy checklist
- One row per checked rule: rule ID (mono), plain-English rule title, `PASS` / `BLOCK` badge.
- The blocking rule is first, with its exact ID (`454Y(4)`), never a paraphrase alone.

### 5.6 Trace JSON
- `<details>` collapsed by default; `<summary>` “View machine-readable trace (11 keys)”.
- `<pre>` mono, `surface-strong` background, 8 px radius, copy button.
- “Verify chain” button → `GET /verify`; renders green/red result inline with `broken_at`.

### 5.7 Outcome + calibration
- Predicted vs actual side by side; Brier to 4 dp; attributed node as a chip with reason.
- “Record outcome” select (`paid` / `no_response` / `promise_broken` / `dispute_upheld`) + button → `POST /outcomes`; then refresh calibration.
- Calibration: 3 bins (Low/Medium/High) with n, mean predicted, observed, Brier; persona bucket cards show `α`, `β`, posterior, n.

### 5.8 Empty / loading / error
- **Loading:** skeleton cards with `surface-card` blocks; `aria-busy="true"`.
- **Empty:** “No outcomes recorded yet — calibration is empty.” Never a fake 0 % table.
- **Error:** `brand-coral` inline banner with the `code` and a retry button; no stack trace.
- **Offline Ollama:** amber banner “LLM unavailable — deterministic template in use”; the decision still renders.

---

## 6. Responsive

| Width | Layout |
|---|---|
| < 768 px | Single column; header wraps to two rows; hero number 32→28 px; tables become stacked definition lists; timeline rail moves to the left edge |
| 768–1024 px | Single column, 24 px gutters; evidence table full width |
| 1024–1440 px | 12-column grid; timeline 8 cols, calibration 4 cols |
| > 1440 px | Same as desktop, max 1280 px centred |

All targets ≥ 44 px. No horizontal scrolling at 320 px.

---

## 7. Accessibility (WCAG 2.2 AA)

- One `<h1>`; meaningful heading order.
- Focus-visible: 2 px ink outline, 2 px offset; never `outline: none` without replacement.
- Colour never the sole carrier: every state has an icon + text label.
- Contrast: use only the measured pairs in §2.2.
- `prefers-reduced-motion: reduce` disables transitions.
- `<details>` and buttons are keyboard-operable; `aria-live="polite"` for async results.
- Tables have `<th scope="col">`; the confidence meter has an accessible name.
- No text in images; no external font/script.

---

## 8. What the viewer must prove (UX 15 % of the rubric)

A judge, with no explanation, can:

1. See **whose case** it is and that the data is **synthetic**.
2. See the **21:00 call was blocked** and the exact rule `454Y(4)`.
3. See the **conflict** between gateway and agent note, and that a human is flagged.
4. See **62 % / medium**, with prior vs posterior visible.
5. See the **evidence sources and tiers** behind the decision.
6. Open the **machine-readable trace** and **verify** it.
7. Record **“paid”** and watch the persona bucket move.
8. Run the **tamper check** and see red at the exact block.
9. Do all of it on a phone-width window without horizontal scroll.

If any of the nine needs a verbal explanation, the viewer is not done.

---

## 9. Deviations from `DESIGN.md` (explicit)

| ID | Deviation | Why |
|---|---|---|
| F1 | No 3D claymation illustrations | Commissioned/licensed assets; `DESIGN.md` forbids flat-vector substitutes, so we omit rather than fake. |
| F2 | Ink on pink/coral, not white | Measured 3.14:1 (pink) and 2.80:1 (coral) fail AA for body text. |
| F3 | 48 px section rhythm, not 96 px | A dense trace viewer is not a marketing page. |
| F4 | No dark footer | `DESIGN.md` already forbids it; the viewer has no footer. |
| F5 | Mono face for trace JSON | Machine-readable data needs a monospace exception. |
| F6 | No hover lift/shadow | `DESIGN.md` forbids extra hover states; only background change. |
