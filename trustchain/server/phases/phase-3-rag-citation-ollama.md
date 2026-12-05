# Phase 3 — RAG (bm25s + FastEmbed + RRF) + Citation Gate + Ollama JSON Mode

**Goal:** Hybrid retrieval over the 26-rule corpus (sparse+dense → RRF → top-5), deterministic citation gate (<2 ms), Ollama `qwen2.5:1.5b` JSON mode with deterministic template fallback. Wire stages 5–6 into the pipeline.

**Deadline:** 3–4 Dec 2026
**Estimated effort:** 5–6 hours (Ollama install box: 30 min max, separately).

**Forge Flow:** Orient → Plan → Build → Test → Check → Verify → Review → Polish → Graph → Update

---

## 0. Startup Ritual

1. cwd = `trustchain-ai/`. Read `../current-update.md` + `../graphify-out/GRAPH_REPORT.md`.
2. `git log --oneline -5` (expect Phase 2 commit). `uv run pytest -q` once before editing.
3. Copy stage checklist into `.forge/plan.md`.
4. **Ollama box:** try install + `ollama pull qwen2.5:1.5b` for **max 30 minutes**. If it fails → continue with template path only (the engine must work without Ollama). Record outcome in `current-update.md`.

---

## 1. Orient

| File | Sections |
|---|---|
| `../requirements/design.md` | **§4 D20 — retrieval pipeline (Phase A = RRF only), fallbacks, trace metadata** |
| `../docs/techstack.md` | §3 retrieval config + §4 LLM config (exact options/timeout) |
| `../docs/api-design.md` | §3 citation-gate rules; §11 health `rag_mode` enum (`hybrid_rrf`, `bm25_only`, `keyword_only`) |
| `../requirements/05-rbi-guidelines.json` | The 26 rules — retrieval corpus. **Copy to `trustchain-ai/data/rbi_guidelines.json` (verbatim, byte-identical)** |
| `../requirements/02-agent-prompt.md` | Step 2.9 (gate), Step 2 (ollama_client) |
| `../trustchain-ai/phases/phase-2-deterministic-core.md` | Pipeline shape (this phase extends `pipeline.py`) |

**Hard scope rule:** FlashRank + policy reranker are **V2** (`docs/trustchain-ai-updated-tech-stack.md`). Do NOT implement them. Phase A = `bm25s + FastEmbed + RRF → top-5`.

---

## 2. Plan — Module Specs with Code Contracts

### Task 3.1 — Copy corpus (2 min)

```bash
cp ../requirements/05-rbi-guidelines.json data/rbi_guidelines.json
# verify: 26 entries, byte-identical
python -c "import json;a=json.load(open('data/rbi_guidelines.json'));assert len(a)==26;print('26 rules OK')"
```

### Task 3.2 — `app/ai/rag.py` (90 min)

**Code contract:**

```python
from __future__ import annotations
from dataclasses import dataclass, field
import json, re
from pathlib import Path

CORPUS_PATH = Path("data/rbi_guidelines.json")
RRF_K = 60                      # design.md §4.1 — locked
SPARSE_TOP = 10
DENSE_TOP = 10
FINAL_TOP = 5

@dataclass
class RetrievalResult:
    mode: str                    # "hybrid_rrf" | "bm25_only" | "keyword_only"
    sparse_top: list[str]
    dense_top: list[str]
    fused_top: list[str]         # RRF-ranked rule IDs (all candidates that appeared in either list, RRF order)
    reranked_top: list[str]      # == fused_top[:5] in Phase A (field kept for V2 compat)
    scores: dict[str, float]     # rule_id -> RRF score (rounded 4dp)

class RetrievalIndex:
    """Built once at startup/seed. Thread-unsafe-by-design; single-process app."""
    def __init__(self) -> None:
        self.rules: list[dict] = []
        self.rule_ids: list[str] = []
        self.texts: list[str] = []       # title + text_verbatim concatenated
        self._bm25 = None                # bm25s.BM25
        self._tokenized_corpus = None
        self._dense = None               # np.ndarray [26, 384] L2-normalized
        self._embedder = None            # fastembed.TextEmbedding or None
        self.mode = "not_built"

    def build(self) -> None:
        """1. load corpus (26 rules; text = title + ' ' + text_verbatim)
        2. bm25s: tokenize with bm25s.tokenize(lowercase=True), index
        3. dense: fastembed TextEmbedding('BAAI/bge-small-en-v1.5'),
           cache_dir='.cache/fastembed', embed texts, L2-normalize rows
        4. any exception in dense step -> self.mode='bm25_only' (log warning), keep bm25
        5. both fail -> self.mode='keyword_only'"""

    def retrieve(self, query: str) -> RetrievalResult:
        """Query path (design.md §4.1):
        1. normalize: lowercase, strip punctuation EXCEPT keep rule-ID tokens like 454Y(4)
        2. sparse: bm25 top-10 rule ids
        3. dense: embed query (query_embed), cosine = dot (rows normalized), top-10
        4. RRF: score(d) = sum over lists containing d of 1/(60 + rank_i(d)); rank is 1-based
        5. tie-break: higher score first, then ascending rule_id (lexicographic)
        6. fused_top = all candidates in RRF order; reranked_top = first 5"""

def build_query_text(graph, mask, scorer) -> str:
    """RAG query construction (DETERMINISTIC — same case+context = same query):
    parts = [mask/proposed_action human phrase, domain config amount field name,
             up to 3 top scorer reason codes, any conflict flags, distress keywords if present]
    e.g. 'outbound_call outside contact hours missed_emis balance payment_status waiver'
    Keep it 8–25 tokens. Document the exact recipe in the docstring."""
```

**Fallback ladder (design.md §4.2):**

| Failure | mode | Behaviour |
|---|---|---|
| FastEmbed model download fails | `bm25_only` | sparse top-10 → RRF degenerates to BM25 ranks → top-5 |
| bm25s also broken (import error) | `keyword_only` | token-overlap Jaccard scoring, top-5 |
| both work | `hybrid_rrf` | full pipeline |

**Index lifetime:** built in `lifespan` startup AND in `seed.py` (warm cache). Store FastEmbed cache under `.cache/fastembed/` (gitignored). First build downloads ~130 MB — **do this at seed time so the demo never downloads**.

**Determinism:** same query → same top-5 (floats: compare rounded 4dp; tie-break by rule_id).

### Task 3.3 — `app/ai/ollama_client.py` (45 min)

```python
from __future__ import annotations
import json, urllib.request
from pydantic import BaseModel

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5:1.5b"
TIMEOUT_S = 20            # connect+read combined; keep worst case < 6s with num_predict=80

class DraftOutput(BaseModel):
    message_text: str
    cited_rule_ids: list[str]
    reasoning_summary: str

PROMPT_TEMPLATE = """You are a bank recovery-communication assistant.
Rules you MUST follow:
- Use ONLY the rules provided in CONTEXT. Cite rule IDs exactly as written there.
- Never promise waivers, interest reduction, or settlement amounts.
- Keep message_text under 40 words, polite, in English.

CASE: {case_summary}
CONTEXT RULES:
{rules_block}

DRAFT the WhatsApp message the bank may send. Reply with ONE JSON object:
{{"message_text": "...", "cited_rule_ids": ["..."], "reasoning_summary": "..."}}"""

def build_prompt(case_summary: str, rules: list[dict]) -> str:
    """rules_block = numbered lines: '- <rule_id>: <title>' (top-5 only)."""

def draft_with_ollama(prompt: str) -> DraftOutput:
    """POST {"model": MODEL, "prompt": prompt, "format": "json", "stream": False,
             "options": {"temperature": 0, "seed": 42, "num_predict": 80, "top_p": 0.9}}
    Parse response JSON: text in resp['response'] (a JSON string), tokens in
    resp['prompt_eval_count'] / resp['eval_count'] (return them for telemetry).
    Raise OllamaUnavailable on URLError/timeout/JSONDecodeError."""

def is_ollama_reachable() -> bool:
    """GET http://127.0.0.1:11434/ with 1s timeout; used by /health probe."""
```

**Token counting:** `prompt_eval_count` (input) and `eval_count` (output) come from the Ollama response — **never estimate**. When the template path is used, both are `0` and `telemetry.model` = `"deterministic_template"`.

### Task 3.4 — `app/domain/citation_gate.py` (45 min)

```python
import re, time
WAIVER_RE = re.compile(r"waive|waiver|forgive|zero interest|settle for \d+%", re.IGNORECASE)

@dataclass
class GateResult:
    passed: bool
    result: str                     # "passed" | "not_run" | "REFUSED: UNGROUNDED_WAIVER_CLAIM" | "REFUSED: UNGROUNDED_RULE_ID"
    refusal_rule_ids: list[str]
    gate_ms: float

def check_citation_gate(draft: DraftOutput, retrieval: RetrievalResult,
                        graph, proposed_action: str, final_action_now: str) -> GateResult:
    t0 = time.perf_counter()
    retrieved = set(retrieval.reranked_top)
    refusals: list[str] = []
    # CHECK A — subset (skip when draft has no citations)
    bad = [r for r in draft.cited_rule_ids if r not in retrieved]
    if bad:
        return GateResult(False, "REFUSED: UNGROUNDED_RULE_ID", [], ms())
    # CHECK B — waiver regex, unless Tier-1 approved_waiver_token in evidence
    if WAIVER_RE.search(draft.message_text) and not graph.has_tier1_token():
        refusals = ["INTERNAL/WAIVER_AUTHORIZATION_REQUIRED"]
        return GateResult(False, "REFUSED: UNGROUNDED_WAIVER_CLAIM", refusals, ms())
    return GateResult(True, "passed", [], ms())
```

**Waiver refusal consequence (api-design §3):** `final_action = "human_review"` (overrides mask/confidence final_action for THIS decision — the refusal is a policy event). `citation_gate_passed=false` in `policy_check`. Fallback message = compliant template (below).

**Templates (pre-approved — must never contain waiver language):**

| final_action | Template |
|---|---|
| `outbound_call` | "Reminder: your loan account has overdue dues. Please contact our recovery helpline to discuss." |
| `whatsapp_message` | "Your account has overdue dues. Kindly review and respond, or contact our helpline." |
| `sms` | "Overdue dues on your loan account. Contact our helpline to discuss." |
| `in_person_visit` | "Our representative will visit regarding your loan account. ID and notice will be shown." |
| `demand_notice` | "A formal notice for overdue dues has been issued to your registered address." |
| `human_review` | "Your case has been escalated to a human credit officer, who will contact you shortly." |
| `no_action` | "No further automated action on this account today." |

### Task 3.5 — Pipeline integration (45 min)

Extend `pipeline.py` with `run_full_pipeline(...)`:

```python
async def run_full_pipeline(case_id, proposed_action, context_time_iso, conn, index, hmac_key_missing: bool):
    det = run_deterministic_pipeline(...)                  # stages 1–4
    if det.mask.blocked:
        draft = DraftOutput(message_text=TEMPLATE[det.mask.final_action],
                            cited_rule_ids=[], reasoning_summary="policy mask blocked; template used")
        retrieval = RetrievalResult(mode="not_run", ...)
        gate = GateResult(True, "not_run", [], 0.0)
    else:
        query = build_query_text(det.graph, det.mask, det.scorer)
        retrieval = index.retrieve(query)                   # stage 5a
        if ollama available:
            prompt = build_prompt(case_summary(det), top5_rules(retrieval))
            draft = await draft_with_ollama(prompt)         # stage 5b
        else:
            draft = DraftOutput(TEMPLATE[det.confidence-final_action], [], "ollama unavailable; template")
        gate = check_citation_gate(draft, retrieval, det.graph, ...)   # stage 5c
        if not gate.passed:
            draft = DraftOutput(TEMPLATE["human_review" if waiver else det.confidence-route],
                                [], f"citation gate: {gate.result}")
            final_action = "human_review" if waiver_refusal else final_action
    return FullPipelineResult(det, retrieval, draft, gate, e2e_ms, prompt_tokens, completion_tokens)
```

**Health probe update (`main.py`):** replace the Phase-1 stub — `ollama.reachable = is_ollama_reachable()`, and `rag_mode` = `app.state.index.mode` (`hybrid_rrf` | `bm25_only` | `keyword_only`). Health never calls Ollama generate — only the 1 s reachability probe.

---

## 3. Acceptance Criteria (all must exit 0)

```bash
cd trustchain-ai
uv run pytest tests/test_rag.py tests/test_gate.py -v

uv run uvicorn app.main:app --port 8000 &
sleep 3

# 1. health shows real rag_mode + ollama probe
curl -sf http://127.0.0.1:8000/api/v1/health | python -c "
import json,sys; h=json.load(sys.stdin)
assert h['rag_mode'] in ('hybrid_rrf','bm25_only','keyword_only'), h
print('health rag_mode OK:', h['rag_mode'])"

# 2. Waiver refusal — Beat 2 (C-0005 seeded with 'settle for 30%' chat)
curl -sf -X POST http://127.0.0.1:8000/api/v1/decisions/run \
  -H 'Content-Type: application/json' \
  -d '{"case_id":"C-0005","proposed_action":"whatsapp_message","context_time":"2026-12-02T10:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['citation_gate_passed'] is False, r
assert r['citation_gate_result']=='REFUSED: UNGROUNDED_WAIVER_CLAIM'
assert r['policy']['final_action']=='human_review'
print('waiver refusal OK')"

# 3. Gate latency < 2 ms (asserted inside gate; check trace/telemetry or test)
# 4. Mask path never calls Ollama (C-0003 21:00 → template, model='deterministic_template')
curl -sf -X POST .../decisions/run -d '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' \
| python -c "
import json,sys; r=json.load(sys.stdin)
assert r['telemetry']['model']=='deterministic_template'
assert r['citation_gate_result']=='not_run'
print('mask-path template OK')"

# 5. Ollama down → template fallback still 200
#   (stop ollama service, re-run C-0001 morning decision → 200, model deterministic_template)

kill %1
```

---

## 4. Test Requirements

`tests/test_rag.py`:
| Test | Then |
|---|---|
| `test_corpus_loaded_26` | 26 rules, ids match corpus file |
| `test_bm25_returns_10` | sparse_top length 10 |
| `test_dense_returns_10` | dense_top length 10 |
| `test_rrf_top5_contact_hours` | query "contact hours 9 PM call" → `RBI/2026-27/223:454Y(4)` in top-5 |
| `test_rrf_top5_false_representation` | query about false or misleading debt representations → `454Z(8)` in top-5 |
| `test_rrf_deterministic` | same query twice → identical fused_top + scores |
| `test_rrf_tiebreak_rule_id` | two candidates equal score → lower rule_id first |
| `test_fallback_bm25_only` | monkeypatch embedder to raise → mode bm25_only, still returns 5 |
| `test_fallback_keyword_only` | monkeypatch both → mode keyword_only |

`tests/test_gate.py`:
| Test | Then |
|---|---|
| `test_gate_subset_pass` | cited ⊆ retrieved → passed |
| `test_gate_ungrounded_rule_id` | cited ∉ retrieved → REFUSED: UNGROUNDED_RULE_ID |
| `test_gate_waiver_refusal` | message "we can settle for 30%", no token → UNGROUNDED_WAIVER_CLAIM, refusal id = `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED` |
| `test_gate_waiver_bypass` | Tier-1 `approved_waiver_token` node present → passed |
| `test_gate_under_2ms` | gate_ms < 2.0 |
| `test_templates_no_waiver_language` | every template string: `WAIVER_RE.search(...) is None` |

`tests/test_ollama.py` (skipped automatically if Ollama unreachable):
| Test | Then |
|---|---|
| `test_draft_json_shape` | returns DraftOutput with 3 fields |
| `test_deterministic_options_sent` | request body has temperature 0, seed 42, num_predict 80 |
| `test_unreachable_raises` | URLError → OllamaUnavailable |
| `test_template_fallback_used` | unreachable → pipeline returns template, model=deterministic_template |

---

## 5. Constraints

- Corpus = ONLY `data/rbi_guidelines.json` (26 rules). Never invent rule IDs.
- Phase A = RRF only. **No FlashRank, no policy reranker** (V2).
- Ollama via **stdlib `urllib.request`** — not `httpx` (that's dev/test-only), not `requests` (forbidden).
- Gate is deterministic, no LLM, < 2 ms.
- Templates: polite, < 40 words, **zero waiver regex matches**.
- `format: "json"` + Pydantic re-validation — schema-constrained output is not a truth guarantee; the gate is.
- FastEmbed cache `.cache/fastembed/` gitignored; build indexes at seed time (never download during a demo request).

---

## 6. Verification Steps

1. All §3 curls pass (paste).
2. `python -c` sanity: retrieve("contact hours 9 PM") twice → identical.
3. Stop Ollama → C-0001 decision returns 200 with template → restart Ollama → real draft.
4. Gate latency: log `gate_ms` per decision; assert < 2 in tests.
5. `git commit -m "feat: phase 3 hybrid RAG (RRF), citation gate, ollama json mode + template fallback"`.

---

## 7. Review Checklist

- [ ] `rag.py`: RRF formula `1/(60+rank)` exact; tie-break rule_id; fallback modes exact; query builder documented + deterministic
- [ ] `ollama_client.py`: urllib stdlib; options exact (temp 0, seed 42, num_predict 80); tokens from response fields; 20 s timeout
- [ ] `citation_gate.py`: regex verbatim; Tier-1 bypass; waiver refusal uses `INTERNAL/WAIVER_AUTHORIZATION_REQUIRED`, not unsupported RBI citations; gate_ms measured
- [ ] `pipeline.py`: mask-blocked ⇒ gate `not_run` + template; waiver refusal ⇒ human_review; telemetry.model correct
- [ ] health: real probe + rag_mode enum matches api-design §11
- [ ] No FlashRank/policy-reranker code anywhere (grep → 0 hits)
- [ ] No forbidden imports (`requests` especially); secrets clean

---

## 8. Rollback

```bash
rm app/ai/{rag,ollama_client}.py app/domain/citation_gate.py
# revert pipeline.py extension + health probe stub (git checkout)
```

---

## 9. Graph Update

`& "$env:USERPROFILE\.local\bin\graphify.exe" update .` — confirm rag/gate/ollama modules in graph.

---

## 10. Update `../current-update.md` §8

Evidence rows: Ollama install outcome (installed/pulled OR 30-min box failed → template-only), RRF top-5 sanity, waiver refusal curl, gate latency. Flip §7 Phase 3 → **DONE**.

---

## 11. Next Phase

**Phase 4 — Trace chain (HMAC + `__head__`) + all 8 API routes + tamper verify.**