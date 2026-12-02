#!/usr/bin/env bash
# TrustChain AI — one-command demo.
# Full version lands in Phase 6. For now: seed, validate, serve.
set -euo pipefail

cd "$(dirname "$0")"

uv sync
uv run python scripts/seed.py
uv run python scripts/validate_seed.py
echo "Ready: uv run uvicorn app.main:app --reload  ->  http://127.0.0.1:8000/"
