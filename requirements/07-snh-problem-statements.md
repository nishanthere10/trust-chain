# SNH SpectoV 2026 — Problem Statements (checked live 1 Dec 2026)

Source pages: https://snh.hiringspectov.com/tracks/ai/ · /tracks/app-dev/ · /tracks/web-dev/ · /rules/ · /submission/ · /submission/format/
15 statements total, 5 per track. Nishant is registered in the AI track (ID SNH-YLVDNAQT) — rules say submit under the track selected at registration. Track change is possible only by contacting the team.

## AI track (his track) — all 5, in plain words

1. **SNH-AI-01 CausalTwin** — AI that finds WHY a system is failing, not just that it will fail. Needs: causal graph from time-series data, what-if simulator, smallest-intervention recommender. Heavy causal-inference work; no fit with his existing build.
2. **SNH-AI-02 NeuroRoute** — AI that routes each question to the right model: easy → small model (fast), hard → bigger model + RAG + verification. Needs 3+ models, dynamic routing, confidence check, cost/latency tracking, measurable win over a fixed pipeline. Very buildable for him (RAG + small models + FastAPI). Runner-up pick.
3. **SNH-AI-03 MemoryMesh** — AI memory that handles contradictions: new info replaces / modifies / coexists with / rejects old memory, with time validity, source, confidence. Needs memory graph + contradiction engine + demo with intentionally conflicting info. Buildable, but the demo is abstract and hard to make exciting.
4. **SNH-AI-04 SenseFusion** — AI that fills in for a failed sensor (camera/mic/IoT) by inferring from the remaining ones, and labels inference vs observation. Needs 3+ real modalities and sensor-failure demo. Weakest fit — no sensor/multimodal work, hard in 6 days.
5. **SNH-AI-05 TrustChain AI** — AI decision engine that audits itself: every decision carries evidence used → reasoning → uncertainty → conflicting evidence → policy rules → decision → outcome, and learns from what actually happened. ★ PICK.

## Why AI-05 is the pick (to win)

It is RecoverIQ's engine, reframed. RecoverIQ already does: score a case → check hard rules (mask) → draft the action → record every step in a tamper-proof ledger → human approves sensitive cases. TrustChain asks for exactly that loop, as a general decision engine: evidence graph, confidence, audit trail, outcome feedback, error attribution. He reuses the scorer + mask + ledger + RAG evidence work instead of starting from zero, and the demo story is strong: "an AI that shows its work and proves it." Judging is Technical 25%, Innovation 20%, Impact 20%, UX 15%, Scalability 10%, Presentation 10% — the audit-trail angle scores on technical, innovation and impact at once. AI-02 (NeuroRoute) is the backup if he prefers a fresh build.

## Other tracks (for reference only — not his track)

- App: ContextOS (adaptive phone behaviour), HapticLang (touch language), BatteryTwin (battery forecasting), DeviceMesh (phones as one computer), LifeCache (rebuild an event from photos/notes/locations).
- Web: StateSync (websites that resume themselves), WebMorph (UI that reshapes around intent), DataShadow (browser-first, minimal data to server), WebPulse (predict network drops), WebIntentOS (type a goal, site builds the workflow).

## Submission (due Sun 6 Dec 2026, no time stated — aim morning/afternoon)

Form: https://snh.hiringspectov.com/submission/ — all fields required: Registration ID (SNH-YLVDNAQT), Project ID (source unexplained on the page), Full Name, Email, Mobile, Problem Statement, Proposed Solution, Technologies Used, PPT (Google Drive link, anyone-with-link), GitHub repo link, Demo video (max 5 min).
PPT format (https://snh.hiringspectov.com/submission/format/): 01 Basic info · 02 Problem & context (incl. mapped hackathon challenge) · 03 Solution overview (architecture diagram, tech, what was built) · 04 AI block (AI approach, AI-powered components) · 05 Impact & demo summary · + AI checklist: models used, model/provider, dataset(s), fine-tuning details, training time, token usage for 2–3 scenarios, end-to-end latency, GPU + VRAM/memory, embedding/vector DB, RAG/agent/multimodal pipeline details.
Rules: "Merely presenting an idea without a functional implementation may receive limited consideration." Winners 14 Dec. Prizes: Winner ₹2,00,000 + 6-month paid internship, 1st ₹1,00,000, 2nd ₹50,000, Top 10 per track ₹10,000 each.
