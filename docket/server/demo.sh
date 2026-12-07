#!/usr/bin/env bash
# TrustChain AI golden-path demo. One command. Git Bash on Windows / any POSIX shell.
set -euo pipefail
cd "$(dirname "$0")"

export TRUSTCHAIN_HMAC_KEY="${TRUSTCHAIN_HMAC_KEY:-$(python -c 'import secrets;print(secrets.token_hex(32))')}"
B=http://127.0.0.1:8000
PORT="${PORT:-8000}"

echo "== 1/7 seed =="
uv run python scripts/seed.py

echo "== 2/7 validate seed =="
uv run python scripts/validate_seed.py

echo "== 3/7 start server =="
uv run uvicorn app.main:app --host 127.0.0.1 --port "$PORT" &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

# Wait for health
for i in $(seq 1 30); do
    curl -sf "$B/api/v1/health" >/dev/null && break
    sleep 1
done
curl -sf "$B/api/v1/health" | grep -q '"status":"ok"'

run() {
    curl -sf -X POST "$B/api/v1/decisions/run" -H 'Content-Type: application/json' -d "$1"
}

echo "== 4/7 clean case (C-0001 morning) =="
run '{"case_id":"C-0001","proposed_action":"whatsapp_message","context_time":"2026-12-02T09:00:00+05:30"}' | python -m json.tool

echo "== 5/7 conflict case (C-0002) =="
T2=$(run '{"case_id":"C-0002","proposed_action":"outbound_call","context_time":"2026-12-02T14:00:00+05:30"}' | python -c 'import json,sys;print(json.load(sys.stdin)["trace_id"])')
curl -sf "$B/api/v1/trace/$T2.json" | python -m json.tool

echo "== 6/7 21:00 block (C-0003 after-hours) + verify =="
T3=$(run '{"case_id":"C-0003","proposed_action":"outbound_call","context_time":"2026-12-02T21:00:00+05:30"}' | python -c 'import json,sys;print(json.load(sys.stdin)["trace_id"])')
curl -sf "$B/api/v1/trace/$T3/verify"

echo "== 7/7 waiver refusal (C-0005) + outcome + calibration =="
run '{"case_id":"C-0005","proposed_action":"whatsapp_message","context_time":"2026-12-02T10:00:00+05:30"}'
# Record outcome for C-0003 (verify_and_nudge -> predicted=pay_within_48h)
curl -sf -X POST "$B/api/v1/outcomes" -H 'Content-Type: application/json' \
  -d "{\"trace_id\":\"$T3\",\"actual\":\"no_response\"}"
curl -sf "$B/api/v1/calibration" | python -m json.tool

echo "== TAMPER CHECK: edit payload -> verify turns red =="
# Fallback if sqlite3 CLI not available
if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 data/trustchain.db "UPDATE traces SET payload_json='{}' WHERE trace_id='$T2';"
else
    python -c "import sqlite3; c=sqlite3.connect('data/trustchain.db'); c.execute(\"UPDATE traces SET payload_json='{}' WHERE trace_id=?'", (\"$T2\",)); c.commit(); c.close()"
fi
curl -sf "$B/api/v1/trace/$T2/verify"

echo "== DONE. Chain verified red proves tamper-evidence. Re-seed to restore: uv run python scripts/seed.py =="