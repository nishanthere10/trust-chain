from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "trustchain" / "server"
sys.path.insert(0, str(APP_ROOT))
os.environ["PYTEST_CURRENT_TEST"] = "trace-replay-cdp"
os.environ["TRUSTCHAIN_HMAC_KEY"] = "0123456789abcdef0123456789abcdef"
os.environ["TRUSTCHAIN_API_TOKEN"] = "trace-replay-test-token"

import app.db as app_db
import app.main as app_main
import uvicorn


temp_dir = tempfile.TemporaryDirectory(prefix="trustchain-trace-replay-")
app_db.DB_PATH = Path(temp_dir.name) / "trace-replay.db"
app_db.init_db(app_db.DB_PATH)

try:
    uvicorn.run(app_main.app, host="127.0.0.1", port=8091, lifespan="off", log_level="error")
finally:
    temp_dir.cleanup()
