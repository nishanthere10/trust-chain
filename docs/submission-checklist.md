# TrustChain AI — submission checklist

**Deadline:** Sunday **6 Dec 2026** · **Target:** submit by **12:00 IST**. The organizer's exact cutoff time/timezone must still be confirmed. **Registration ID:** `SNH-YLVDNAQT` · **Problem:** SNH-AI-05.

This checklist records readiness, not a claim that external submission has happened. Never replace an unknown form value with a guess. The official form is the [SNH'26 Project Submission page](https://snh.hiringspectov.com/submission/).

## 1. Required form fields

| # | Field | Current value/action | Status |
|---|---|---|---|
| 1 | Registration ID | `SNH-YLVDNAQT` | Recorded; owner verify against form |
| 2 | Project ID | Ask organizer for source/format; do not assume it equals Registration ID | **BLOCKED** |
| 3 | Full Name | Use the legal name in registration | Owner entry required |
| 4 | Email ID | Use the registration email | Owner entry required |
| 5 | Mobile | Use registered number | Owner entry required |
| 6 | Problem Statement | SNH-AI-05; paste exact official text from `../requirements/07-snh-problem-statements.md` | Ready to copy; verify form wording |
| 7 | Proposed Solution | Use the draft below; owner review | Draft |
| 8 | Technologies Used | Python/FastAPI, SQLite, HMAC-SHA256, Python + TypeScript passive SDKs, vanilla HTML/JS; chatbot BM25/RRF, optional FastEmbed/FlashRank, Groq/Ollama only if actually active in the recording | Draft; align to recorded demo |
| 9 | PPT | Export `ppt-outline.md` into the required PDF/PPT and upload with view access | **Not produced/uploaded** |
| 10 | GitHub repository | `https://github.com/nishanthere10/trust-chain` | URL known; current visibility/judge access not verified |
| 11 | Demo video | Record from `video-script.md`, upload, test link | **Not recorded/uploaded** |

**Proposed Solution draft:** “TrustChain demonstrates a synthetic AI decision-to-outcome workflow with separately verifiable signed outcome records and calibration derived only from verified events. Its Python and TypeScript SDKs provide a reusable, domain-agnostic layer for explicitly capturing, inspecting, replaying, and verifying application traces. The generic SDK does not make decisions or infer outcomes. A fictional local RAG chatbot provides supporting compatibility evidence; its answer quality is not scored.”

## 2. Required PPT sections and AI checklist

The outline in [`ppt-outline.md`](ppt-outline.md) follows the official five-part structure: basic information, problem/context, solution overview, AI block, and impact/demo summary. Include the AI checklist: models/providers actually used, dataset, fine-tuning/training, token usage, end-to-end latency, GPU/memory, embeddings/vector store, and RAG/agent/multimodal details.

For unavailable measurements, state **Not measured / Not reported**. Do not reuse legacy loan-demo benchmarks as chatbot measurements. The chatbot's context-quality metrics are not available without a labeled evaluation set or disclosed judge.

## 3. Demo video

The script in [`video-script.md`](video-script.md) targets 4:30 and must show the actual local chatbot and TrustChain browser. It is not the video artifact. The video must remain under five minutes and be verified in an incognito/logged-out session after upload.

## 4. Technical gates before freeze

- [x] Run final server, Python SDK, TypeScript SDK, and chatbot test suites; record exact output in `verification.md`.
- [x] Run `node .forge/trace-replay-cdp.mjs` against the real viewer and preserve its unique screenshots.
- [x] Run `python .forge/verify-rbi-chatbot-isolation.py` with a temporary DB and synthetic key.
- [x] Run `cd trustchain/server && uv run python ../../.forge/isolated-regression.py` for legacy API and canvas compatibility.
- [x] Re-run the two-process chatbot and read `/api/health`; active mode was `bm25_only` for the verified integration run.
- [x] `git diff --check`; inspect staged/untracked file names. Do not include DBs, `.env`, caches, private keys, or model files.
- [ ] Fresh-clone/reproduction check from a clean checkout; verify no owner DB or `.env` is needed.
- [x] Review links and all latency/token/RAM/quality claims against `docs/benchmark.md`.

## 5. Owner and external blockers

| Blocker | Required action |
|---|---|
| Project ID format | Contact `support@spectov.in`; save the answer and enter the exact value. |
| Identity fields | Fill name, registration email, and mobile from the official registration. |
| PPT/PDF | Produce/export, upload, grant “anyone with link — viewer” if required, and test in incognito. |
| Video | Record, upload unlisted/accessible, confirm duration <5:00 and test in incognito. |
| GitHub access | Confirm public visibility or explicit judge access; test logged-out clone. Do not rely on an authenticated browser view. |
| Deadline cutoff | Confirm organizer timezone; continue to target noon IST. |

## 6. Submission-day order

1. Freeze the verified source and record the final commit/reference without committing or pushing unless explicitly authorized.
2. Capture the final demo using the verified active stage mode and synthetic data only.
3. Export/upload PPT and video; test both links while logged out.
4. Confirm repository access and fresh clone.
5. Fill all form fields, submit before **12:00 IST on 6 Dec 2026**, and save the confirmation.
