from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "trustchain" / "packages" / "sdk-py" / "src"))

from trustchain_debug import DebugTraceClient


client = DebugTraceClient(
    base_url=os.environ.get("TRACE_REPLAY_API", "http://127.0.0.1:8091"),
    project_id="synthetic-python-trace-fixture",
    app_name="python-trace-replay-sample",
    api_token=os.environ.get("TRACE_REPLAY_TOKEN", "trace-replay-test-token"),
    metadata={"fixture": "synthetic", "environment": "test"},
)
trace = client.start_trace(metadata={"scenario": "viewer integration"})
trace.record(
    event_id="python_evt_001",
    kind="retrieval",
    name="synthetic document lookup",
    status="ok",
    attributes={"fixture": "synthetic", "result_count": 2},
)
trace.record(
    event_id="python_evt_002",
    parent_event_id="python_evt_001",
    kind="model",
    name="synthetic response generation",
    status="ok",
    provider="synthetic-provider",
    model="fixture-model",
    attributes={"fixture": "synthetic"},
)
result = trace.finish()
print(json.dumps({"trace_id": result.trace_id, "capture_status": result.capture_status, "error": result.error}))
if result.capture_status != "complete" or not result.trace_id:
    raise SystemExit(1)
