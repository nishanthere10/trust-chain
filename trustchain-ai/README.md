# TrustChain AI

Self-auditing AI decision engine for loan-recovery compliance — **SNH SpectoV 2026**, problem `SNH-AI-05`.

Every decision is deterministic, evidence-cited, and written to a tamper-evident audit
ledger. The LLM writes text only: it never decides, blocks, approves, or scores.

- All data is **synthetic** and labelled as such. No real bank or borrower data.
- **compliance-by-design** — not a guarantee of compliance.
- 100 % built 2–6 Dec 2026 in this repo.

## Run (three commands)

```bash
uv sync
uv run python scripts/seed.py
uv run uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000/> and check <http://127.0.0.1:8000/api/v1/health>.

```bash
uv run python scripts/validate_seed.py   # seed-contract gate, exit 0
uv run pytest -q                         # smoke tests
```

## Layout

```
app/          FastAPI entrypoint, SQLite schema, static viewer
scripts/      seed.py (79 synthetic cases), validate_seed.py
tests/        smoke tests
data/         local SQLite DB (gitignored)
```

Set `TRUSTCHAIN_HMAC_KEY` in the environment to enable audit-ledger signing.
Without it the app still starts and `/api/v1/health` reports `hmac_key_loaded: false`.

See `../docs/` for requirements, schema, API design, and verification.
