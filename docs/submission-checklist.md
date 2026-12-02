# TrustChain AI — Submission Checklist

**Deadline:** Sunday **6 Dec 2026**. The rules state no time of day and no timezone. Plan to submit by **morning/afternoon (IST)**, not at night.
**Registration ID:** `SNH-YLVDNAQT` (AI track, individual).
**Form:** `https://snh.hiringspectov.com/submission/` — all 11 fields required.

---

## 1. The 11 form fields

| # | Field | Value / action | Status |
|---|---|---|---|
| 1 | Registration ID | `SNH-YLVDNAQT` | READY |
| 2 | Project ID | **Unknown source/format.** Only one placeholder is allowed until SpectoV answers: the registration ID `SNH-YLVDNAQT`. Email `support@spectov.in` (see Phase 0.8, Task 0.8.7) and record the answer. Never present a placeholder as official. | **BLOCKED** |
| 3 | Full Name | legal name used at registration | READY |
| 4 | Email ID | registration email | READY |
| 5 | Mobile | 10-digit Indian number | READY |
| 6 | Problem Statement | SNH-AI-05 text (paste from `../requirements/07-snh-problem-statements.md`, do not paraphrase the title) | READY |
| 7 | Proposed Solution | 3–5 sentences: evidence graph → conflicts → confidence → RBI mask → citation-gated draft → HMAC trace → outcome loop. Mention the insurance second domain. | DRAFT NEEDED |
| 8 | Technologies Used | Python 3.12, FastAPI, SQLite, HMAC-SHA256, FastEmbed/BGE-small, NumPy, Ollama/Qwen2.5-1.5B, vanilla HTML/JS, pytest | READY |
| 9 | PPT | Google Drive link to a **PDF/PPT**, “anyone with the link can view” | **NOT READY** |
| 10 | GitHub repo | `https://github.com/nishanthere10/trust-chain` — **PRIVATE during the build; flips to PUBLIC in Phase 8 (Task 8.2b) before submitting**. Verify with a logged-out clone, not just the owner's browser. | **PRIVATE — flip at freeze** |
| 11 | Demo video | Link, **max 5 min**; YouTube unlisted or Drive | **NOT READY** |

---

## 2. PPT (5 sections, in order + checklist)

| Section | Must contain | Source |
|---|---|---|
| 01 Basic info | Name, AI track, Project ID, “TrustChain AI” | — |
| 02 Problem & context | The 1 Jan 2027 RBI deadline; collection agents calling at 21:00; no audit trail; target users; mapped challenge SNH-AI-05 | PRD §1–2 |
| 03 Solution overview | Architecture diagram; the 8 routes; **what was built 2–6 Dec 2026**; synthetic data label | `api-design.md`, `techstack.md` |
| 04 AI block | RAG over 26 rules; Qwen2.5-1.5B via Ollama; deterministic-first; citation gate; no training | `rubric-coverage.md` §4 |
| 05 Impact & demo summary | 3-beat flow; rival table; insurance second domain; limitations | `rubric-coverage.md` §5 |
| AI checklist | Models, provider, dataset, fine-tuning (none), training time (none), token usage 2–3 scenarios, E2E latency, GPU/VRAM, embedding/vector DB, RAG/agent/multimodal | `rubric-coverage.md` §4 |

**PPT honesty lines:** “100 % built 2–6 Dec 2026 in this repo.” “Synthetic test data.” “Compliance-by-design, not guaranteed compliance.” “The only one of the five surveyed that closes the full loop.”

---

## 3. Video (max 5 min, 3 beats + proof — order fixed by PRD §9)

| Time | Beat | Show |
|---|---|---|
| 0:00–0:20 | Hook | 21:00 call request; "this is the call that can get the lender fined" |
| 0:20–2:00 | Beat 1 — Meera | `POST /decisions/run` at 21:00 → blocked, `454Y(4)`, 62 % medium, conflict flagged, 09:00 WhatsApp; open trace JSON (11 keys) |
| 2:00–2:45 | Beat 2 — Waiver refusal | Case `C-0005` → `REFUSED: UNGROUNDED_WAIVER_CLAIM`, routed to a human credit officer |
| 2:45–4:00 | Beat 3 — Outcome + tamper | `POST /outcomes` paid → bucket α↑, posterior↑, calibration table; edit one SQLite row → `verify` red and names the block |
| 4:00–4:30 | Proof — second domain | Case `C-0004` insurance: same engine, hard `BALANCE_MISMATCH` → `escalate_human` |
| 4:30–5:00 | Close | Architecture one-liner; "synthetic, local, auditable" |

Rules: no slides-only video; the working system must be visible; show the real terminal/viewer, not a mockup. Every beat ends on a screen that proves the claim (blocked hero, REFUSED card, red verify).

---

## 4. Pre-submit verification (do all of these)

- [ ] `uv run pytest` — entire suite green (the 6 PRD core tests plus the phase tests).
- [ ] `bash demo.sh` — clean → conflict → 21:00 block → tamper → outcome → verify.
- [ ] Fresh clone into a new folder; `uv sync`; `bash demo.sh`; works without the original `.env`.
- [ ] `git status` clean; no `*.db`, `.env`, `.cache/`, `__pycache__`, or model files committed.
- [ ] Secret scan: `TRUSTCHAIN_HMAC_KEY` appears only in docs/examples, never as a real key.
- [ ] Every trace/README/viewer shows `SYNTHETIC`.
- [ ] All three links open in an **incognito window** (PPT, GitHub, video).
- [ ] GitHub repo is public or judges have access; README runs in 3 commands.
- [ ] Video is ≤ 5:00 and shows the working system.
- [ ] PPT is a PDF/Drive link with “anyone with the link can view”.
- [ ] No unsupported numbers: every token/latency/RAM figure came from `bench_scenarios.py`.
- [ ] No “guaranteed compliant”, no “world’s first”, no “real bank data”.

---

## 5. Submission-day order (6 Dec)

1. Freeze code **Sat night**. No code changes on Sunday.
2. Record the video from the frozen build; upload unlisted; test the link.
3. Export the PDF; upload to Drive; set “anyone with link”; test incognito.
4. Push the final repo; tag `v1.0`; test a fresh clone.
5. Fill the form; save a screenshot of the confirmation; check inbox + spam.
6. Submit by **12:00 IST**; keep the rest of the day as buffer.

---

## 6. Blockers to resolve before 6 Dec

| Blocker | Why it blocks | Fallback |
|---|---|---|
| Project ID source/format | Field 2 is required | Use the registration ID `SNH-YLVDNAQT` only if the form accepts it; ask support@spectov.in (Phase 0.8 Task 0.8.7) |
| Exact cut-off time/timezone | Rules are silent | Submit by noon IST |
| Video host | Field 11 is a link | YouTube unlisted |
| PPT Drive permission | Judges must open it | “Anyone with the link — Viewer”; test incognito |
| GitHub visibility | Judges must clone it | Public repo (already created; confirm `visibility: PUBLIC`) |
| Originality claim | Rules §08 disqualify undisclosed reuse | Fresh slate; no doc may claim reuse (Phase 0.8) |
| Ollama missing on build machine | LLM path unavailable | 30-min install box; else template path is a supported mode |
