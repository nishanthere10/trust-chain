from __future__ import annotations

import os
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "trustchain" / "server"
sys.path.insert(0, str(APP_ROOT))
os.environ["PYTEST_CURRENT_TEST"] = "isolated-regression"
os.environ["TRUSTCHAIN_HMAC_KEY"] = "0123456789abcdef0123456789abcdef"
os.environ["TRUSTCHAIN_API_TOKEN"] = ""

import app.db as app_db
from scripts.seed import seed
from app.ai.rag import RetrievalIndex
import app.main as app_main
import uvicorn


def isolated_port() -> int:
    port = 8080
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
    return port


def wait_for_health(base_url: str, timeout: float = 180) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=2) as response:
                if response.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            time.sleep(0.25)
    return False


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="trustchain-regression-") as temp_dir:
        db_path = Path(temp_dir) / "trustchain.db"
        app_db.DB_PATH = db_path
        app_main.RetrievalIndex = lambda: RetrievalIndex(qdrant_path=None)
        seed(db_path)

        port = isolated_port()
        base_url = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(uvicorn.Config(app_main.app, host="127.0.0.1", port=port, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        e2e_status = 1
        canvas_status = 1
        try:
            if not wait_for_health(base_url):
                print("FAIL isolated FastAPI server did not become healthy")
                return 1

            checks = runpy.run_path(str(APP_ROOT / "scripts" / "e2e_live.py"), run_name="isolated_e2e_live")
            live_globals = checks["main"].__globals__
            live_globals["BASE"] = base_url
            live_globals["DB_PATH"] = str(db_path)
            e2e_status = checks["main"]()
            print(f"ISOLATED E2E LIVE: {'PASS' if e2e_status == 0 else 'FAIL'} (temporary DB: {db_path})")

            canvas_url = f"{base_url}/?case=C-0003&tab=graph&theme=light"
            canvas = subprocess.run(
                ["node", str(ROOT / ".forge" / "canvas-cdp.mjs"), canvas_url],
                cwd=ROOT,
                check=False,
                timeout=360,
            )
            canvas_status = canvas.returncode
            print(f"ISOLATED LEGACY CANVAS CDP: {'PASS' if canvas_status == 0 else 'FAIL'}")
        finally:
            server.should_exit = True
            thread.join(timeout=20)

        return 0 if e2e_status == 0 and canvas_status == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
